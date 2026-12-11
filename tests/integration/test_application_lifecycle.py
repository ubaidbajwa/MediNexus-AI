"""Application lifecycle and configuration isolation regression tests.

Security controls:
    MED-SEC-001: Validated application configuration.
    MED-SEC-005: Restricted structured logging.
    MED-SEC-020: Application lifecycle.
    MED-SEC-051: Permanent automated regression testing.
"""

import asyncio
import json
import logging

import httpx
import pytest

from medinexus.api.main import create_app, wrap_application
from medinexus.core.config import Settings
from medinexus.core.logging import JsonFormatter

PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"


def settings_with(
    settings: Settings,
    **overrides: object,
) -> Settings:
    """Create an independently validated settings instance."""

    data = settings.model_dump()
    data.update(overrides)

    return Settings.model_validate(data)


def environment_settings(
    settings: Settings,
    environment: str,
) -> Settings:
    """Create validated environment-specific configuration."""

    if environment == "development":
        return settings_with(
            settings,
            app_env="development",
        )

    return settings_with(
        settings,
        app_env=environment,
        app_debug=False,
        trusted_hosts=("api.example.com",),
        cors_allowed_origins=("https://app.example.com",),
    )


@pytest.fixture
def preserve_root_logging():
    """Restore process-wide logging after lifecycle verification."""

    root = logging.getLogger()

    original_handlers = root.handlers[:]
    original_level = root.level

    try:
        yield root

    finally:
        for handler in root.handlers[:]:
            root.removeHandler(handler)

            if handler not in original_handlers:
                handler.close()

        for handler in original_handlers:
            root.addHandler(handler)

        root.setLevel(original_level)


def read_json_logs(output: str) -> list[dict]:
    """Decode structured logging output."""

    return [json.loads(line) for line in output.splitlines() if line.strip()]


# MED-SEC-020: Application lifecycle.


def test_normal_lifecycle_events(
    test_settings,
    preserve_root_logging,
    capsys,
) -> None:
    """Verify startup and shutdown structured events."""

    application = create_app(settings_with(test_settings, log_level="INFO"))

    async def scenario() -> None:
        async with application.router.lifespan_context(application):
            pass

    asyncio.run(scenario())

    records = read_json_logs(capsys.readouterr().out)

    events = [record["event"] for record in records]

    assert events.count("application_started") == 1
    assert events.count("application_stopped") == 1

    assert events.index("application_started") < (events.index("application_stopped"))

    for record in records:
        if record["event"] in {
            "application_started",
            "application_stopped",
        }:
            assert set(record) == {
                "timestamp",
                "level",
                "event",
            }


def test_exceptional_lifecycle_exit_runs_cleanup(
    test_settings,
    preserve_root_logging,
    capsys,
) -> None:
    """Verify cleanup when the lifespan context exits exceptionally."""

    application = create_app(settings_with(test_settings, log_level="INFO"))

    async def scenario() -> None:
        async with application.router.lifespan_context(application):
            raise RuntimeError(PRIVATE_MARKER)

    with pytest.raises(
        RuntimeError,
        match=PRIVATE_MARKER,
    ):
        asyncio.run(scenario())

    output = capsys.readouterr().out

    records = read_json_logs(output)

    events = [record["event"] for record in records]

    assert events.count("application_started") == 1
    assert events.count("application_stopped") == 1
    assert PRIVATE_MARKER not in output


@pytest.mark.parametrize(
    ("configured_level", "expected_level"),
    [
        ("DEBUG", logging.DEBUG),
        ("INFO", logging.INFO),
        ("WARNING", logging.WARNING),
        ("ERROR", logging.ERROR),
        ("CRITICAL", logging.CRITICAL),
    ],
)
def test_lifecycle_uses_injected_logging_level(
    test_settings,
    preserve_root_logging,
    monkeypatch,
    configured_level,
    expected_level,
) -> None:
    """Verify explicit settings are used during application startup."""

    settings = settings_with(
        test_settings,
        log_level=configured_level,
    )

    application = create_app(settings)

    def reject_global_settings():
        raise AssertionError("Unexpected global configuration access.")

    monkeypatch.setattr(
        "medinexus.core.logging.get_settings",
        reject_global_settings,
    )

    async def scenario() -> None:
        async with application.router.lifespan_context(application):
            root = preserve_root_logging

            assert root.level == expected_level
            assert len(root.handlers) == 1

            handler = root.handlers[0]

            assert isinstance(
                handler,
                logging.StreamHandler,
            )

            assert isinstance(
                handler.formatter,
                JsonFormatter,
            )

            assert application.state.settings is settings

    asyncio.run(scenario())


def test_lifecycle_reentry_does_not_duplicate_handlers(
    test_settings,
    preserve_root_logging,
    capsys,
) -> None:
    """Verify repeated lifecycle initialization stays consistent."""

    application = create_app(settings_with(test_settings, log_level="INFO"))

    async def scenario() -> None:
        for _ in range(2):
            async with application.router.lifespan_context(application):
                assert len(preserve_root_logging.handlers) == 1

    asyncio.run(scenario())

    records = read_json_logs(capsys.readouterr().out)

    events = [record["event"] for record in records]

    assert events.count("application_started") == 2
    assert events.count("application_stopped") == 2


