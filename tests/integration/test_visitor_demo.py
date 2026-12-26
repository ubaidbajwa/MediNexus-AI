"""Exercise the local visitor widget API without a live server."""

import asyncio
import json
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
    """Render a synthetic notice as pixels, with no PDF text layer."""
    with Image.new("L", (1320, 440), 255) as image, BytesIO() as pdf:
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=39)
        draw.text((65, 70), "Desk: Reception", font=font, fill=0)
        draw.text(
            (65, 150),
            "Help desk location: The help desk is by the main door.",
            font=font,
            fill=0,
        )
        draw.text(
            (65, 230),
            "Roman Urdu: Help desk main darwaze ke paas hai.",
            font=font,
            fill=0,
        )
        image.save(pdf, format="PDF", resolution=150)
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
    asyncio.run(asyncio.wait_for(_exercise_multilingual(credentials), timeout=60))


async def _exercise_multilingual(credentials: tuple[str, str]) -> None:
    cases = json.loads(
        Path("evaluations/multilingual-visitor-retrieval.json").read_text(
            encoding="utf-8"
        )
    )["cases"]
    fixtures = {
        "cedar": ("cedar-visitor-hours.html", "text/html"),
        "maple": ("maple-visitor-hours.txt", "text/plain"),
    }
    expected_answers = {
        "Appointment desk": "The appointment desk is on the first floor.",
        "Visitor badges": "Collect visitor badges from the security desk.",
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost:8765",
        trust_env=False,
    ) as client:
        for tenant, (filename, mime) in fixtures.items():
            response = await client.post(
                f"/onboarding/{tenant}",
                params={
                    "hospital_name": tenant,
                    "document_title": f"{tenant} fixture",
                    "origin": "http://localhost:8765",
                },
                headers={"Content-Type": mime},
                content=(Path("configs/demo") / filename).read_bytes(),
                auth=credentials,
            )
            assert response.status_code == 201
        for case in cases:
            tenant = case["tenant"]
            response = await client.post(
                f"/hospitals/{tenant}/questions", json={"question": case["question"]}
            )
            assert response.status_code == 200
            heading = case["expected_heading"]
            if heading is None:
                assert response.json()["citation"] is None, case
            else:
                assert response.json() == {
                    "answer": expected_answers[heading],
                    "citation": f"{tenant} fixture · {heading}",
                }, case
        for tenant, question, answer, section in (
            (
                "maple",
                "Appointment book karne wala counter kahan hai?",
                "Appointment desk pehli manzil par hai.",
                "Appointment desk",
            ),
            (
                "cedar",
                "Mehman ka pass kahan se milega?",
                "Visitor badge security desk se lein.",
                "Visitor badges",
            ),
            (
                "cedar",
                "Appointment book karne wala counter kahan hai?",
                "Available hospital documents se is jawab ki tasdeeq nahi ho saki.",
                None,
            ),
        ):
            response = await client.post(
                f"/hospitals/{tenant}/questions",
                json={"question": question, "language": "ur-Latn"},
            )
            assert response.status_code == 200
            assert response.json() == {
                "answer": answer,
                "citation": f"{tenant} fixture · {section}" if section else None,
            }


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
