"""Verify the isolated automated testing foundation."""

import asyncio
import re

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from starlette.types import ASGIApp

from medinexus.core.config import Settings


def test_isolated_application_settings(
    test_settings: Settings,
) -> None:
    """Verify deterministic development test settings."""

    assert test_settings.app_name == "MediNexus AI Test"
    assert test_settings.app_env == "development"
    assert test_settings.app_debug is False
    assert test_settings.app_host == "127.0.0.1"


def test_paid_services_disabled(
    test_settings: Settings,
) -> None:
    """Prevent accidental paid-service activation during tests."""

    assert test_settings.allow_paid_services is False


def test_settings_are_immutable(
    test_settings: Settings,
) -> None:
    """Verify that validated settings cannot be modified."""

    with pytest.raises(ValidationError):
        test_settings.app_debug = True  # type: ignore[misc]


def test_resource_limits_are_isolated(
    test_settings: Settings,
) -> None:
    """Verify reduced and deterministic test resource budgets."""

    assert test_settings.max_request_body_bytes == 4096
    assert test_settings.max_upload_bytes == 2048
    assert test_settings.request_timeout_seconds == 1
    assert test_settings.max_concurrent_requests == 2
    assert test_settings.rate_limit_requests == 10
    assert test_settings.rate_limit_max_clients == 100


def test_application_factory_creates_fresh_instance(
    fastapi_test_app: FastAPI,
    test_settings: Settings,
) -> None:
    """Verify application state uses injected settings."""

    from medinexus.api.main import create_app

    second_app = create_app(test_settings)

    assert fastapi_test_app is not second_app
    assert fastapi_test_app.state.settings is test_settings
    assert second_app.state.settings is test_settings


def test_approved_and_blocked_origins(
    test_settings: Settings,
    allowed_origin: str,
    blocked_origin: str,
) -> None:
    """Verify reusable frontend origin fixtures."""

    assert allowed_origin in test_settings.cors_allowed_origins
    assert blocked_origin not in test_settings.cors_allowed_origins


def test_protected_application_health(
    protected_test_app: ASGIApp,
) -> None:
    """Verify that the full ASGI stack handles HTTP requests."""

    async def run_test() -> None:
        transport = httpx.ASGITransport(
            app=protected_test_app,
            client=("192.0.2.10", 12345),
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost",
            trust_env=False,
        ) as client:
            response = await client.get("/health/live")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    asyncio.run(run_test())


def test_protected_application_security_headers(
    protected_test_app: ASGIApp,
) -> None:
    """Verify the test application includes security middleware."""

    async def run_test() -> None:
        transport = httpx.ASGITransport(
            app=protected_test_app,
            client=("192.0.2.20", 12345),
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost",
            trust_env=False,
        ) as client:
            response = await client.get("/health/live")

        assert response.status_code == 200
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Cache-Control"] == "no-store"

        assert re.fullmatch(
            r"[0-9a-f]{32}",
            response.headers["X-Request-ID"],
        )

    asyncio.run(run_test())


def test_synthetic_privacy_marker(
    synthetic_private_marker: str,
) -> None:
    """Verify that the privacy marker is explicitly synthetic."""

    assert synthetic_private_marker.startswith("SYNTHETIC_")
