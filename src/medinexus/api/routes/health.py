"""Application health and public API status endpoints."""

from fastapi import APIRouter

from medinexus.api.schemas.health import (
    APIStatusResponse,
    HealthResponse,
)

health_router = APIRouter(
    prefix="/health",
    tags=["Health"],
)

status_router = APIRouter(
    tags=["Status"],
)


@health_router.get("/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    """Check whether the application process is responsive."""
    return HealthResponse(status="ok")


@health_router.get("/ready", response_model=HealthResponse)
async def readiness() -> HealthResponse:
    """Report readiness of the initial dependency-free application."""
    return HealthResponse(status="ok")


@status_router.get("/status", response_model=APIStatusResponse)
async def api_status() -> APIStatusResponse:
    """Return the public API status."""
    return APIStatusResponse(
        status="ok",
        api_version="v1",
    )
