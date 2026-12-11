"""Shared and isolated MediNexus AI test fixtures."""

from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from starlette.types import ASGIApp

from medinexus.api.main import create_app, wrap_application
from medinexus.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolate_settings_cache() -> Iterator[None]:
    """Prevent cached application settings leaking between tests."""

    get_settings.cache_clear()

    try:
        yield
    finally:
        get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    """Create deterministic settings without reading the local .env."""

    with patch.dict("os.environ", {}, clear=True):
        return Settings(
            _env_file=None,
            app_name="MediNexus AI Test",
            app_env="development",
            app_debug=False,
            app_host="127.0.0.1",
            app_port=8000,
            allow_paid_services=False,
            trusted_hosts=("localhost", "127.0.0.1"),
            cors_allowed_origins=("http://localhost:3000",),
            cors_allowed_methods=("GET", "POST"),
            cors_allowed_headers=(
                "Content-Type",
                "Authorization",
            ),
            cors_allow_credentials=False,
            max_request_body_bytes=4096,
            max_upload_bytes=2048,
            request_timeout_seconds=1,
            max_concurrent_requests=2,
            max_concurrent_ocr_jobs=1,
            max_concurrent_llm_jobs=2,
            rate_limit_requests=10,
            rate_limit_window_seconds=60,
            rate_limit_max_clients=100,
        )


@pytest.fixture
def fastapi_test_app(test_settings: Settings) -> FastAPI:
    """Create a fresh inner FastAPI application for each test."""

    return create_app(test_settings)


@pytest.fixture
def protected_test_app(fastapi_test_app: FastAPI) -> ASGIApp:
    """Apply the complete production-style HTTP middleware stack."""

    return wrap_application(fastapi_test_app)


@pytest.fixture
def allowed_origin() -> str:
    """Return an approved frontend origin."""

    return "http://localhost:3000"


@pytest.fixture
def blocked_origin() -> str:
    """Return a synthetic unapproved frontend origin."""

    return "https://untrusted.example"


@pytest.fixture
def synthetic_private_marker() -> str:
    """Return synthetic information for privacy regression tests."""

    return "SYNTHETIC_PRIVATE_INFORMATION"
