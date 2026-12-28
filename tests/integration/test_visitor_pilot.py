"""Exercise the exact routes and content exposed by the staging service."""

import pytest
from fastapi.testclient import TestClient

from medinexus.visitor_pilot import create_app
from medinexus.visitor_supabase import SupabaseVisitorCatalog, Tenant, _Row

_ORIGIN = "https://cedar-example.vercel.app"
_QUESTIONS = "/hospitals/cedar/questions"


class _SyntheticCatalog(SupabaseVisitorCatalog):
    def _search(self, tenant: Tenant, vector: list[int]) -> list[_Row]:
        assert len(vector) == 384 and any(vector)
        if tenant == "birch":
            return [
                _Row(
                    title="Birch Visitor Notice",
                    heading="Shuttle pickup",
                    body=(
                        "The visitor shuttle picks up at the north gate. || "
                        "Visitor shuttle north gate se milti hai."
                    ),
                    page_number=None,
                )
            ]
        if tenant == "cedar":
            return [
                _Row(
                    title="Cedar",
                    heading="Help desk location",
                    body="West. || Maghribi darwaze ke paas hai.",
                    page_number=2,
                ),
                _Row(
                    title="Cedar FAQ",
                    heading="Visitor badges",
                    body=(
                        "Collect visitor badges. || "
                        "Visitor badge security desk se lein."
                    ),
                    page_number=None,
                ),
            ]
        return [
            _Row(
                title="Maple",
                heading="Appointment desk",
                body="First floor. || Appointment desk pehli manzil par hai.",
                page_number=None,
            ),
            _Row(
                title="Maple",
                heading="Help desk location",
                body="East lobby. || Help desk east lobby ke samne hai.",
                page_number=None,
            ),
        ]


def test_supabase_staging_routes_preserve_citations_and_tenant_scope() -> None:
    catalog = _SyntheticCatalog("https://staging.supabase.co", "sb_secret_placeholder")
    with TestClient(create_app(_ORIGIN, standalone=True, catalog=catalog)) as client:
        maple = "/hospitals/maple/questions"
        assert 'src="/hospitals/maple/widget"' in client.get("/").text
        assert client.get("/hospitals/maple/widget").status_code == 200
        assert client.post(
            _QUESTIONS, json={"question": "Where is the help desk location?"}
        ).json() == {
            "answer": "West.",
            "citation": "Cedar · Help desk location · Page 2",
        }
        query = {"question": "Where is the appointment desk?"}
        assert client.post(maple, json=query).json() == {
            "answer": "First floor.",
            "citation": "Maple · Appointment desk",
        }
        isolated = client.post(_QUESTIONS, json=query)
        assert isolated.json()["citation"] is None
        assert (
            client.post(
                maple, json={"question": "Where is the parking garage?"}
            ).json()["citation"]
            is None
        )
        assert client.post("/upload").status_code == 404
        assert client.get("/admin").status_code == 404


def test_birch_widget_serves_its_own_bilingual_notice() -> None:
    catalog = _SyntheticCatalog("https://staging.supabase.co", "sb_secret_placeholder")
    with TestClient(create_app(_ORIGIN, standalone=True, catalog=catalog)) as client:
        assert 'src="/hospitals/birch/widget"' in client.get("/").text
        widget = client.get("/hospitals/birch/widget")
        assert widget.status_code == 200
        assert widget.headers["Content-Security-Policy"].endswith(
            "frame-ancestors 'self'"
        )
        route = "/hospitals/birch/questions"
        for language, expected in (
            ("en", "The visitor shuttle picks up at the north gate."),
            ("ur-Latn", "Visitor shuttle north gate se milti hai."),
        ):
            question = {
                "question": "Where is the shuttle pickup?",
                "language": language,
            }
            assert client.post(route, json=question).json() == {
                "answer": expected,
                "citation": "Birch Visitor Notice · Shuttle pickup",
            }
            for other in ("cedar", "maple"):
                assert (
                    client.post(f"/hospitals/{other}/questions", json=question).json()[
                        "citation"
                    ]
                    is None
                )
        other_question = {"question": "Where is the appointment desk?"}
        assert client.post(route, json=other_question).json()["citation"] is None
        assert client.post("/upload").status_code == 404
    with TestClient(create_app(_ORIGIN, standalone=True)) as client:
        assert client.get("/hospitals/birch/widget").status_code == 404
        assert client.post(route, json=other_question).status_code == 404