# MED-SEC-001: Application configuration isolation.


def test_injected_settings_identity_preserved(
    test_settings,
) -> None:
    """Preserve the exact validated settings instance."""

    application = create_app(test_settings)

    assert application.state.settings is test_settings


def test_independent_application_configuration(
    test_settings,
) -> None:
    """Prevent configuration sharing between distinct instances."""

    first_settings = settings_with(
        test_settings,
        app_name="MediNexus Instance A",
        rate_limit_requests=3,
    )

    second_settings = settings_with(
        test_settings,
        app_name="MediNexus Instance B",
        rate_limit_requests=5,
    )

    first = create_app(first_settings)
    second = create_app(second_settings)

    assert first is not second

    assert first.state.settings is first_settings
    assert second.state.settings is second_settings

    assert first.title == "MediNexus Instance A"
    assert second.title == "MediNexus Instance B"

    assert first.state.settings.rate_limit_requests == 3
    assert second.state.settings.rate_limit_requests == 5


def test_independent_application_state(
    test_settings,
) -> None:
    """Prevent arbitrary application state leaking between instances."""

    first = create_app(test_settings)
    second = create_app(test_settings)

    first.state.synthetic_marker = PRIVATE_MARKER

    assert first.state.synthetic_marker == PRIVATE_MARKER

    assert not hasattr(
        second.state,
        "synthetic_marker",
    )


def test_explicit_factory_settings_ignore_environment_override(
    test_settings,
    monkeypatch,
) -> None:
    """Do not replace explicitly supplied validated configuration."""

    monkeypatch.setenv(
        "APP_NAME",
        "Untrusted Environment Override",
    )

    application = create_app(test_settings)

    assert application.state.settings is test_settings
    assert application.title == test_settings.app_name


def test_independent_application_rate_limit_state(
    test_settings,
) -> None:
    """Prevent separate wrapped applications sharing client quotas."""

    settings = settings_with(
        test_settings,
        rate_limit_requests=1,
    )

    first = wrap_application(create_app(settings))

    second = wrap_application(create_app(settings))

    async def scenario() -> None:
        first_transport = httpx.ASGITransport(
            app=first,
            client=("192.0.2.10", 12345),
        )

        second_transport = httpx.ASGITransport(
            app=second,
            client=("192.0.2.10", 12345),
        )

        async with (
            httpx.AsyncClient(
                transport=first_transport,
                base_url="http://localhost",
                trust_env=False,
            ) as first_client,
            httpx.AsyncClient(
                transport=second_transport,
                base_url="http://localhost",
                trust_env=False,
            ) as second_client,
        ):
            first_allowed = await first_client.get("/health/live")

            first_rejected = await first_client.get("/health/live")

            second_allowed = await second_client.get("/health/live")

            assert first_allowed.status_code == 200
            assert first_rejected.status_code == 429
            assert second_allowed.status_code == 200

    asyncio.run(asyncio.wait_for(scenario(), timeout=10))


# Environment-specific documentation security.


@pytest.mark.parametrize(
    ("environment", "path", "expected_status"),
    [
        ("development", "/docs", 200),
        ("development", "/openapi.json", 200),
        ("development", "/redoc", 404),
        ("staging", "/docs", 404),
        ("staging", "/openapi.json", 404),
        ("staging", "/redoc", 404),
        ("production", "/docs", 404),
        ("production", "/openapi.json", 404),
    ],
)
def test_environment_documentation_policy(
    test_settings,
    environment,
    path,
    expected_status,
) -> None:
    """Restrict interactive documentation by environment."""

    settings = environment_settings(
        test_settings,
        environment,
    )

    application = wrap_application(create_app(settings))

    base_url = (
        "http://localhost"
        if environment == "development"
        else "https://api.example.com"
    )

    async def scenario() -> None:
        transport = httpx.ASGITransport(
            app=application,
            client=("192.0.2.10", 12345),
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url=base_url,
            trust_env=False,
        ) as client:
            response = await client.get(path)

        assert response.status_code == expected_status
        assert response.headers["cache-control"] == "no-store"

        if expected_status == 404:
            assert response.json()["error"]["code"] == "NOT_FOUND"

            if environment != "development":
                assert (
                    "default-src 'none'"
                    in (response.headers["content-security-policy"])
                )

    asyncio.run(asyncio.wait_for(scenario(), timeout=10))


@pytest.mark.parametrize(
    "environment",
    ["development", "staging", "production"],
)
def test_application_debug_mode_disabled(
    test_settings,
    environment,
) -> None:
    """Prevent framework debug responses in every environment."""

    settings = environment_settings(
        test_settings,
        environment,
    )

    application = create_app(settings)

    assert application.debug is False
