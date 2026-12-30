"""Local host for the synthetic embeddable visitor FAQ."""

from datetime import UTC, datetime
from os import getenv
from pathlib import Path
from secrets import compare_digest
from tomllib import load
from typing import Annotated
from urllib.parse import parse_qs, urlsplit

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from medinexus.admin_sessions import AdminSessions
from medinexus.api.middleware.body_limit import RequestBodyLimitMiddleware
from medinexus.knowledge.document_answers import retrieve_passage
from medinexus.knowledge.documents import DocumentFormat
from medinexus.knowledge.grounded_generation import (
    AnswerLanguage,
    Completion,
    approved_wording,
    grounded_answer,
)
from medinexus.knowledge.multilingual_embeddings import MultilingualEmbeddings
from medinexus.knowledge.ocr_extraction import TesseractRuntime
from medinexus.knowledge.scanned_pdf_ocr import PdfRasterizerRuntime
from medinexus.knowledge.visitor_faq import is_visiting_hours_question
from medinexus.local_completion import LocalCompletion
from medinexus.visitor_onboarding import (
    HospitalIndex,
    IndexedHospital,
    PublicationIdentity,
    ScannedUploadRuntime,
    index_hospital,
)

_ASSETS = Path(__file__).with_name("visitor_widget")


def _scanned_runtime() -> ScannedUploadRuntime | None:
    values = [
        getenv(key, "")
        for key in (
            "MEDINEXUS_PDFTOPPM_EXE",
            "MEDINEXUS_PDFTOPPM_SHA256",
            "MEDINEXUS_TESSERACT_EXE",
            "MEDINEXUS_TESSDATA_DIR",
            "MEDINEXUS_TESSERACT_SHA256",
            "MEDINEXUS_TESSDATA_ENG_SHA256",
        )
    ]
    if not any(values):
        return None
    if not all(values):
        raise ValueError("Scanned demo uploads require complete OCR provisioning.")
    rasterizer, rasterizer_hash, recognizer, tessdata, exe_hash, model_hash = values
    return ScannedUploadRuntime(
        PdfRasterizerRuntime(Path(rasterizer), rasterizer_hash),
        TesseractRuntime(Path(recognizer), Path(tessdata), exe_hash, model_hash),
    )


_SCANNED_RUNTIME = _scanned_runtime()
_model_dir = getenv("MEDINEXUS_EMBEDDING_DIR")
_EMBEDDINGS = MultilingualEmbeddings(Path(_model_dir)) if _model_dir else None
_llm_port = getenv("MEDINEXUS_LLM_PORT")
_COMPLETE: Completion | None = LocalCompletion(int(_llm_port)) if _llm_port else None


class _FixtureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hospital_name: str
    title: str
    text: str


_Origin = Annotated[
    str, Field(pattern=r"^http://(?:localhost|127\.0\.0\.1):[0-9]{1,5}$")
]
_SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
_TenantKey = Annotated[str, Field(pattern=_SLUG_PATTERN, max_length=40)]


class _DemoConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    widget_origin: _Origin
    allowed_origins: list[_Origin] = Field(min_length=1)
    admin_username: str = Field(min_length=1, max_length=64)
    fixture: _FixtureConfig
    tenant_admins: dict[_TenantKey, _TenantKey] = Field(default_factory=dict)
    admin_session_origin: (
        Annotated[
            str, Field(pattern=r"^https://(?:localhost|127\.0\.0\.1):[0-9]{1,5}$")
        ]
        | None
    ) = None


with Path(getenv("MEDINEXUS_DEMO_CONFIG", "configs/visitor-demo.toml")).open(
    "rb"
) as _config_stream:
    _CONFIG = _DemoConfig.model_validate(load(_config_stream))
_DEFAULT = index_hospital(
    "standalone-demo",
    _CONFIG.fixture.hospital_name,
    _CONFIG.fixture.title,
    _CONFIG.widget_origin,
    _CONFIG.fixture.text.encode("utf-8"),
    DocumentFormat.TEXT,
)
if _DEFAULT is None:
    raise ValueError("Invalid synthetic visitor FAQ configuration.")