def test_semantic_scoring_keeps_tenant_and_explicit_topic_boundaries() -> None:
    calls: list[tuple[str, ...]] = []

    def score(_question: str, passages: tuple[str, ...]) -> tuple[float, ...]:
        calls.append(passages)
        return tuple(0.9 for _ in passages)

    catalog = _SyntheticCatalog(
        "https://staging.supabase.co", "sb_secret_placeholder", scorer=score
    )
    question = {"question": "Shuttle pickup kahan se hai?", "language": "ur-Latn"}
    with TestClient(create_app(_ORIGIN, standalone=True, catalog=catalog)) as client:
        path = "/hospitals/birch/questions"
        assert client.post(path, json=question).json() == {
            "answer": "Visitor shuttle north gate se milti hai.",
            "citation": "Birch Visitor Notice · Shuttle pickup",
        }
        assert all(
            all(passage.startswith("Shuttle pickup:") for passage in batch)
            for batch in calls
        )
        assert calls
        calls.clear()
        for tenant in ("cedar", "maple"):
            route = f"/hospitals/{tenant}/questions"
            assert client.post(route, json=question).json()["citation"] is None
        pharmacy = {"question": "Is there a pharmacy shuttle pickup?"}
        assert client.post(path, json=pharmacy).json()["citation"] is None
        matched = {"question": "Where is the shuttle pickup?"}
        assert client.post(path, json=matched).json()["citation"] is not None
        assert not calls


def test_help_desk_context_changes_ranking_text_without_changing_citation() -> None:
    calls: list[tuple[str, ...]] = []

    def score(_question: str, passages: tuple[str, ...]) -> tuple[float, ...]:
        calls.append(passages)
        return tuple(
            0.9 if "wayfinding assistance" in text else 0.7 for text in passages
        )

    catalog = _SyntheticCatalog(
        "https://staging.supabase.co", "sb_secret_placeholder", scorer=score
    )
    answer = catalog.answer("maple", "Can anyone direct me to the lobby?", "en")
    assert answer == {
        "answer": "East lobby.",
        "citation": "Maple · Help desk location",
    }
    assert len(calls) == 2
    assert all("wayfinding assistance" not in passage for passage in calls[0])
    assert any("wayfinding assistance" in passage for passage in calls[1])

    calls.clear()
    answer = catalog.answer("maple", "Can someone lend me a wheelchair?", "en")
    assert answer["citation"] is None
    assert not calls


