"""Controlled exception responses without sensitive data exposure."""

from collections.abc import Awaitable, Callable
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from medinexus.api.schemas.errors import ErrorDetail, ErrorResponse

HTTP_ERRORS = {
    400: ("BAD_REQUEST", "The request could not be processed."),
    401: ("UNAUTHORIZED", "Authentication is required."),
    403: ("FORBIDDEN", "Access is denied."),
    404: ("NOT_FOUND", "The requested resource was not found."),
    405: ("METHOD_NOT_ALLOWED", "The request method is not allowed."),
    409: ("CONFLICT", "The request conflicts with the current state."),
    413: ("PAYLOAD_TOO_LARGE", "The request exceeds the allowed size."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "The media type is not supported."),
    422: ("VALIDATION_ERROR", "The request contains invalid information."),
    429: ("RATE_LIMIT_EXCEEDED", "Too many requests. Please try again."),
    500: ("INTERNAL_ERROR", "An unexpected error occurred."),
    503: ("SERVICE_UNAVAILABLE", "The service is temporarily unavailable."),
    504: ("REQUEST_TIMEOUT", "The request exceeded the processing deadline."),
}

ALLOWED_ERROR_HEADERS = frozenset(
    {
        "allow",
        "retry-after",
        "www-authenticate",
    }
)


def build_error_response(
    request: Request,
    status_code: int,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build a controlled response using approved error messages."""

    fallback = (
        ("INTERNAL_ERROR", "An unexpected error occurred.")
        if status_code >= 500
        else ("REQUEST_ERROR", "The request could not be processed.")
    )

    code, message = HTTP_ERRORS.get(status_code, fallback)

    response = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            request_id=getattr(request.state, "request_id", None),
        )
    )

    safe_headers = {
        name: value
        for name, value in (headers or {}).items()
        if name.lower() in ALLOWED_ERROR_HEADERS
    }

    safe_headers["Cache-Control"] = "no-store"

    return JSONResponse(
        status_code=status_code,
        content=response.model_dump(mode="json"),
        headers=safe_headers,
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    """Handle HTTP exceptions without exposing raw details."""

    return build_error_response(
        request=request,
        status_code=exc.status_code,
        headers=dict(exc.headers or {}),
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Reject invalid input without returning submitted values."""

    return build_error_response(
        request=request,
        status_code=422,
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Return a generic response for unexpected server failures."""

    return build_error_response(
        request=request,
        status_code=500,
    )


RegisteredHTTPExceptionHandler = Callable[[Request, Exception], Awaitable[JSONResponse]]


def register_error_handlers(application: FastAPI) -> None:
    """Register centralized exception handling policies."""

    application.add_exception_handler(
        HTTPException,
        cast(
            RegisteredHTTPExceptionHandler,
            http_exception_handler,
        ),
    )

    application.add_exception_handler(
        RequestValidationError,
        cast(
            RegisteredHTTPExceptionHandler,
            validation_exception_handler,
        ),
    )

    application.add_exception_handler(
        Exception,
        unexpected_exception_handler,
    )