_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
_ADMIN_HEADERS = {
    **_HEADERS,
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'none'"
    ),
    "Referrer-Policy": "same-origin",
}
_ORIGINS = frozenset(_CONFIG.allowed_origins)
_INDEX = HospitalIndex(
    Path(getenv("MEDINEXUS_DEMO_DB", "data/local/visitor-demo.sqlite3"))
)
_FORMATS = {
    "text/plain": DocumentFormat.TEXT,
    "text/html": DocumentFormat.HTML,
    "application/pdf": DocumentFormat.PDF,
}
_Slug = Annotated[str, PathParam(pattern=_SLUG_PATTERN, max_length=40)]
_Label = Annotated[str, Query(min_length=1, max_length=100)]
_LOGIN = HTTPBasic(realm="MediNexus local onboarding")
_ADMIN_COOKIE = "__Host-medinexus-admin"
_ADMIN_SESSIONS = AdminSessions()


def _validate_session_configuration() -> None:
    origin = _CONFIG.admin_session_origin
    if origin is None:
        return
    admin_url = urlsplit(origin)
    if (
        not _CONFIG.tenant_admins
        or not admin_url.port
        or admin_url.hostname == urlsplit(_CONFIG.widget_origin).hostname
    ):
        raise ValueError(
            "Local admin sessions require tenant accounts and a separate host."
        )


_validate_session_configuration()


def _require_admin_origin(request: Request) -> None:
    origin = _CONFIG.admin_session_origin
    server = request.scope.get("server")
    if (
        origin is None
        or server is None
        or server[1] != urlsplit(origin).port
        or str(request.base_url).rstrip("/") != origin
    ):
        raise HTTPException(status_code=404)


def _check_admin_write_origin(request: Request) -> None:
    if request.headers.getlist("origin") != [_CONFIG.admin_session_origin]:
        raise HTTPException(status_code=403, detail="Untrusted admin origin.")


async def _require_admin(request: Request) -> str | None:
    if _CONFIG.admin_session_origin is None:
        credentials = await _LOGIN(request)
        if credentials is None:
            raise _invalid_admin_login()
        return _authenticate_admin(credentials.username, credentials.password)

    _require_admin_origin(request)
    session = _ADMIN_SESSIONS.get(request.cookies.get(_ADMIN_COOKIE, ""))
    if (
        session is None
        or _CONFIG.tenant_admins.get(session.username) != session.hospital
    ):
        if request.method == "GET" and request.url.path == "/admin":
            raise HTTPException(
                status_code=303, headers={**_HEADERS, "Location": "/admin/login"}
            )
        raise HTTPException(status_code=401, detail="Sign in as a local admin.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        _check_admin_write_origin(request)
        supplied_tokens = request.headers.getlist("x-csrf-token")
        if len(supplied_tokens) != 1 or not compare_digest(
            supplied_tokens[0].encode(), session.csrf_token.encode()
        ):
            raise HTTPException(status_code=403, detail="Invalid CSRF token.")
    request.state.admin_csrf_token = session.csrf_token
    return session.hospital


def _authenticate_admin(username: str, submitted_password: str) -> str | None:
    if _CONFIG.tenant_admins:
        slug = _CONFIG.tenant_admins.get(username)
        if slug is not None:
            suffix = username.upper().replace("-", "_")
            password = getenv(f"MEDINEXUS_DEMO_TENANT_PASSWORD_{suffix}")
            if (
                password
                and len(password) >= 16
                and compare_digest(submitted_password.encode(), password.encode())
            ):
                return slug
        raise _invalid_admin_login()

    password = getenv("MEDINEXUS_DEMO_ADMIN_PASSWORD")
    if not password or len(password) < 16:
        raise HTTPException(
            status_code=503, detail="Local admin login is unconfigured."
        )
    user_matches = compare_digest(username.encode(), _CONFIG.admin_username.encode())
    password_matches = compare_digest(submitted_password.encode(), password.encode())
    if not (user_matches and password_matches):
        raise _invalid_admin_login()
    return None


def _invalid_admin_login() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid admin login.",
        headers={"WWW-Authenticate": f'Basic realm="{_LOGIN.realm}"'},
    )


