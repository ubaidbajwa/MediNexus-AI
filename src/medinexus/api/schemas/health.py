"""Public API health response schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Minimal public health response."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "unavailable"]


class APIStatusResponse(BaseModel):
    """Public versioned API status response."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    api_version: Literal["v1"]
