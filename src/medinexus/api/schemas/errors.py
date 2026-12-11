"""Standardized and controlled public API error schemas."""

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    """Safe error information returned to API clients."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    code: str
    message: str
    request_id: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{32}$",
    )


class ErrorResponse(BaseModel):
    """Consistent public API error envelope."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    error: ErrorDetail
