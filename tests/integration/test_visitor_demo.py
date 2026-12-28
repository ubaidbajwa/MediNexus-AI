"""Exercise the local visitor widget API without a live server."""

import asyncio
import json
import sqlite3
import subprocess
import sys
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader
from tests.unit.test_knowledge_pdf_extraction import _make_pdf

from medinexus import visitor_demo
from medinexus.visitor_demo import app
from medinexus.visitor_onboarding import HospitalIndex


def make_scanned_visitor_pdf() -> bytes:
    return _make_scanned_notice(
        (
            "Desk: Reception",
            "Help desk location: The help desk is by the main door.",
            "Roman Urdu: Help desk main darwaze ke paas hai.",
        )
    )


async def _publish(
    client: httpx.AsyncClient, slug: str, staged: httpx.Response, auth: tuple[str, str]
) -> None:
    payload = staged.json()
    assert payload["published"] is False
    response = await client.post(
        f"/onboarding/{slug}/publish", json=payload["publication"], auth=auth
    )
    assert response.status_code == 204, response.text


def _make_scanned_notice(*pages: tuple[str, ...]) -> bytes:
    """Render synthetic PDF pages with pixels and no text layer."""
    with ExitStack() as stack:
        pdf = stack.enter_context(BytesIO())
        font = ImageFont.load_default(size=39)
        images = []
        for lines in pages:
            image = stack.enter_context(Image.new("L", (1320, 440), 255))
            draw = ImageDraw.Draw(image)
            for row, line in enumerate(lines):
                draw.text((65, 70 + 80 * row), line, font=font, fill=0)
            images.append(image)
        images[0].save(
            pdf, format="PDF", resolution=150, save_all=True, append_images=images[1:]
        )
        return pdf.getvalue()


@pytest.mark.skipif(
    visitor_demo._SCANNED_RUNTIME is None
    or visitor_demo._EMBEDDINGS is None
    or visitor_demo._COMPLETE is None,
    reason="Real OCR, embedding, and LLM runtimes are opt-in.",
)
def test_scanned_upload_reaches_bilingual_cited_widget_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        visitor_demo, "_INDEX", HospitalIndex(tmp_path / "scanned.sqlite3")
    )
    credentials = ("demo-admin", "synthetic-admin-test-value")
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", credentials[1])
    asyncio.run(asyncio.wait_for(_exercise_scanned_upload(credentials), timeout=80))


async def _exercise_scanned_upload(credentials: tuple[str, str]) -> None:
    pdf = make_scanned_visitor_pdf()
    assert not PdfReader(BytesIO(pdf)).pages[0].extract_text().strip()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for slug, name, data, media in (
            ("scan-a", "Synthetic Scanned Notice", pdf, "application/pdf"),
            (
                "scan-b",
                "Synthetic Parking Notice",
                b"Parking entrance: Use the south gate.",
                "text/plain",
            ),
        ):
            upload = await client.post(
                f"/onboarding/{slug}",
                params={
                    "hospital_name": slug,
                    "document_title": name,
                    "origin": "http://localhost:8765",
                },
                headers={"Content-Type": media},
                content=data,
                auth=credentials,
            )
            assert upload.status_code == 201, upload.text
            await _publish(client, slug, upload, credentials)
            assert (
                f"/hospitals/{slug}/widget"
                in (await client.get(f"/preview/{slug}")).text
            )

        for language, question, answer in (
            ("en", "Where is the help desk?", "The help desk is by the main door."),
            ("ur-Latn", "Help desk kahan hai?", "Help desk main darwaze ke paas hai."),
        ):
            response = await client.post(
                "/hospitals/scan-a/questions",
                json={"question": question, "language": language},
            )
            assert response.json() == {
                "answer": answer,
                "citation": "Synthetic Scanned Notice · Help desk location · Page 1",
            }
            isolated = await client.post(
                "/hospitals/scan-b/questions",
                json={"question": question, "language": language},
            )
            assert isolated.json()["citation"] is None
            assert answer not in isolated.json()["answer"]
        unsupported = await client.post(
            "/hospitals/scan-a/questions",
            json={"question": "Where is the ICU help desk?"},
        )
        assert unsupported.json()["citation"] is None


