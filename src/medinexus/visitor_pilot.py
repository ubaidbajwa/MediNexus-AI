"""Visitor-only service for the synthetic HTTPS staging pilot."""

import re
from os import getenv
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from medinexus.api.error_handlers import register_error_handlers
from medinexus.api.middleware.body_limit import RequestBodyLimitMiddleware
from medinexus.knowledge.documents import DocumentFormat
from medinexus.visitor_demo import (
    Question,
    _answer_indexed,
    _widget_page,
    widget_script,
)
from medinexus.visitor_onboarding import index_hospital

_NOTICE = Path(__file__).with_name("visitor_widget") / "cedar-pilot-notice.pdf"


def create_app(parent_origin: str | None = None) -> FastAPI:
    """Serve the Cedar fixture and admit one exact HTTPS iframe parent origin."""
    if parent_origin is None:
        parent_origin = getenv("MEDINEXUS_PILOT_PARENT_ORIGIN", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.hostingersite\.com", parent_origin):
        raise ValueError("Pilot requires one exact HTTPS Hostinger temporary origin.")

    notice = index_hospital(
        "cedar",
        "Fictional Cedar Hospital",
        "Cedar Pilot Notice",
        parent_origin,
        _NOTICE.read_bytes(),
        DocumentFormat.PDF,
    )
    if notice is None:
        raise RuntimeError("Synthetic pilot notice could not be indexed.")

    app = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False
    )
    register_error_handlers(app)
    app.add_middleware(RequestBodyLimitMiddleware, max_body_bytes=1024)
    app.add_api_route("/widget.js", widget_script, methods=["GET"])

    @app.get("/hospitals/cedar/widget")
    def widget() -> FileResponse:
        response = _widget_page(notice.origin)
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @app.post("/hospitals/cedar/questions")
    def ask(question: Question) -> dict[str, str | None]:
        return _answer_indexed(notice, question.question, question.language)

    return app
