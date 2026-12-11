"""Exception handling and error response security regression tests.

Security controls:
    MED-SEC-007: Secure exception handling.
    MED-SEC-008: Standardized error response schemas.
    MED-SEC-004: Server-generated request identification.
    MED-SEC-005: Restricted operational logging.
"""

import asyncio
import json
import logging
import re

import httpx
import pytest
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from starlette.requests import Request

from medinexus.api.error_handlers import build_error_response
from medinexus.api.main import wrap_application
from medinexus.api.schemas.errors import ErrorDetail, ErrorResponse
from medinexus.core.logging import JsonFormatter

REQUEST_ID = "a" * 32
PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"


def make_request(
    request_id: str | None = REQUEST_ID,
) -> Request:
    """Construct an isolated synthetic HTTP request."""

    state = {}

    if request_id is not None:
        state["request_id"] = request_id

    scope = {
        "type": "http",
        "method": "GET",
        "scheme": "http",
        "path": "/synthetic-error",
        "headers": [],
        "query_string": b"",
        "state": state,
    }

    return Request(scope)


@pytest.mark.parametrize(
    ("status", "expected_code", "expected_message"),
    [
        (
            400,
            "BAD_REQUEST",
            "The request could not be processed.",
        ),
        (
            401,
            "UNAUTHORIZED",
            "Authentication is required.",
        ),
        (
            403,
            "FORBIDDEN",
            "Access is denied.",
        ),
        (
            404,
            "NOT_FOUND",
            "The requested resource was not found.",
        ),
        (
            405,
            "METHOD_NOT_ALLOWED",
            "The request method is not allowed.",
        ),
        (
            409,
            "CONFLICT",
            "The request conflicts with the current state.",
        ),
        (
            413,
            "PAYLOAD_TOO_LARGE",
            "The request exceeds the allowed size.",
        ),
        (
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            "The media type is not supported.",
        ),
        (
            422,
            "VALIDATION_ERROR",
            "The request contains invalid information.",
        ),
        (
            429,
            "RATE_LIMIT_EXCEEDED",
            "Too many requests. Please try again.",
        ),
        (
            500,
            "INTERNAL_ERROR",
            "An unexpected error occurred.",
        ),
        (
            503,
            "SERVICE_UNAVAILABLE",
            "The service is temporarily unavailable.",
        ),
        (
            504,
            "REQUEST_TIMEOUT",
            "The request exceeded the processing deadline.",
        ),
    ],
)
def test_standard_error_catalog(
    status,
    expected_code,
    expected_message,
) -> None:
    """MED-SEC-007: Preserve the standardized error catalog."""

    response = build_error_response(
        make_request(),
        status_code=status,
    )

    assert response.status_code == status

    payload = json.loads(bytes(response.body))

    assert payload == {
        "error": {
            "code": expected_code,
            "message": expected_message,
            "request_id": REQUEST_ID,
        },
    }

    assert response.headers["cache-control"] == "no-store"

    assert response.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize(
    ("status", "expected_code", "expected_message"),
    [
        (
            418,
            "REQUEST_ERROR",
            "The request could not be processed.",
        ),
        (
            451,
            "REQUEST_ERROR",
            "The request could not be processed.",
        ),
        (
            502,
            "INTERNAL_ERROR",
            "An unexpected error occurred.",
        ),
        (
            599,
            "INTERNAL_ERROR",
            "An unexpected error occurred.",
        ),
    ],
)
def test_unknown_status_uses_safe_fallback(
    status,
    expected_code,
    expected_message,
) -> None:
    """MED-SEC-007: Return controlled fallback error responses."""

    response = build_error_response(
        make_request(),
        status_code=status,
    )

    payload = json.loads(bytes(response.body))

    assert response.status_code == status
    assert payload["error"]["code"] == expected_code
    assert payload["error"]["message"] == expected_message
    assert payload["error"]["request_id"] == REQUEST_ID


def test_missing_request_context_is_supported() -> None:
    """MED-SEC-008: Support errors without a request identifier."""

    response = build_error_response(
        make_request(request_id=None),
        status_code=500,
    )

    payload = json.loads(bytes(response.body))

    assert payload["error"]["request_id"] is None
    assert payload["error"]["code"] == "INTERNAL_ERROR"


@pytest.mark.parametrize(
    ("status", "name", "value"),
    [
        (405, "Allow", "GET"),
        (429, "Retry-After", "60"),
        (401, "WWW-Authenticate", "Bearer"),
    ],
)
def test_approved_error_headers_preserved(
    status,
    name,
    value,
) -> None:
    """MED-SEC-007: Preserve approved protocol headers."""

    response = build_error_response(
        make_request(),
        status_code=status,
        headers={name: value},
    )

    assert response.headers[name] == value


