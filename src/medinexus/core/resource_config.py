"""Validated resource consumption and abuse protection settings."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResourceLimits(BaseModel):
    """Define bounded and immutable application resource limits."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    # HTTP and document limits
    max_request_body_bytes: int = Field(
        default=12 * 1024 * 1024,
        ge=1024,
        le=32 * 1024 * 1024,
    )

    max_upload_bytes: int = Field(
        default=10 * 1024 * 1024,
        ge=1024,
        le=25 * 1024 * 1024,
    )

    max_pdf_pages: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    max_image_pixels: int = Field(
        default=16_000_000,
        ge=1_000_000,
        le=40_000_000,
    )

    # Processing timeouts
    request_timeout_seconds: int = Field(
        default=30,
        ge=1,
        le=120,
    )

    ocr_timeout_seconds: int = Field(
        default=120,
        ge=1,
        le=300,
    )

    llm_timeout_seconds: int = Field(
        default=60,
        ge=1,
        le=180,
    )

    # Concurrency protection
    max_concurrent_requests: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    max_concurrent_ocr_jobs: int = Field(
        default=1,
        ge=1,
        le=4,
    )

    max_concurrent_llm_jobs: int = Field(
        default=2,
        ge=1,
        le=10,
    )

    # Rate-limiting configuration
    rate_limit_requests: int = Field(
        default=60,
        ge=1,
        le=600,
    )

    rate_limit_window_seconds: int = Field(
        default=60,
        ge=1,
        le=3600,
    )

    rate_limit_max_clients: int = Field(
        default=10_000,
        ge=100,
        le=50_000,
    )

    @model_validator(mode="after")
    def validate_resource_policy(self) -> Self:
        """Reject inconsistent resource protection policies."""

        if self.max_upload_bytes >= self.max_request_body_bytes:
            raise ValueError("Upload limit must be smaller than HTTP body limit.")

        if self.max_concurrent_ocr_jobs > self.max_concurrent_requests:
            raise ValueError("OCR concurrency exceeds HTTP concurrency limit.")

        if self.max_concurrent_llm_jobs > self.max_concurrent_requests:
            raise ValueError("LLM concurrency exceeds HTTP concurrency limit.")

        return self
