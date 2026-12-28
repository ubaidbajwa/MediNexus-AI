"""Visitor-only service for the synthetic HTTPS staging pilot."""

import re
from dataclasses import replace
from hashlib import sha256
from os import getenv
from pathlib import Path
from uuid import uuid5

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from medinexus.api.error_handlers import register_error_handlers
from medinexus.api.middleware.body_limit import RequestBodyLimitMiddleware
from medinexus.knowledge.document_answers import build_chunks
from medinexus.knowledge.documents import ContentFingerprint, DocumentFormat
from medinexus.visitor_demo import (
    Question,
    _answer_indexed,
    _widget_page,
    widget_script,
)
from medinexus.visitor_onboarding import index_hospital
from medinexus.visitor_supabase import SupabaseVisitorCatalog, VisitorCatalogUnavailable

_NOTICE = Path(__file__).with_name("visitor_widget") / "cedar-pilot-notice.pdf"
_PREVIEW = Path(__file__).resolve().parents[2] / "deploy/visitor/index.html"
_SYNTHETIC_PASSAGE = "Help desk location: The help desk is by the west entrance."


def create_app(
    parent_origin: str | None = None,
    *,
    standalone: bool = False,
    catalog: SupabaseVisitorCatalog | None = None,
) -> FastAPI:
    """Serve the Cedar fixture and admit one exact HTTPS iframe parent origin."""
    if parent_origin is None:
        parent_origin = getenv("MEDINEXUS_PILOT_PARENT_ORIGIN", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", parent_origin):
        raise ValueError("Pilot requires one exact HTTPS Vercel origin.")

    pdf_bytes = _NOTICE.read_bytes()
    notice = index_hospital(
        "cedar",
        "Fictional Cedar Hospital",
        "Cedar Pilot Notice",
        parent_origin,
        _SYNTHETIC_PASSAGE.encode() if standalone else pdf_bytes,
        DocumentFormat.TEXT if standalone else DocumentFormat.PDF,
    )
    if notice is None:
        raise RuntimeError("Synthetic pilot notice could not be indexed.")
    if standalone:
        # The bundled fixture's page anchor is checked against the source PDF in tests.
        # Serverless startup does not need to launch the PDF parser subprocess.
        fingerprint = ContentFingerprint(
            sha256=sha256(pdf_bytes).hexdigest(), size_bytes=len(pdf_bytes)
        )
        notice = replace(
            notice,
            document=replace(
                notice.document,
                version_id=uuid5(notice.document.document_id, fingerprint.sha256),
                fingerprint=fingerprint,
            ),
            chunks=build_chunks(((_SYNTHETIC_PASSAGE, 2),)),
        )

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
        if catalog is not None:
            try:
                return catalog.answer("cedar", question.question, question.language)
            except VisitorCatalogUnavailable:
                raise HTTPException(status_code=503) from None
        return _answer_indexed(notice, question.question, question.language)

    if catalog is not None:

        @app.get("/hospitals/maple/widget")
        def maple_widget() -> FileResponse:
            return widget()

        @app.post("/hospitals/maple/questions")
        def ask_maple(question: Question) -> dict[str, str | None]:
            try:
                return catalog.answer("maple", question.question, question.language)
            except VisitorCatalogUnavailable:
                raise HTTPException(status_code=503) from None

        @app.get("/hospitals/birch/widget")
        def birch_widget() -> FileResponse:
            return widget()

        @app.post("/hospitals/birch/questions")
        def ask_birch(question: Question) -> dict[str, str | None]:
            try:
                return catalog.answer("birch", question.question, question.language)
            except VisitorCatalogUnavailable:
                raise HTTPException(status_code=503) from None

    if standalone:

        @app.get("/", response_class=HTMLResponse)
        def preview() -> HTMLResponse:
            markup = _PREVIEW.read_text(encoding="utf-8").replace(
                "__MEDINEXUS_WIDGET_ORIGIN__", ""
            )
            if catalog is not None:
                markup = markup.replace("</html>", _CATALOG_FRAMES + "</html>")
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


_CATALOG_FRAMES = """<h2>Fictional Maple Hospital</h2>
<iframe title="Maple Hospital visitor assistant"
        sandbox="allow-scripts allow-same-origin allow-forms"
        src="/hospitals/maple/widget"></iframe>
<h2>Fictional Birch Hospital</h2>
<iframe title="Birch Hospital visitor assistant"
        sandbox="allow-scripts allow-same-origin allow-forms"
        src="/hospitals/birch/widget"></iframe>
"""
