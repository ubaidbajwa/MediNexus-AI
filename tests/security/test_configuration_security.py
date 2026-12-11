"""Configuration security regression tests.

Security controls:
    MED-SEC-001: Validated application configuration.
    MED-SEC-002: Resource configuration validation.
"""

from collections.abc import Callable
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from medinexus.core.config import Settings
from medinexus.core.resource_config import ResourceLimits


def build_settings(**overrides: object) -> Settings:
    """Construct settings without local environment dependencies."""

    with patch.dict("os.environ", {}, clear=True):
        settings_constructor: Callable[..., Settings] = Settings
        return settings_constructor(
            _env_file=None,
            **overrides,
        )


@pytest.mark.parametrize(
    "overrides",
    [
        {"allow_paid_services": True},
        {"app_env": "invalid-environment"},
        {"app_port": 0},
        {"app_port": 65536},
        # Intentional unsafe input: development binding must reject it.
        {"app_host": "0.0.0.0"},  # noqa: S104
        {"app_debug": True, "app_env": "production"},
        {"trusted_hosts": ()},
        {"trusted_hosts": ("*",)},
        {"trusted_hosts": ("invalid host",)},
        {"trusted_hosts": ("https://example.com",)},
        {"cors_allowed_origins": ("*",)},
        {"cors_allowed_origins": ("ftp://example.com",)},
        {"cors_allowed_origins": ("http://",)},
        {"cors_allowed_origins": ("http://user@example.com",)},
        {"cors_allowed_origins": ("http://example.com/path",)},
        {"cors_allowed_origins": ("http://example.com?x=1",)},
        {"cors_allowed_origins": ("http://example.com#fragment",)},
        {"cors_allowed_origins": ("http://example.com:99999",)},
        {"cors_allowed_methods": ("*",)},
        {"cors_allowed_headers": ("*",)},
    ],
    ids=[
        "paid-services-prohibited",
        "invalid-environment",
        "port-below-minimum",
        "port-above-maximum",
        "non-loopback-development-host",
        "production-debug-prohibited",
        "empty-trusted-hosts",
        "wildcard-trusted-host",
        "whitespace-trusted-host",
        "url-as-trusted-host",
        "wildcard-origin",
        "unsupported-origin-scheme",
        "missing-origin-host",
        "origin-user-information",
        "origin-path",
        "origin-query",
        "origin-fragment",
        "invalid-origin-port",
        "wildcard-method",
        "wildcard-header",
    ],
)
def test_unsafe_configuration_rejected(overrides) -> None:
    """MED-SEC-001: Reject unsafe application configuration."""

    with pytest.raises(ValidationError):
        build_settings(**overrides)


def test_production_requires_https_origins() -> None:
    """MED-SEC-001: Reject insecure production CORS origins."""

    with pytest.raises(ValidationError):
        build_settings(
            app_env="production",
            trusted_hosts=("api.example.com",),
            cors_allowed_origins=("http://app.example.com",),
        )


def test_production_rejects_localhost_trusted_host() -> None:
    """MED-SEC-001: Reject development hosts in production."""

    with pytest.raises(ValidationError):
        build_settings(
            app_env="production",
            trusted_hosts=("localhost",),
            cors_allowed_origins=("https://app.example.com",),
        )


def test_valid_production_configuration_accepted() -> None:
    """MED-SEC-001: Accept valid production settings."""

    settings = build_settings(
        app_env="production",
        app_debug=False,
        trusted_hosts=("api.example.com",),
        cors_allowed_origins=("https://app.example.com",),
    )

    assert settings.app_env == "production"
    assert settings.app_debug is False
    assert settings.allow_paid_services is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"max_request_body_bytes": 0},
        {"max_upload_bytes": 0},
        {"max_pdf_pages": 101},
        {"max_image_pixels": 0},
        {"request_timeout_seconds": 0},
        {"max_concurrent_requests": 0},
        {"rate_limit_max_clients": 50001},
    ],
    ids=[
        "invalid-body-budget",
        "invalid-upload-budget",
        "invalid-pdf-budget",
        "invalid-image-budget",
        "invalid-request-deadline",
        "invalid-concurrency",
        "invalid-client-capacity",
    ],
)
def test_invalid_resource_limits_rejected(overrides) -> None:
    """MED-SEC-002: Reject out-of-range resource budgets."""

    with pytest.raises(ValidationError):
        ResourceLimits(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        {
            "max_request_body_bytes": 4096,
            "max_upload_bytes": 4096,
        },
        {
            "max_concurrent_requests": 2,
            "max_concurrent_ocr_jobs": 3,
        },
        {
            "max_concurrent_requests": 2,
            "max_concurrent_llm_jobs": 3,
        },
    ],
    ids=[
        "upload-must-be-smaller-than-body",
        "ocr-concurrency-exceeds-http",
        "llm-concurrency-exceeds-http",
    ],
)
def test_inconsistent_resource_limits_rejected(overrides) -> None:
    """MED-SEC-002: Reject inconsistent resource budgets."""

    with pytest.raises(ValidationError):
        ResourceLimits(**overrides)