_AdminScope = Annotated[str | None, Depends(_require_admin)]


def _require_hospital_scope(admin_scope: str | None, slug: str) -> None:
    if admin_scope is not None and admin_scope != slug:
        raise HTTPException(status_code=403, detail="Hospital is outside your scope.")


def _check_upload_origin(request: Request) -> None:
    if _CONFIG.admin_session_origin is not None:
        # The session dependency requires the exact admin origin and a CSRF token.
        return
    origin = request.headers.get("origin")
    if origin is not None and origin not in _ORIGINS:
        raise HTTPException(status_code=403, detail="Untrusted onboarding origin.")


class _DemoBodyLimits:
    def __init__(self, app: ASGIApp) -> None:
        self.upload = RequestBodyLimitMiddleware(app, max_body_bytes=256 * 1024)
        self.question = RequestBodyLimitMiddleware(app, max_body_bytes=1024)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_upload = scope["type"] == "http" and scope["path"].startswith("/onboarding/")
        await (self.upload if is_upload else self.question)(scope, receive, send)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(_DemoBodyLimits)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    question: str = Field(strict=True, min_length=1, max_length=120)
    language: AnswerLanguage = "en"


@app.get("/", response_class=HTMLResponse)
def host_page() -> HTMLResponse:
    return HTMLResponse(
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MediNexus embed test</title>
<body style="margin:2rem;background:#eef3f2">
<iframe title="MediNexus visitor assistant"
 src="{_CONFIG.widget_origin}/widget"
 style="width:min(100%,420px);height:490px;border:0"></iframe>
</body></html>""",
        headers=_HEADERS,
    )


@app.get("/widget", response_class=FileResponse)
def widget() -> FileResponse:
    return _widget_page(" ".join(_CONFIG.allowed_origins))


def _widget_page(frame_ancestors: str) -> FileResponse:
    return FileResponse(
        _ASSETS / "index.html",
        headers={
            **_HEADERS,
            "Content-Security-Policy": (
                "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                "connect-src 'self'; base-uri 'none'; form-action 'none'; "
                f"frame-ancestors {frame_ancestors}"
            ),
        },
    )


@app.get("/widget.js", response_class=FileResponse)
def widget_script() -> FileResponse:
    return FileResponse(
        _ASSETS / "widget.js", media_type="text/javascript", headers=_HEADERS
    )


@app.get("/admin", response_class=HTMLResponse)
def onboarding_screen(request: Request, admin_scope: _AdminScope) -> HTMLResponse:
    options = "".join(
        f'<option value="{origin}">{origin}</option>'
        for origin in _CONFIG.allowed_origins
    )
    return HTMLResponse(
        (_ASSETS / "admin.html")
        .read_text(encoding="utf-8")
        .replace("<!-- allowed-origins -->", options)
        .replace("__ASSIGNED_HOSPITAL__", admin_scope or "")
        .replace(
            "__ADMIN_CSRF_TOKEN__", getattr(request.state, "admin_csrf_token", "")
        ),
        headers=_ADMIN_HEADERS,
    )


@app.get("/admin/login", response_class=FileResponse)
def admin_login_page(request: Request) -> FileResponse:
    _require_admin_origin(request)
    return FileResponse(
        _ASSETS / "admin-login.html",
        media_type="text/html",
        headers={
            **_ADMIN_HEADERS,
            "Content-Security-Policy": _ADMIN_HEADERS[
                "Content-Security-Policy"
            ].replace("form-action 'none'", "form-action 'self'"),
        },
    )


@app.post("/admin/login")
async def admin_login(request: Request) -> RedirectResponse:
    _require_admin_origin(request)
    _check_admin_write_origin(request)
    media_type = request.headers.get("content-type", "").split(";", 1)[0]
    if media_type != "application/x-www-form-urlencoded":
        raise HTTPException(status_code=415, detail="Expected a sign-in form.")
    try:
        fields = parse_qs(
            (await request.body()).decode("ascii"),
            strict_parsing=True,
            max_num_fields=2,
            errors="strict",
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sign-in form.") from None
    if fields.keys() != {"username", "password"}:
        raise HTTPException(status_code=400, detail="Invalid sign-in form.")
    username = fields["username"][0]
    try:
        hospital = _authenticate_admin(username, fields["password"][0])
    except HTTPException:
        raise HTTPException(
            status_code=401, detail="Invalid admin login.", headers=_HEADERS
        ) from None
    if hospital is None:
        raise HTTPException(
            status_code=401, detail="A hospital admin account is required."
        )
    _ADMIN_SESSIONS.revoke(request.cookies.get(_ADMIN_COOKIE, ""))
    key = _ADMIN_SESSIONS.create(username, hospital)
    if key is None:
        raise HTTPException(
            status_code=503, detail="Local admin sessions are at capacity."
        )
    response = RedirectResponse("/admin", status_code=303, headers=_HEADERS)
    response.set_cookie(
        _ADMIN_COOKIE, key, secure=True, httponly=True, samesite="strict"
    )
    return response


@app.post("/admin/logout")
def admin_logout(request: Request, admin_scope: _AdminScope) -> Response:
    _require_admin_origin(request)
    _ADMIN_SESSIONS.revoke(request.cookies.get(_ADMIN_COOKIE, ""))
    response = Response(status_code=204, headers=_HEADERS)
    response.delete_cookie(_ADMIN_COOKIE, secure=True, httponly=True, samesite="strict")
    return response


@app.get("/admin.js", response_class=FileResponse)
def onboarding_script() -> FileResponse:
    return FileResponse(
        _ASSETS / "admin.js", media_type="text/javascript", headers=_HEADERS
    )


@app.post("/questions")
def ask(request: Question) -> dict[str, str | None]:
    return _answer_indexed(_DEFAULT, request.question, request.language)


@app.get("/onboarding")
def onboarding_catalog(
    response: Response, admin_scope: _AdminScope
) -> dict[str, list[dict[str, object]]]:
    response.headers.update(_HEADERS)
    return {
        "hospitals": [
            {
                "slug": hospital.slug,
                "document_title": hospital.document_title,
                **_onboarding_result(
                    hospital.slug,
                    hospital.origin,
                    hospital.publication,
                    published=hospital.published,
                ),
            }
            for hospital in _INDEX.list_hospitals(admin_scope)
        ]
    }


@app.post("/onboarding/{slug}", status_code=201)
def onboard_hospital(
    request: Request,
    slug: _Slug,
    hospital_name: _Label,
    document_title: _Label,
    origin: Annotated[str, Query(max_length=40)],
    data: Annotated[bytes, Body(media_type="text/plain")],
    admin_scope: _AdminScope,
) -> dict[str, object]:
    _require_hospital_scope(admin_scope, slug)
    _check_upload_origin(request)
    if origin not in _ORIGINS:
        raise HTTPException(status_code=422, detail="Origin is not configured.")
    indexed = _index_upload(request, slug, hospital_name, document_title, origin, data)
    if not _INDEX.add(slug, indexed):
        raise HTTPException(status_code=409, detail="Hospital slot unavailable.")
    return _onboarding_result(
        slug, indexed.origin, indexed.document.publication_identity()
    )


@app.put("/onboarding/{slug}")
def replace_document(
    request: Request,
    slug: _Slug,
    document_title: _Label,
    data: Annotated[bytes, Body(media_type="text/plain")],
    admin_scope: _AdminScope,
) -> dict[str, object]:
    _require_hospital_scope(admin_scope, slug)
    _check_upload_origin(request)
    previous = _INDEX.get_staged(slug)
    if previous is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    indexed = _index_upload(request, slug, slug, document_title, previous.origin, data)
    if not _INDEX.replace(slug, previous, indexed):
        raise HTTPException(status_code=409, detail="Document changed during indexing.")
    return _onboarding_result(
        slug, indexed.origin, indexed.document.publication_identity()
    )


@app.post("/onboarding/{slug}/publish", status_code=204)
def publish_document(
    request: Request,
    slug: _Slug,
    approval: PublicationIdentity,
    admin_scope: _AdminScope,
) -> Response:
    _require_hospital_scope(admin_scope, slug)
    _check_upload_origin(request)
    if not _INDEX.publish(slug, approval):
        raise HTTPException(
            status_code=409,
            detail="Document cannot be published. Recheck the staged version.",
        )
    return Response(status_code=204, headers=_HEADERS)


def _index_upload(
    request: Request,
    slug: str,
    hospital_name: str,
    document_title: str,
    origin: str,
    data: bytes,
) -> IndexedHospital:
    media_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    document_format = _FORMATS.get(media_type)
    if document_format is None:
        raise HTTPException(status_code=415, detail="Use a TXT, HTML, or native PDF.")
    try:
        indexed = index_hospital(
            slug,
            hospital_name,
            document_title,
            origin,
            data,
            document_format,
            _SCANNED_RUNTIME,
        )
    except ValueError:
        indexed = None
    if indexed is None:
        raise HTTPException(
            status_code=422, detail="No supported administrative passages found."
        )
    return indexed


def _onboarding_result(
    slug: str, origin: str, approval: PublicationIdentity, *, published: bool = False
) -> dict[str, object]:
    return {
        "widget_url": f"{_CONFIG.widget_origin}/hospitals/{slug}/widget",
        "preview_url": f"{origin}/preview/{slug}",
        "allowed_origin": origin,
        "document_sha256": approval.sha256,
        "publication": approval.model_dump(mode="json"),
        "published": published,
    }


@app.get("/preview/{slug}", response_class=HTMLResponse)
def hospital_preview(slug: _Slug) -> HTMLResponse:
    if _INDEX.get(slug) is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    return HTMLResponse(
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MediNexus hospital embed preview</title>
<body style="margin:2rem;background:#eef3f2">
<iframe title="MediNexus visitor assistant"
 src="{_CONFIG.widget_origin}/hospitals/{slug}/widget"
 style="width:min(100%,420px);height:490px;border:0"></iframe>
</body></html>""",
        headers=_HEADERS,
    )


