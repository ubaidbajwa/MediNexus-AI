"""Exercise the exact routes and content exposed by the staging service."""

import pytest
from fastapi.testclient import TestClient

from medinexus.visitor_pilot import create_app

_ORIGIN = "https://cedar-example.vercel.app"
_QUESTIONS = "/hospitals/cedar/questions"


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