def test_unapproved_error_headers_removed() -> None:
    """MED-SEC-007: Prevent arbitrary exception header exposure."""

    response = build_error_response(
        make_request(),
        status_code=500,
        headers={
            "X-Internal-Trace": PRIVATE_MARKER,
            "X-Debug-Information": PRIVATE_MARKER,
            "Set-Cookie": f"synthetic={PRIVATE_MARKER}",
            "Cache-Control": "public",
            "Access-Control-Allow-Origin": "*",
        },
    )

    assert "x-internal-trace" not in response.headers
    assert "x-debug-information" not in response.headers
    assert "set-cookie" not in response.headers
    assert "access-control-allow-origin" not in response.headers
    assert response.headers["cache-control"] == "no-store"
    assert PRIVATE_MARKER not in str(response.headers)


def test_error_header_matching_is_case_insensitive() -> None:
    """MED-SEC-007: Recognize approved headers regardless of case."""

    response = build_error_response(
        make_request(),
        status_code=429,
        headers={"rEtRy-AfTeR": "5"},
    )

    assert response.headers["retry-after"] == "5"


@pytest.mark.parametrize(
    "invalid_request_id",
    [
        "a" * 31,
        "a" * 33,
        "A" * 32,
        "g" * 32,
        PRIVATE_MARKER,
    ],
)
def test_error_schema_rejects_invalid_request_id(
    invalid_request_id,
) -> None:
    """MED-SEC-008: Reject malformed correlation identifiers."""

    with pytest.raises(ValidationError):
        ErrorDetail(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
            request_id=invalid_request_id,
        )


def test_error_detail_rejects_unknown_fields() -> None:
    """MED-SEC-008: Prevent arbitrary error detail fields."""

    with pytest.raises(ValidationError):
        ErrorDetail.model_validate(
            {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred.",
                "request_id": REQUEST_ID,
                "private_data": PRIVATE_MARKER,
            }
        )


def test_error_envelope_rejects_unknown_fields() -> None:
    """MED-SEC-008: Prevent arbitrary top-level error fields."""

    with pytest.raises(ValidationError):
        ErrorResponse.model_validate(
            {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                    "request_id": REQUEST_ID,
                },
                "private_data": PRIVATE_MARKER,
            }
        )


def test_error_detail_is_immutable() -> None:
    """MED-SEC-008: Prevent error detail mutation."""

    detail = ErrorDetail(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred.",
        request_id=REQUEST_ID,
    )

    with pytest.raises(ValidationError):
        detail.message = PRIVATE_MARKER  # type: ignore[misc]


def test_error_envelope_is_immutable() -> None:
    """MED-SEC-008: Prevent error envelope mutation."""

    detail = ErrorDetail(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred.",
        request_id=REQUEST_ID,
    )

    envelope = ErrorResponse(error=detail)

    with pytest.raises(ValidationError):
        envelope.error = detail  # type: ignore[misc]


@pytest.fixture
def error_test_app(fastapi_test_app):
    """Create isolated routes for synthetic exception scenarios."""

    @fastapi_test_app.get("/__test__/http-error")
    async def http_error():
        raise HTTPException(
            status_code=403,
            detail=PRIVATE_MARKER,
            headers={
                "X-Internal-Trace": PRIVATE_MARKER,
            },
        )

    @fastapi_test_app.get("/__test__/unauthorized")
    async def unauthorized():
        raise HTTPException(
            status_code=401,
            detail=PRIVATE_MARKER,
            headers={"WWW-Authenticate": "Bearer"},
        )

    @fastapi_test_app.get("/__test__/validation")
    async def validation_error(value: int):
        return {"value": value}

    @fastapi_test_app.post("/__test__/body-validation")
    async def body_validation(payload: ValidationPayload):
        return payload

    @fastapi_test_app.get("/__test__/internal-error")
    async def internal_error():
        raise RuntimeError(PRIVATE_MARKER)

    return wrap_application(fastapi_test_app)


class ValidationPayload(BaseModel):
    """Synthetic input schema used only for validation testing."""

    quantity: int


def send_request(
    application,
    method: str,
    path: str,
    **kwargs,
) -> httpx.Response:
    """Execute HTTP requests against an isolated ASGI application."""

    async def run_test() -> httpx.Response:
        transport = httpx.ASGITransport(
            app=application,
            raise_app_exceptions=False,
            client=("192.0.2.10", 12345),
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost",
            trust_env=False,
        ) as client:
            return await client.request(
                method,
                path,
                **kwargs,
            )

    return asyncio.run(run_test())