@app.get("/hospitals/{slug}/widget", response_class=FileResponse)
def hospital_widget(slug: _Slug) -> FileResponse:
    indexed = _INDEX.get(slug)
    if indexed is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    return _widget_page(indexed.origin)


@app.post("/hospitals/{slug}/questions")
def ask_hospital(slug: _Slug, request: Question) -> dict[str, str | None]:
    return _answer_indexed(_INDEX.get(slug), request.question, request.language)


def _answer_indexed(
    indexed: IndexedHospital | None, question: str, language: AnswerLanguage
) -> dict[str, str | None]:
    fallback_text = (
        "Available hospital documents se is jawab ki tasdeeq nahi ho saki."
        if language == "ur-Latn"
        else "I couldn't verify that from the available hospital documents."
    )
    fallback = {
        "answer": fallback_text,
        "citation": None,
    }
    if indexed is None or datetime.now(UTC) >= indexed.expires_at:
        return fallback
    title = indexed.document.title
    if is_visiting_hours_question(question) and indexed.visitor_hours:
        first, second = indexed.visitor_hours
        hours = (
            f"Visiting hours {first} aur {second} hain."
            if language == "ur-Latn"
            else f"Visiting hours are {first} and {second}."
        )
        return {
            "answer": hours,
            "citation": f"{title} · {indexed.visitor_section}",
        }
    passage = retrieve_passage(
        question,
        indexed.chunks,
        scorer=_EMBEDDINGS.scores if _EMBEDDINGS else None,
        language=language,
    )
    if passage is None:
        return fallback
    answer = (
        grounded_answer(
            question, passage.text, language, _COMPLETE, heading=passage.heading
        )
        if _COMPLETE is not None
        else approved_wording(passage.text, language)
    )
    if not answer:
        return fallback
    section = f"{title} · {passage.heading}"
    if passage.page is not None:
        section += f" · Page {passage.page}"
    return {"answer": answer, "citation": section}