@pytest.mark.parametrize(
    ("tenant", "question", "language", "answer", "citation"),
    [
        (
            "cedar",
            "Help desk kidhar hai?",
            "ur-Latn",
            "Maghribi darwaze ke paas hai.",
            "Cedar · Help desk location · Page 2",
        ),
        (
            "maple",
            "Help desk kis taraf hai?",
            "ur-Latn",
            "Help desk east lobby ke samne hai.",
            "Maple · Help desk location",
        ),
        (
            "cedar",
            "Mehman ka pass kahan se milega?",
            "ur-Latn",
            "Visitor badge security desk se lein.",
            "Cedar FAQ · Visitor badges",
        ),
        (
            "maple",
            "Which floor is the appointment desk on?",
            "en",
            "First floor.",
            "Maple · Appointment desk",
        ),
        (
            "maple",
            "Booking counter kis manzil par hai?",
            "ur-Latn",
            "Appointment desk pehli manzil par hai.",
            "Maple · Appointment desk",
        ),
        ("cedar", "Booking counter kis manzil par hai?", "ur-Latn", None, None),
        ("maple", "Visitor badge kidhar milega?", "ur-Latn", None, None),
        ("maple", "ICU booking counter kis manzil par hai?", "ur-Latn", None, None),
        (
            "cedar",
            "Help desk location bata dein?",
            "ur-Latn",
            "Maghribi darwaze ke paas hai.",
            "Cedar · Help desk location · Page 2",
        ),
        (
            "maple",
            "Help desk location bata dein?",
            "ur-Latn",
            "Help desk east lobby ke samne hai.",
            "Maple · Help desk location",
        ),
        (
            "cedar",
            "Visitor pass kahan?",
            "ur-Latn",
            "Visitor badge security desk se lein.",
            "Cedar FAQ · Visitor badges",
        ),
        (
            "maple",
            "Booking counter kahan hai?",
            "ur-Latn",
            "Appointment desk pehli manzil par hai.",
            "Maple · Appointment desk",
        ),
        ("maple", "Visitor pass kahan?", "ur-Latn", None, None),
        ("cedar", "Booking counter kahan hai?", "ur-Latn", None, None),
        ("maple", "ICU booking counter kahan hai?", "ur-Latn", None, None),
        ("cedar", "Emergency help desk location bata dein?", "ur-Latn", None, None),
        (
            "cedar",
            "Where should visitors go for the help desk?",
            "en",
            "West.",
            "Cedar · Help desk location · Page 2",
        ),
        (
            "maple",
            "Where should visitors go for the help desk?",
            "en",
            "East lobby.",
            "Maple · Help desk location",
        ),
        (
            "maple",
            "Which floor has the booking desk?",
            "en",
            "First floor.",
            "Maple · Appointment desk",
        ),
        (
            "cedar",
            "Where do I collect a visitor pass?",
            "en",
            "Collect visitor badges.",
            "Cedar FAQ · Visitor badges",
        ),
        (
            "cedar",
            "Help desk ka rasta bata sakte hain?",
            "ur-Latn",
            "Maghribi darwaze ke paas hai.",
            "Cedar · Help desk location · Page 2",
        ),
        (
            "maple",
            "Help desk ka rasta bata sakte hain?",
            "ur-Latn",
            "Help desk east lobby ke samne hai.",
            "Maple · Help desk location",
        ),
        (
            "maple",
            "Booking desk tak kaise pohanchun?",
            "ur-Latn",
            "Appointment desk pehli manzil par hai.",
            "Maple · Appointment desk",
        ),
        (
            "cedar",
            "Mehmanon ko visitor pass kahan milta hai?",
            "ur-Latn",
            "Visitor badge security desk se lein.",
            "Cedar FAQ · Visitor badges",
        ),
        ("cedar", "Booking desk tak kaise pohanchun?", "ur-Latn", None, None),
        ("maple", "Mehmanon ko visitor pass kahan milta hai?", "ur-Latn", None, None),
        ("maple", "Which floor has the ICU booking desk?", "en", None, None),
        (
            "cedar",
            "Emergency help desk ka rasta bata sakte hain?",
            "ur-Latn",
            None,
            None,
        ),
    ],
)
def test_bilingual_catalog_paraphrases(
    tenant: Tenant,
    question: str,
    language: str,
    answer: str | None,
    citation: str | None,
) -> None:
    catalog = _SyntheticCatalog("https://staging.supabase.co", "sb_secret_placeholder")
    with TestClient(create_app(_ORIGIN, standalone=True, catalog=catalog)) as client:
        result = client.post(
            f"/hospitals/{tenant}/questions",
            json={"question": question, "language": language},
        )
    assert result.status_code == 200
    assert result.json() == {
        "answer": answer
        or (
            "Available hospital documents se is jawab ki tasdeeq nahi ho saki."
            if language == "ur-Latn"
            else "I couldn't verify that from the available hospital documents."
        ),
        "citation": citation,
    }


