"""HTTP middleware security regression tests.

Security controls:
    MED-SEC-003: HTTP security response headers.
    MED-SEC-004: Server-generated request identification.
    MED-SEC-006: Privacy-conscious request monitoring.
"""

import asyncio
import json
import logging
import re

import pytest
from starlette.types import ASGIApp, Message, Scope

from medinexus.api.middleware.request_context import (
    RequestContextMiddleware,
)
from medinexus.api.middleware.request_logging import (
    RequestLoggingMiddleware,
)
from medinexus.api.middleware.security_headers import (
    SecurityHeadersMiddleware,
)
from medinexus.core.logging import JsonFormatter

REQUEST_ID = "a" * 32
PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"


def make_scope(
    path: str = "/health/live",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Scope:
    """Construct an isolated synthetic HTTP request scope."""

    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers or [],
        "client": ("192.0.2.10", 12345),
        "server": ("localhost", 8000),
        "state": {},
    }


def make_response_app(
    status: int = 200,
    headers: list[tuple[bytes, bytes]] | None = None,
) -> ASGIApp:
    """Create a minimal deterministic ASGI response application."""

    async def application(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": list(headers or []),
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b"OK",
                "more_body": False,
            }
        )

    return application


def execute(
    application: ASGIApp,
    scope: Scope,
    body: bytes = b"",
) -> list[Message]:
    """Execute an ASGI application without external network traffic."""

    messages: list[Message] = []

    async def receive():
        return {
            "type": "http.request",
            "body": body,
            "more_body": False,
        }

    async def send(message):
        messages.append(message)

    async def run_application() -> None:
        await application(scope, receive, send)

    asyncio.run(run_application())

    return messages


def response_headers(
    messages: list[Message],
) -> dict[bytes, bytes]:
    """Extract response headers from recorded ASGI messages."""

    return next(
        dict(message["headers"])
        for message in messages
        if message["type"] == "http.response.start"
    )


def request_log_records(caplog):
    """Select only controlled request monitoring events."""

    return [
        record
        for record in caplog.records
        if getattr(record, "event", None)
        in {
            "request_completed",
            "request_failed",
        }
    ]


# MED-SEC-004: Request context security.


def test_client_supplied_request_id_ignored() -> None:
    """Reject untrusted request correlation identifiers."""

    scope = make_scope(
        headers=[
            (b"x-request-id", REQUEST_ID.encode()),
        ],
    )

    middleware = RequestContextMiddleware(make_response_app())

    messages = execute(middleware, scope)
    headers = response_headers(messages)

    generated = headers[b"x-request-id"].decode()

    assert re.fullmatch(r"[0-9a-f]{32}", generated)
    assert generated != REQUEST_ID
    assert scope["state"]["request_id"] == generated


def test_request_ids_are_unique() -> None:
    """Generate independent identifiers for separate requests."""

    middleware = RequestContextMiddleware(make_response_app())

    first = response_headers(execute(middleware, make_scope()))

    second = response_headers(execute(middleware, make_scope()))

    assert first[b"x-request-id"] != second[b"x-request-id"]


def test_downstream_request_id_overwritten() -> None:
    """Prevent downstream response identifier replacement."""

    scope = make_scope()

    middleware = RequestContextMiddleware(
        make_response_app(
            headers=[
                (b"x-request-id", REQUEST_ID.encode()),
            ],
        )
    )

    messages = execute(middleware, scope)
    headers = response_headers(messages)

    assert headers[b"x-request-id"].decode() == (scope["state"]["request_id"])

    assert headers[b"x-request-id"] != REQUEST_ID.encode()


def test_existing_request_state_preserved() -> None:
    """Preserve unrelated request state and initialize timing."""

    scope = make_scope()
    scope["state"]["existing_value"] = "preserved"

    middleware = RequestContextMiddleware(make_response_app())

    execute(middleware, scope)

    assert scope["state"]["existing_value"] == "preserved"
    assert isinstance(scope["state"]["started_at"], float)
    assert "request_id" in scope["state"]


def test_request_body_preserved() -> None:
    """Ensure context middleware does not alter request bodies."""

    async def application(scope, receive, send):
        message = await receive()

        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": message["body"],
                "more_body": False,
            }
        )

    middleware = RequestContextMiddleware(application)

    messages = execute(
        middleware,
        make_scope(),
        body=b"synthetic-payload",
    )

    body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )

    assert body == b"synthetic-payload"


# MED-SEC-006: Request logging security.


@pytest.mark.parametrize(
    ("status", "expected_event", "expected_level"),
    [
        (200, "request_completed", logging.INFO),
        (400, "request_completed", logging.INFO),
        (429, "request_completed", logging.INFO),
        (500, "request_failed", logging.ERROR),
        (503, "request_failed", logging.ERROR),
    ],
)
def test_request_status_logging(
    caplog,
    status,
    expected_event,
    expected_level,
) -> None:
    """Record response status using controlled event severity."""

    scope = make_scope()
    scope["state"]["request_id"] = REQUEST_ID

    middleware = RequestLoggingMiddleware(make_response_app(status))

    with caplog.at_level(logging.INFO):
        execute(middleware, scope)

    records = request_log_records(caplog)

    assert len(records) == 1

    record = records[0]

    assert record.event == expected_event
    assert record.levelno == expected_level
    assert record.status_code == status
    assert record.request_id == REQUEST_ID
    assert record.duration_ms >= 0


