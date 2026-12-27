"""Visitor-only service for the synthetic HTTPS staging pilot."""

import re
from os import getenv
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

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
_PREVIEW = Path(__file__).resolve().parents[2] / "deploy/visitor/index.html"


def create_app(
    parent_origin: str | None = None, *, standalone: bool = False
) -> FastAPI:
    """Serve the Cedar fixture and admit one exact HTTPS iframe parent origin."""
    if parent_origin is None:
        parent_origin = getenv("MEDINEXUS_PILOT_PARENT_ORIGIN", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", parent_origin):
        raise ValueError("Pilot requires one exact HTTPS Vercel origin.")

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
        response = _widget_page("'self'" if standalone else notice.origin)
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @app.post("/hospitals/cedar/questions")
    def ask(question: Question) -> dict[str, str | None]:
        return _answer_indexed(notice, question.question, question.language)

    if standalone:

        @app.get("/", response_class=HTMLResponse)
        def preview() -> HTMLResponse:
            markup = _PREVIEW.read_text(encoding="utf-8").replace(
                "__MEDINEXUS_WIDGET_ORIGIN__", ""
            )
            return HTMLResponse(
                markup,
                headers={
                    "Content-Security-Policy": (
                        "default-src 'none'; frame-src 'self'; "
                        "style-src 'unsafe-inline'; frame-ancestors 'none'; "
                        "base-uri 'none'"
                    ),
                    "X-Robots-Tag": "noindex, nofollow",
                },
            )

    return app