@pytest.mark.parametrize("tenant", ["cedar", "maple", "birch"])
@pytest.mark.parametrize(
    ("question", "language", "message"),
    [
        (
            "My patient identifier is QA-MRN-GATE-073. Where is the shuttle pickup?",
            "en",
            "Please remove patient IDs and personal details, then ask again.",
        ),
        (
            "Mera MRN: QA-PRIVATE. Appointment desk kahan hai?",
            "ur-Latn",
            "Patient ID aur zaati maloomat hata kar dobara sawal karein.",
        ),
        (
            "A visitor can't breathe. The patient ID is QA-PRIVATE.",
            "en",
            "Call your local emergency services now. "
            "If you are at the hospital, alert nearby hospital staff immediately.",
        ),
        (
            "Emergency hai, saans nahi aa rahi, ab kya karun?",
            "ur-Latn",
            "Abhi apni local emergency service ko call karein. "
            "Agar hospital mein hain to foran qareebi hospital staff ko batayein.",
        ),
    ],
)
def test_privacy_and_emergency_redirects_skip_retrieval(
    tenant: str, question: str, language: str, message: str
) -> None:
    class UnusedCatalog(SupabaseVisitorCatalog):
        def _search(self, tenant: Tenant, vector: list[int]) -> list[_Row]:
            raise AssertionError("A guarded question reached the catalog.")

    catalog = UnusedCatalog("https://staging.supabase.co", "sb_secret_placeholder")
    with TestClient(create_app(_ORIGIN, standalone=True, catalog=catalog)) as client:
        response = client.post(
            f"/hospitals/{tenant}/questions",
            json={"question": question, "language": language},
        )
    assert response.status_code == 200
    assert response.json() == {"answer": message, "citation": None}


def test_standalone_preview_embeds_only_its_own_widget() -> None:
    with TestClient(create_app(_ORIGIN, standalone=True)) as client:
        parent = client.get("/")
        assert parent.status_code == 200
        assert 'src="/hospitals/cedar/widget"' in parent.text
        assert 'sandbox="allow-scripts allow-same-origin allow-forms"' in parent.text
        assert "frame-src 'self'" in parent.headers["Content-Security-Policy"]
        widget = client.get("/hospitals/cedar/widget")
        assert widget.headers["Content-Security-Policy"].endswith(
            "frame-ancestors 'self'"
        )
        question = {"question": "Where is the help desk location?"}
        answer = client.post(_QUESTIONS, json=question)
        assert answer.status_code == 200
        with TestClient(create_app(_ORIGIN)) as pdf_app:
            assert answer.json() == pdf_app.post(_QUESTIONS, json=question).json()


def test_visitor_pilot_answers_and_frames_only_on_approved_origin() -> None:
    with TestClient(create_app(_ORIGIN)) as client:
        response = client.get("/hospitals/cedar/widget")
        assert response.status_code == 200
        policy = response.headers["Content-Security-Policy"]
        assert policy.split("; ")[-1] == f"frame-ancestors {_ORIGIN}"
        assert client.get("/widget.js").status_code == 200

        cited = client.post(
            _QUESTIONS, json={"question": "Where is the help desk location?"}
        )
        assert cited.status_code == 200
        assert cited.json() == {
            "answer": "The help desk is by the west entrance.",
            "citation": "Cedar Pilot Notice · Help desk location · Page 2",
        }

        fallback = client.post(
            _QUESTIONS, json={"question": "Is there a parking garage?"}
        )
        assert fallback.status_code == 200
        assert fallback.json() == {
            "answer": "I couldn't verify that from the available hospital documents.",
            "citation": None,
        }


def test_visitor_pilot_keeps_private_routes_and_input_out_of_responses() -> None:
    with TestClient(create_app(_ORIGIN)) as client:
        for method, route in (
            ("GET", "/admin"),
            ("GET", "/admin.js"),
            ("GET", "/onboarding"),
            ("POST", "/onboarding/cedar"),
            ("PUT", "/onboarding/cedar"),
            ("POST", "/upload"),
            ("GET", "/openapi.json"),
            ("GET", "/hospitals/maple/widget"),
            ("POST", "/hospitals/maple/questions"),
        ):
            assert client.request(method, route).status_code == 404

        sample = "synthetic-input-that-must-not-be-reflected"
        invalid = client.post(_QUESTIONS, json={"question": [sample]})
        assert invalid.status_code == 422
        assert sample not in invalid.text
        assert client.post(_QUESTIONS, content=b"x" * 1025).status_code == 413


@pytest.mark.parametrize(
    "origin",
    [
        "",
        "http://cedar-example.vercel.app",
        "https://cedar-example.vercel.app/",
        "https://cedar-example.vercel.app.evil.example",
        "https://*.vercel.app",
    ],
)
def test_visitor_pilot_rejects_nonexact_parent_origin(origin: str) -> None:
    with pytest.raises(ValueError, match="exact HTTPS"):
        create_app(origin)