def test_request_exception_propagated(caplog) -> None:
    """Record application failure without swallowing exceptions."""

    async def application(scope, receive, send):
        raise RuntimeError(PRIVATE_MARKER)

    middleware = RequestLoggingMiddleware(application)

    scope = make_scope()
    scope["state"]["request_id"] = REQUEST_ID

    with caplog.at_level(logging.INFO):
        with pytest.raises(RuntimeError, match=PRIVATE_MARKER):
            execute(middleware, scope)

    records = request_log_records(caplog)

    assert len(records) == 1
    assert records[0].event == "request_failed"
    assert records[0].levelno == logging.ERROR

    output = JsonFormatter().format(records[0])

    assert PRIVATE_MARKER not in output


def test_request_cancellation_propagated(caplog) -> None:
    """Record cancellation while preserving cancellation semantics."""

    async def application(scope, receive, send):
        raise asyncio.CancelledError

    middleware = RequestLoggingMiddleware(application)

    with caplog.at_level(logging.INFO):
        with pytest.raises(asyncio.CancelledError):
            execute(middleware, make_scope())

    records = request_log_records(caplog)

    assert len(records) == 1
    assert records[0].event == "request_failed"
    assert records[0].levelno == logging.ERROR


def test_missing_response_logged_as_failure(caplog) -> None:
    """Record incomplete downstream responses as failures."""

    async def application(scope, receive, send):
        return None

    middleware = RequestLoggingMiddleware(application)

    with caplog.at_level(logging.INFO):
        execute(middleware, make_scope())

    records = request_log_records(caplog)

    assert len(records) == 1
    assert records[0].event == "request_failed"


def test_private_request_data_excluded_from_logs(caplog) -> None:
    """Prevent request details from leaking into operational JSON."""

    scope = make_scope(
        path=f"/{PRIVATE_MARKER}",
        headers=[
            (b"authorization", PRIVATE_MARKER.encode()),
        ],
    )

    scope["query_string"] = f"private={PRIVATE_MARKER}".encode()

    scope["state"]["request_id"] = REQUEST_ID

    middleware = RequestLoggingMiddleware(make_response_app())

    with caplog.at_level(logging.INFO):
        execute(
            middleware,
            scope,
            body=PRIVATE_MARKER.encode(),
        )

    records = request_log_records(caplog)

    assert len(records) == 1

    output = JsonFormatter().format(records[0])
    payload = json.loads(output)

    assert PRIVATE_MARKER not in output

    assert set(payload) == {
        "timestamp",
        "level",
        "event",
        "request_id",
        "status_code",
        "duration_ms",
    }


# MED-SEC-003: HTTP security headers.


@pytest.mark.parametrize(
    ("development", "path", "expect_csp"),
    [
        (True, "/docs", False),
        (True, "/docs/oauth2-redirect", False),
        (True, "/health/live", True),
        (False, "/docs", True),
        (False, "/docs/oauth2-redirect", True),
        (False, "/health/live", True),
    ],
    ids=[
        "development-swagger",
        "development-oauth-redirect",
        "development-api",
        "production-swagger-path",
        "production-oauth-path",
        "production-api",
    ],
)
def test_security_header_policy(
    development,
    path,
    expect_csp,
) -> None:
    """Verify security headers and development CSP exceptions."""

    middleware = SecurityHeadersMiddleware(
        make_response_app(),
        development=development,
    )

    headers = response_headers(execute(middleware, make_scope(path)))

    assert headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"referrer-policy"] == b"no-referrer"
    assert headers[b"cache-control"] == b"no-store"

    assert headers[b"permissions-policy"] == (
        b"camera=(), microphone=(), geolocation=()"
    )

    if expect_csp:
        csp = headers[b"content-security-policy"]

        assert b"default-src 'none'" in csp
        assert b"frame-ancestors 'none'" in csp
        assert b"base-uri 'none'" in csp
        assert b"form-action 'none'" in csp

    else:
        assert b"content-security-policy" not in headers


def test_insecure_downstream_headers_overwritten() -> None:
    """Enforce security policy over conflicting response headers."""

    middleware = SecurityHeadersMiddleware(
        make_response_app(
            headers=[
                (b"x-frame-options", b"SAMEORIGIN"),
                (b"cache-control", b"public"),
                (b"referrer-policy", b"unsafe-url"),
                (
                    b"content-security-policy",
                    b"default-src *",
                ),
            ],
        ),
        development=False,
    )

    headers = response_headers(execute(middleware, make_scope()))

    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"cache-control"] == b"no-store"
    assert headers[b"referrer-policy"] == b"no-referrer"

    assert b"default-src 'none'" in (headers[b"content-security-policy"])


# Non-HTTP lifecycle compatibility.


@pytest.mark.parametrize(
    "middleware_name",
    [
        "request-context",
        "request-logging",
        "security-headers",
    ],
)
def test_non_http_scope_preserved(
    middleware_name,
    caplog,
) -> None:
    """Preserve ASGI lifecycle messages through HTTP middleware."""

    async def application(scope, receive, send):
        assert scope["type"] == "lifespan"

        await send(
            {
                "type": "lifespan.startup.complete",
            }
        )

    if middleware_name == "request-context":
        middleware: ASGIApp = RequestContextMiddleware(application)

    elif middleware_name == "request-logging":
        middleware = RequestLoggingMiddleware(application)

    else:
        middleware = SecurityHeadersMiddleware(
            application,
            development=False,
        )

    scope = {"type": "lifespan"}

    with caplog.at_level(logging.INFO):
        messages = execute(middleware, scope)

    assert messages == [{"type": "lifespan.startup.complete"}]

    assert "state" not in scope
    assert not request_log_records(caplog)