@pytest.mark.skipif(
    visitor_demo._SCANNED_RUNTIME is None, reason="Real OCR runtimes are opt-in."
)
def test_scanned_replacement_survives_app_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "scanned-replacement.sqlite3"
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
    credentials = ("demo-admin", "synthetic-admin-test-value")
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", credentials[1])
    asyncio.run(asyncio.wait_for(_replace_scanned_notice(credentials), timeout=100))

    monkeypatch.setenv("MEDINEXUS_DEMO_DB", str(database))
    monkeypatch.delenv("MEDINEXUS_DEMO_ADMIN_PASSWORD")
    # Import the app in a fresh interpreter so no state from the upload can survive
    # except the SQLite index. ASGI requests keep the test off the network.
    restarted = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-B",
            "-c",
            "import asyncio; "
            "from tests.integration.test_visitor_demo import _verify_restarted_notice; "
            "asyncio.run(_verify_restarted_notice())",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
        check=False,
    )
    assert restarted.returncode == 0, restarted.stdout + restarted.stderr


async def _replace_scanned_notice(credentials: tuple[str, str]) -> None:
    original = _make_scanned_notice(
        (
            "Help desk location: The help desk is by the main door.",
            "Parking entrance: Use the south gate.",
        )
    )
    current = _make_scanned_notice(
        ("Appointment desk: The appointment desk is on the first floor.",),
        ("Help desk location: The help desk is by the west entrance.",),
    )
    maple = _make_scanned_notice(
        (
            "Help desk location: The help desk is beside the east lobby.",
            "Visitor badges: Collect visitor badges from the security desk.",
        )
    )
    for data, expected_pages in ((original, 1), (current, 2), (maple, 1)):
        pages = PdfReader(BytesIO(data)).pages
        assert len(pages) == expected_pages
        assert all(not page.extract_text().strip() for page in pages)

    headers = {"Content-Type": "application/pdf"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for slug, title, data in (
            ("cedar", "Cedar Original Notice", original),
            ("maple", "Maple Visitor Notice", maple),
        ):
            uploaded = await client.post(
                f"/onboarding/{slug}",
                params={
                    "hospital_name": slug,
                    "document_title": title,
                    "origin": "http://localhost:8765",
                },
                headers=headers,
                content=data,
                auth=credentials,
            )
            assert uploaded.status_code == 201, uploaded.text
            assert uploaded.json()["document_sha256"] == sha256(data).hexdigest()
            await _publish(client, slug, uploaded, credentials)
        await _assert_notice_answer(
            client,
            "cedar",
            "Where is the help desk location?",
            "The help desk is by the main door.",
            "Cedar Original Notice · Help desk location · Page 1",
        )
        await _assert_notice_answer(
            client,
            "cedar",
            "Where is the parking entrance?",
            "Use the south gate.",
            "Cedar Original Notice · Parking entrance · Page 1",
        )
        revised_title = {"document_title": "Cedar Revised Notice"}
        denied = await client.put(
            "/onboarding/cedar",
            params=revised_title,
            headers=headers,
            content=current,
        )
        assert denied.status_code == 401, denied.text
        updated = await client.put(
            "/onboarding/cedar",
            params=revised_title,
            headers=headers,
            content=current,
            auth=credentials,
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["document_sha256"] == sha256(current).hexdigest()
        await _publish(client, "cedar", updated, credentials)


async def _verify_restarted_notice() -> None:
    fallback = "I couldn't verify that from the available hospital documents."
    help_desk = "Where is the help desk location?"
    appointment = "Where is the appointment desk?"
    badges = "Where do I collect visitor badges?"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for slug in ("cedar", "maple"):
            preview = await client.get(f"/preview/{slug}")
            assert preview.status_code == 200, preview.text
            assert f"/hospitals/{slug}/widget" in preview.text
        for tenant, question, answer, citation in (
            (
                "cedar",
                help_desk,
                "The help desk is by the west entrance.",
                "Cedar Revised Notice · Help desk location · Page 2",
            ),
            (
                "maple",
                help_desk,
                "The help desk is beside the east lobby.",
                "Maple Visitor Notice · Help desk location · Page 1",
            ),
            ("cedar", "Where is the parking entrance?", fallback, None),
            (
                "cedar",
                appointment,
                "The appointment desk is on the first floor.",
                "Cedar Revised Notice · Appointment desk · Page 1",
            ),
            ("maple", appointment, fallback, None),
            (
                "maple",
                badges,
                "Collect visitor badges from the security desk.",
                "Maple Visitor Notice · Visitor badges · Page 1",
            ),
            ("cedar", badges, fallback, None),
        ):
            await _assert_notice_answer(client, tenant, question, answer, citation)


async def _assert_notice_answer(
    client: httpx.AsyncClient,
    slug: str,
    question: str,
    answer: str,
    citation: str | None,
) -> None:
    response = await client.post(
        f"/hospitals/{slug}/questions", json={"question": question}
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"answer": answer, "citation": citation}, (slug, question)


def test_visitor_widget_answers_and_clears_citation_on_fallback() -> None:
    asyncio.run(asyncio.wait_for(_exercise_widget(), timeout=10))


def test_uploaded_hospital_faqs_are_indexed_and_scoped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "demo.sqlite3"
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
    credentials = ("demo-admin", "synthetic-admin-test-value")
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", credentials[1])
    asyncio.run(
        asyncio.wait_for(
            _exercise_onboarding(database, monkeypatch, credentials), timeout=30
        )
    )


def test_admin_hospital_list_tracks_document_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "admin-hospitals.sqlite3"
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
    credentials = ("demo-admin", "synthetic-admin-test-value")
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", credentials[1])
    asyncio.run(_exercise_admin_hospital_list(database, monkeypatch, credentials))


def test_hospital_admins_can_manage_only_their_assigned_hospital(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = visitor_demo._CONFIG.model_dump()
    config["tenant_admins"] = {"cedar-admin": "cedar", "maple-admin": "maple"}
    monkeypatch.setattr(
        visitor_demo, "_CONFIG", visitor_demo._DemoConfig.model_validate(config)
    )
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(tmp_path / "tenants.db"))
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", "legacy-demo-admin-value")
    monkeypatch.setenv(
        "MEDINEXUS_DEMO_TENANT_PASSWORD_CEDAR_ADMIN", "synthetic-cedar-value"
    )
    monkeypatch.setenv(
        "MEDINEXUS_DEMO_TENANT_PASSWORD_MAPLE_ADMIN", "synthetic-maple-value"
    )
    asyncio.run(_exercise_tenant_admins())


def test_source_publication_requires_exact_reviewed_intake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "publication.db"
    config = visitor_demo._CONFIG.model_dump()
    config["tenant_admins"] = {"cedar-review": "cedar", "maple-review": "maple"}
    monkeypatch.setattr(
        visitor_demo, "_CONFIG", visitor_demo._DemoConfig.model_validate(config)
    )
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
    monkeypatch.setenv(
        "MEDINEXUS_DEMO_TENANT_PASSWORD_CEDAR_REVIEW", "synthetic-cedar-review"
    )
    monkeypatch.setenv(
        "MEDINEXUS_DEMO_TENANT_PASSWORD_MAPLE_REVIEW", "synthetic-maple-review"
    )
    asyncio.run(_exercise_source_publication(database))


async def _exercise_source_publication(database: Path) -> None:
    fixtures = Path(__file__).resolve().parents[2] / "evaluations" / "fixtures"
    cedar = ("cedar-review", "synthetic-cedar-review")
    maple = ("maple-review", "synthetic-maple-review")
    headers = {"Content-Type": "text/plain"}
    question = {"question": "Where is the help desk?"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for slug, auth, name, expected_hash in (
            (
                "cedar",
                cedar,
                "approved",
                "9dcaa88e3aaed510266689c3ec7aea83110d5b8e30facbb9c23f3b0714c2699d",
            ),
            (
                "maple",
                maple,
                "unreviewed",
                "b709f479026a2a7d6a420d461b5ff8a1bf520c0d8e2fb05b0de499466e0e2248",
            ),
        ):
            notice = (fixtures / f"local-{name}-notice.txt").read_bytes()
            notice = notice.replace(b"\r\n", b"\n")
            assert sha256(notice).hexdigest() == expected_hash
            staged = await client.post(
                f"/onboarding/{slug}",
                params={
                    "hospital_name": slug,
                    "document_title": f"{slug.title()} Visitor Notice",
                    "origin": "http://localhost:8765",
                },
                headers=headers,
                content=notice,
                auth=auth,
            )
            assert staged.status_code == 201, staged.text
            identity = staged.json()["publication"]
            assert identity["sha256"] == expected_hash
            assert not staged.json()["published"]
            assert (await client.get(f"/hospitals/{slug}/widget")).status_code == 404
            fallback = await client.post(f"/hospitals/{slug}/questions", json=question)
            assert fallback.status_code == 200
            assert fallback.json()["citation"] is None
            assert "atrium" not in fallback.text and "courtyard" not in fallback.text
            if slug == "cedar":
                cedar_staged = staged
            else:
                maple_identity = identity
                draft = notice

        cedar_identity = cedar_staged.json()["publication"]
        cedar_publish = "/onboarding/cedar/publish"
        maple_publish = "/onboarding/maple/publish"
        assert (
            await client.post(cedar_publish, json=cedar_identity)
        ).status_code == 401
        assert (
            await client.post(cedar_publish, json=cedar_identity, auth=maple)
        ).status_code == 403
        assert (
            await client.post(maple_publish, json=cedar_identity, auth=maple)
        ).status_code == 409
        assert (
            await client.post(
                cedar_publish, json={**cedar_identity, "sha256": "0" * 64}, auth=cedar
            )
        ).status_code == 409
        await _publish(client, "cedar", cedar_staged, cedar)
        assert HospitalIndex(database).get("cedar") is not None
        assert (await client.get("/hospitals/cedar/widget")).status_code == 200
        answer = await client.post("/hospitals/cedar/questions", json=question)
        assert answer.json() == {
            "answer": "The help desk is beside the blue atrium.",
            "citation": "Cedar Visitor Notice · Help desk location",
        }
        fallback = await client.post("/hospitals/maple/questions", json=question)
        assert fallback.json()["citation"] is None
        assert "atrium" not in fallback.text and "courtyard" not in fallback.text

        with closing(sqlite3.connect(database)) as connection, connection:
            changed = connection.execute(
                "UPDATE hospital_chunks SET passage = ? WHERE slug IN (?, ?)",
                ("The help desk is beside a synthetic test marker.", "cedar", "maple"),
            )
            assert changed.rowcount == 2
        assert (
            await client.post(maple_publish, json=maple_identity, auth=maple)
        ).status_code == 409
        assert (await client.get("/hospitals/cedar/widget")).status_code == 404
        fallback = await client.post("/hospitals/cedar/questions", json=question)
        assert fallback.json()["citation"] is None
        assert "test marker" not in fallback.text

        replacement = await client.put(
            "/onboarding/cedar",
            params={"document_title": "Cedar Replacement Draft"},
            headers=headers,
            content=draft,
            auth=cedar,
        )
        assert replacement.status_code == 200, replacement.text
        assert replacement.json()["published"] is False
        assert (
            await client.post(cedar_publish, json=cedar_identity, auth=cedar)
        ).status_code == 409
        fallback = await client.post("/hospitals/cedar/questions", json=question)
        assert fallback.json()["citation"] is None
        assert "atrium" not in fallback.text and "courtyard" not in fallback.text
        assert (
            await client.post("/upload", content=draft, headers=headers)
        ).status_code == 404


async def _exercise_tenant_admins() -> None:
    cedar = ("cedar-admin", "synthetic-cedar-value")
    maple = ("maple-admin", "synthetic-maple-value")
    headers = {"Content-Type": "text/plain"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for auth in (
            None,
            ("cedar-admin", maple[1]),
            ("demo-admin", "legacy-demo-admin-value"),
        ):
            assert (await client.get("/onboarding", auth=auth)).status_code == 401

        for slug, own, other, entrance in (
            ("cedar", cedar, maple, "main door"),
            ("maple", maple, cedar, "east lobby"),
        ):
            dashboard = await client.get("/admin", auth=own)
            assert dashboard.status_code == 200
            assert dashboard.headers["cache-control"] == "no-store"
            assert f'data-assigned-hospital="{slug}"' in dashboard.text
            params = {
                "hospital_name": slug,
                "document_title": f"{slug.title()} Notice",
                "origin": "http://localhost:8765",
            }
            data = f"Help desk location: The help desk is by the {entrance}.".encode()
            assert (
                await client.post(
                    f"/onboarding/{slug}", params=params, headers=headers, content=data
                )
            ).status_code == 401
            assert (
                await client.post(
                    f"/onboarding/{slug}",
                    params=params,
                    headers=headers,
                    content=data,
                    auth=other,
                )
            ).status_code == 403
            created = await client.post(
                f"/onboarding/{slug}",
                params=params,
                headers=headers,
                content=data,
                auth=own,
            )
            assert created.status_code == 201, created.text
            await _publish(client, slug, created, own)
            assert created.json()["widget_url"].endswith(f"/hospitals/{slug}/widget")
            assert created.json()["preview_url"].endswith(f"/preview/{slug}")

        revised = b"Help desk location: The help desk is by the west entrance."
        for slug in ("cedar", "unknown"):
            rejected = await client.put(
                f"/onboarding/{slug}",
                params={"document_title": "Wrong tenant"},
                headers=headers,
                content=revised,
                auth=maple,
            )
            assert rejected.status_code == 403
        updated = await client.put(
            "/onboarding/cedar",
            params={"document_title": "Cedar Revised Notice"},
            headers=headers,
            content=revised,
            auth=cedar,
        )
        assert updated.status_code == 200, updated.text
        await _publish(client, "cedar", updated, cedar)
        for slug, auth, title, entrance in (
            ("cedar", cedar, "Cedar Revised Notice", "west entrance"),
            ("maple", maple, "Maple Notice", "east lobby"),
        ):
            catalog = await client.get("/onboarding", auth=auth)
            assert catalog.status_code == 200
            assert [
                (item["slug"], item["document_title"])
                for item in catalog.json()["hospitals"]
            ] == [(slug, title)]
            answer = await client.post(
                f"/hospitals/{slug}/questions",
                json={"question": "Where is the help desk?"},
            )
            assert answer.json() == {
                "answer": f"The help desk is by the {entrance}.",
                "citation": f"{title} · Help desk location",
            }


async def _exercise_admin_hospital_list(
    database: Path, monkeypatch: pytest.MonkeyPatch, credentials: tuple[str, str]
) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        assert (await client.get("/onboarding")).status_code == 401
        empty = await client.get("/onboarding", auth=credentials)
        assert empty.status_code == 200
        assert empty.headers["cache-control"] == "no-store"
        assert empty.json() == {"hospitals": []}

        expected = {}
        headers = {"Content-Type": "text/plain"}
        for slug, origin, document in (
            ("maple", "http://127.0.0.1:8765", b"Help desk: Use the east lobby."),
            ("cedar", "http://localhost:8765", b"Help desk: Use the main door."),
        ):
            title = f"{slug.title()} Visitor Notice"
            result = await client.post(
                f"/onboarding/{slug}",
                params={
                    "hospital_name": slug,
                    "document_title": title,
                    "origin": origin,
                },
                headers=headers,
                content=document,
                auth=credentials,
            )
            assert result.status_code == 201, result.text
            await _publish(client, slug, result, credentials)
            expected[slug] = {
                "slug": slug,
                "document_title": title,
                "widget_url": f"http://127.0.0.1:8765/hospitals/{slug}/widget",
                "preview_url": f"{origin}/preview/{slug}",
                "allowed_origin": origin,
                "document_sha256": sha256(document).hexdigest(),
                "publication": result.json()["publication"],
                "published": True,
            }
        before = await client.get("/onboarding", auth=credentials)
        assert before.status_code == 200
        assert before.json() == {"hospitals": [expected["cedar"], expected["maple"]]}
        assert (await client.get("/onboarding")).status_code == 401

        revised_title = "Cedar Revised Notice"
        rejected = await client.put(
            "/onboarding/cedar",
            params={"document_title": revised_title},
            headers=headers,
            content=b"No labelled evidence.",
            auth=credentials,
        )
        assert rejected.status_code == 422, rejected.text
        retained = await client.get("/onboarding", auth=credentials)
        assert retained.status_code == 200
        assert retained.json() == before.json()

        revised_document = b"Help desk: Use the west entrance."
        replaced = await client.put(
            "/onboarding/cedar",
            params={"document_title": revised_title},
            headers=headers,
            content=revised_document,
            auth=credentials,
        )
        assert replaced.status_code == 200, replaced.text
        await _publish(client, "cedar", replaced, credentials)
        expected["cedar"].update(
            document_title=revised_title,
            document_sha256=sha256(revised_document).hexdigest(),
            publication=replaced.json()["publication"],
            published=True,
        )
        monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
        reopened = await client.get("/onboarding", auth=credentials)
        assert reopened.status_code == 200
        assert reopened.headers["cache-control"] == "no-store"
        assert reopened.json() == {"hospitals": [expected["cedar"], expected["maple"]]}


@pytest.mark.skipif(
    visitor_demo._EMBEDDINGS is None, reason="Verified local E5 artifacts are opt-in."
)
def test_pretrained_multilingual_retrieval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "multilingual.sqlite3"
    monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
    credentials = ("demo-admin", "synthetic-admin-test-value")
    monkeypatch.setenv("MEDINEXUS_DEMO_ADMIN_PASSWORD", credentials[1])
    asyncio.run(asyncio.wait_for(_exercise_multilingual(credentials), timeout=120))


async def _exercise_multilingual(credentials: tuple[str, str]) -> None:
    evaluation = json.loads(
        Path("evaluations/multilingual-visitor-retrieval.json").read_text(
            encoding="utf-8"
        )
    )
    notices = {
        "cedar": _make_pdf(
            b"BT /F1 7 Tf 12 250 Td "
            b"(Help desk location: The help desk is by the main door.) Tj 0 -16 Td "
            b"(Roman Urdu: Help desk main darwaze ke paas hai.) Tj ET",
            b"BT /F1 7 Tf 12 250 Td "
            b"(Visitor badges: Collect visitor badges from the security desk.) Tj "
            b"0 -16 Td (Roman Urdu: Visitor badge security desk se lein.) Tj ET",
        ),
        "maple": _make_pdf(
            b"BT /F1 7 Tf 12 250 Td "
            b"(Appointment desk: The appointment desk is on the first floor.) Tj "
            b"0 -16 Td (Roman Urdu: Appointment desk pehli manzil par hai.) Tj ET",
            b"BT /F1 7 Tf 12 250 Td "
            b"(Help desk location: The help desk is opposite the east lobby.) Tj "
            b"0 -16 Td (Roman Urdu: Help desk east lobby ke samne hai.) Tj ET",
        ),
    }
    fallbacks = {
        "en": "I couldn't verify that from the available hospital documents.",
        "ur-Latn": "Available hospital documents se is jawab ki tasdeeq nahi ho saki.",
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for tenant, pdf in notices.items():
            response = await client.post(
                f"/onboarding/{tenant}",
                params={
                    "hospital_name": tenant,
                    "document_title": f"{tenant.title()} Visitor Notice",
                    "origin": "http://localhost:8765",
                },
                headers={"Content-Type": "application/pdf"},
                content=pdf,
                auth=credentials,
            )
            assert response.status_code == 201, response.text
            await _publish(client, tenant, response, credentials)

        mismatches: list[str] = []
        for case in evaluation["cases"]:
            language = case["language"]
            assert case["expected"].keys() == notices.keys(), case
            for tenant, passage_key in case["expected"].items():
                response = await client.post(
                    f"/hospitals/{tenant}/questions",
                    json={"question": case["question"], "language": language},
                )
                if passage_key is None:
                    expected = {"answer": fallbacks[language], "citation": None}
                else:
                    passage = evaluation["passages"][passage_key]
                    expected = {
                        "answer": passage["answers"][language],
                        "citation": passage["citation"],
                    }
                if response.status_code != 200 or response.json() != expected:
                    mismatches.append(
                        f"{tenant} [{language}] {case['question']}: "
                        f"expected {expected!r}, got HTTP {response.status_code} "
                        f"{response.text}"
                    )
        assert not mismatches, "\n".join(mismatches)


async def _exercise_onboarding(
    database: Path, monkeypatch: pytest.MonkeyPatch, credentials: tuple[str, str]
) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        fixtures = {
            "cedar-demo": ("Cedar Visitor FAQ", "09:00-11:00", "http://localhost:8765"),
            "maple-demo": ("Maple Visitor FAQ", "12:00-14:00", "http://127.0.0.1:8765"),
        }
        assert (await client.get("/admin")).status_code == 401
        assert (
            await client.get("/admin", auth=("demo-admin", "incorrect"))
        ).status_code == 401
        assert (await client.get("/admin", auth=credentials)).status_code == 200
        assert (
            await client.put(
                "/onboarding/cedar-demo",
                params={
                    "document_title": "Unauthorized",
                },
                content=b"Visiting hours: 01:00-02:00 and 03:00-04:00",
                headers={"Content-Type": "text/plain"},
            )
        ).status_code == 401
        for slug, (title, first, origin) in fixtures.items():
            path = f"/onboarding/{slug}"
            params = {"hospital_name": slug, "document_title": title, "origin": origin}
            line = f"Visiting hours: {first} and 18:00-20:00"
            if slug == "cedar-demo":
                data = _make_pdf(
                    f"BT /F1 12 Tf 24 250 Td ({line}) Tj ET".encode(),
                    b"BT /F1 12 Tf 24 250 Td "
                    b"(Parking entrance: Enter from the south gate.) Tj ET",
                )
                headers = {"Content-Type": "application/pdf"}
            else:
                data = ("<p>" + line + "</p>").encode()
                headers = {"Content-Type": "text/html"}
            uploaded = await client.post(
                path, params=params, content=data, headers=headers, auth=credentials
            )
            assert uploaded.status_code == 201
            await _publish(client, slug, uploaded, credentials)
            assert uploaded.json()["allowed_origin"] == origin
            assert uploaded.json()["document_sha256"]
            assert (
                f"/hospitals/{slug}/widget"
                in (await client.get(f"/preview/{slug}")).text
            )
            widget = await client.get(f"/hospitals/{slug}/widget")
            policy = widget.headers["content-security-policy"]
            assert policy.endswith(f"frame-ancestors {origin}")
            duplicate = await client.post(
                path, params=params, content=data, headers=headers, auth=credentials
            )
            assert duplicate.status_code == 409
            blocked = await client.post(
                "/onboarding/untrusted-demo",
                params=params,
                content=data,
                headers={**headers, "Origin": "https://untrusted.example"},
                auth=credentials,
            )
            assert blocked.status_code == 403
        monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
        for slug, (title, first, _) in fixtures.items():
            path = f"/hospitals/{slug}/questions"
            response = await client.post(path, json={"question": "Visiting hours?"})
            assert response.status_code == 200
            section = (
                "Visiting hours · Page 1" if slug == "cedar-demo" else "Visiting hours"
            )
            assert response.json() == {
                "answer": f"Visiting hours are {first} and 18:00-20:00.",
                "citation": f"{title} · {section}",
            }
            override = await client.post(
                path, json={"question": "Visiting hours?", "tenant": "another"}
            )
            assert override.status_code == 422
        unknown = await client.post(
            "/hospitals/unknown-demo/questions", json={"question": "Visiting hours?"}
        )
        assert unknown.json()["citation"] is None
        parking_question = {"question": "Where is the parking entrance?"}
        cedar_parking = await client.post(
            "/hospitals/cedar-demo/questions", json=parking_question
        )
        assert cedar_parking.json() == {
            "answer": "Enter from the south gate.",
            "citation": "Cedar Visitor FAQ · Parking entrance · Page 2",
        }
        maple_parking = await client.post(
            "/hospitals/maple-demo/questions", json=parking_question
        )
        assert maple_parking.json()["citation"] is None

        replacements = (
            (
                "cedar-demo",
                "cedar-visitor-hours.html",
                "text/html",
                "08:30-10:30 and 15:00-17:00",
            ),
            (
                "maple-demo",
                "maple-visitor-hours.txt",
                "text/plain",
                "13:00-15:00 and 20:00-21:00",
            ),
        )
        before = {
            slug: (
                await client.post(
                    f"/hospitals/{slug}/questions", json={"question": "Visiting hours?"}
                )
            ).json()
            for slug in fixtures
        }
        for slug, filename, media_type, _ in replacements:
            path = f"/onboarding/{slug}"
            params = {"document_title": f"{slug} updated FAQ"}
            rejected = await client.put(
                path,
                params=params,
                content=b"invalid synthetic fixture",
                headers={"Content-Type": media_type},
                auth=credentials,
            )
            assert rejected.status_code == 422
            assert (
                await client.post(
                    f"/hospitals/{slug}/questions", json={"question": "Visiting hours?"}
                )
            ).json() == before[slug]
            updated = await client.put(
                path,
                params=params,
                content=(Path("configs/demo") / filename).read_bytes(),
                headers={"Content-Type": media_type},
                auth=credentials,
            )
            assert updated.status_code == 200
            await _publish(client, slug, updated, credentials)
            other = "maple-demo" if slug == "cedar-demo" else "cedar-demo"
            if other == "maple-demo":
                assert (
                    await client.post(
                        f"/hospitals/{other}/questions",
                        json={"question": "Visiting hours?"},
                    )
                ).json() == before[other]
        monkeypatch.setattr(visitor_demo, "_INDEX", HospitalIndex(database))
        for slug, _, _, windows in replacements:
            assert (
                await client.post(
                    f"/hospitals/{slug}/questions", json={"question": "Visiting hours?"}
                )
            ).json() == {
                "answer": f"Visiting hours are {windows}.",
                "citation": f"{slug} updated FAQ · Visiting hours",
            }
        locations = {
            "cedar-demo": "The help desk is beside the main entrance.",
            "maple-demo": "The help desk is opposite the east lobby.",
        }
        for slug, expected in locations.items():
            retrieved = await client.post(
                f"/hospitals/{slug}/questions",
                json={"question": "Where is the help desk?"},
            )
            assert retrieved.json() == {
                "answer": expected,
                "citation": f"{slug} updated FAQ · Help desk location",
            }
        for question in (
            "Where is the parking entrance?",
            "Where is the appointment desk?",
            "Where can I find the booking counter?",
        ):
            missing = await client.post(
                "/hospitals/cedar-demo/questions", json={"question": question}
            )
            assert missing.json()["citation"] is None
        appointment = await client.post(
            "/hospitals/maple-demo/questions",
            json={"question": "Where can I find the booking counter?"},
        )
        assert appointment.json() == {
            "answer": "The appointment desk is on the first floor.",
            "citation": "maple-demo updated FAQ · Appointment desk",
        }
        guest_pass = await client.post(
            "/hospitals/cedar-demo/questions",
            json={"question": "Where can I get guest passes?"},
        )
        assert (
            guest_pass.json()["citation"] == "cedar-demo updated FAQ · Visitor badges"
        )
        unsupported = await client.post(
            "/hospitals/maple-demo/questions",
            json={"question": "Where is the ICU booking counter?"},
        )
        assert unsupported.json()["citation"] is None


async def _exercise_widget() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        assert 'src="http://127.0.0.1:8765/widget"' in (await client.get("/")).text
        widget = await client.get("/widget")
        assert widget.status_code == 200
        assert (
            "frame-ancestors http://localhost:8765"
            in widget.headers["content-security-policy"]
        )
        assert (await client.get("/widget.js")).status_code == 200
        response = await client.post("/questions", json={"question": "Visiting hours?"})
        assert response.status_code == 200
        assert response.json() == {
            "answer": "Visiting hours are 10:00-12:00 and 17:00-19:00.",
            "citation": "Fictional Hospital Visitor FAQ · Visiting hours",
        }
        fallback = await client.post(
            "/questions", json={"question": "ICU visiting hours?"}
        )
        assert fallback.status_code == 200
        assert fallback.json() == {
            "answer": "I couldn't verify that from the available hospital documents.",
            "citation": None,
        }
        oversized = await client.post("/questions", json={"question": "a" * 1_024})
        assert oversized.status_code == 413
        invalid_host = await client.get(
            "/widget", headers={"Host": "untrusted.example"}
        )
        assert invalid_host.status_code == 400