def verify_secure_error(
    response: httpx.Response,
    expected_status: int,
    expected_code: str,
) -> None:
    """Verify the shared application security error contract."""

    assert response.status_code == expected_status

    payload = response.json()

    assert set(payload) == {"error"}

    assert set(payload["error"]) == {
        "code",
        "message",
        "request_id",
    }

    assert payload["error"]["code"] == expected_code
    assert PRIVATE_MARKER not in response.text
    assert "Traceback" not in response.text

    request_id = response.headers["x-request-id"]

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert payload["error"]["request_id"] == request_id

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in response.headers


def test_http_exception_details_not_exposed(
    error_test_app,
) -> None:
    """MED-SEC-007: Sanitize HTTP exception details and headers."""

    response = send_request(
        error_test_app,
        "GET",
        "/__test__/http-error",
    )

    verify_secure_error(response, 403, "FORBIDDEN")

    assert "x-internal-trace" not in response.headers


def test_authentication_challenge_header_preserved(
    error_test_app,
) -> None:
    """MED-SEC-007: Preserve the HTTP authentication challenge."""

    response = send_request(
        error_test_app,
        "GET",
        "/__test__/unauthorized",
    )

    verify_secure_error(response, 401, "UNAUTHORIZED")

    assert response.headers["www-authenticate"] == "Bearer"


def test_missing_route_has_secure_error_envelope(
    error_test_app,
) -> None:
    """MED-SEC-008: Standardize unknown route responses."""

    response = send_request(
        error_test_app,
        "GET",
        "/synthetic-nonexistent-route",
    )

    verify_secure_error(response, 404, "NOT_FOUND")


def test_method_not_allowed_preserves_allow_header(
    error_test_app,
) -> None:
    """MED-SEC-007: Return a secure HTTP 405 response."""

    response = send_request(
        error_test_app,
        "POST",
        "/health/live",
    )

    verify_secure_error(
        response,
        405,
        "METHOD_NOT_ALLOWED",
    )

    assert "GET" in response.headers["allow"]


def test_query_validation_does_not_expose_input(
    error_test_app,
) -> None:
    """MED-SEC-007: Prevent invalid query input exposure."""

    response = send_request(
        error_test_app,
        "GET",
        "/__test__/validation",
        params={"value": PRIVATE_MARKER},
    )

    verify_secure_error(
        response,
        422,
        "VALIDATION_ERROR",
    )


def test_body_validation_does_not_expose_input(
    error_test_app,
) -> None:
    """MED-SEC-007: Prevent invalid JSON field exposure."""

    response = send_request(
        error_test_app,
        "POST",
        "/__test__/body-validation",
        json={"quantity": PRIVATE_MARKER},
    )

    verify_secure_error(
        response,
        422,
        "VALIDATION_ERROR",
    )


def test_unexpected_exception_has_safe_response(
    error_test_app,
) -> None:
    """MED-SEC-007: Prevent unexpected exception detail leakage."""

    response = send_request(
        error_test_app,
        "GET",
        "/__test__/internal-error",
    )

    verify_secure_error(
        response,
        500,
        "INTERNAL_ERROR",
    )


def test_error_response_preserves_approved_cors(
    error_test_app,
    allowed_origin,
) -> None:
    """Verify CORS headers survive centralized error handling."""

    response = send_request(
        error_test_app,
        "GET",
        "/__test__/internal-error",
        headers={"Origin": allowed_origin},
    )

    verify_secure_error(
        response,
        500,
        "INTERNAL_ERROR",
    )

    assert response.headers["access-control-allow-origin"] == allowed_origin


def test_internal_failure_logging_is_restricted(
    error_test_app,
    caplog,
) -> None:
    """MED-SEC-005: Verify sanitized failure monitoring."""

    with caplog.at_level(logging.INFO):
        response = send_request(
            error_test_app,
            "GET",
            "/__test__/internal-error",
            params={"private": PRIVATE_MARKER},
        )

    verify_secure_error(
        response,
        500,
        "INTERNAL_ERROR",
    )

    request_id = response.headers["x-request-id"]

    records = [
        record
        for record in caplog.records
        if getattr(record, "request_id", None) == request_id
    ]

    assert len(records) == 1

    record = records[0]

    assert record.event == "request_failed"
    assert record.status_code == 500
    assert record.levelno == logging.ERROR

    output = JsonFormatter().format(record)

    assert PRIVATE_MARKER not in output
    assert "Traceback" not in output
