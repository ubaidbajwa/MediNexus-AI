"""Complete HTTP security stack integration regression tests.

Security controls:
    MED-SEC-003: HTTP security headers.
    MED-SEC-004: Request identification.
    MED-SEC-006: Request monitoring.
    MED-SEC-007: Exception handling.
    MED-SEC-008: Standard error responses.
    MED-SEC-009: Trusted host validation.
    MED-SEC-010: CORS policy.
    MED-SEC-011: Request body protection.
    MED-SEC-012: Concurrency protection.
    MED-SEC-013: Request deadline enforcement.
    MED-SEC-014: Sliding window rate limiting.
    MED-SEC-015: Client identity protection.
    MED-SEC-016: HTTP rate-limit enforcement.
"""

import asyncio
import re

import httpx
import pytest
from fastapi import FastAPI
from starlette.types import ASGIApp

from medinexus.api.main import wrap_application
from medinexus.core.config import Settings

PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"
UNTRUSTED_REQUEST_ID = "a" * 32
WATCHDOG_TIMEOUT = 10


def make_client(
    application: ASGIApp,
    address: str = "192.0.2.10",
) -> httpx.AsyncClient:
    """Create an isolated in-process HTTP client."""

    transport = httpx.ASGITransport(
        app=application,
        raise_app_exceptions=False,
        client=(address, 12345),
    )

    return httpx.AsyncClient(
        transport=transport,
        base_url="http://localhost",
        trust_env=False,
    )


def run_scenario(scenario) -> None:
    """Execute an asynchronous scenario with a test watchdog."""

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


def verify_protected_response(
    response: httpx.Response,
) -> None:
    """Verify outer middleware protections."""

    request_id = response.headers["x-request-id"]

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)

    assert request_id != UNTRUSTED_REQUEST_ID

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"

    assert response.headers["permissions-policy"] == (
        "camera=(), microphone=(), geolocation=()"
    )

    assert "default-src 'none'" in (response.headers["content-security-policy"])

    assert "frame-ancestors 'none'" in (response.headers["content-security-policy"])


def verify_error(
    response: httpx.Response,
    status: int,
    code: str,
) -> None:
    """Verify standardized error responses and outer protections."""

    assert response.status_code == status

    verify_protected_response(response)

    payload = response.json()

    assert set(payload) == {"error"}

    assert set(payload["error"]) == {
        "code",
        "message",
        "request_id",
    }

    assert payload["error"]["code"] == code

    assert payload["error"]["request_id"] == (response.headers["x-request-id"])

    assert PRIVATE_MARKER not in response.text
    assert "Traceback" not in response.text


# Healthy application requests.


@pytest.mark.parametrize(
    ("path", "expected_payload"),
    [
        ("/health/live", {"status": "ok"}),
        ("/health/ready", {"status": "ok"}),
        (
            "/api/v1/status",
            {"status": "ok", "api_version": "v1"},
        ),
    ],
)
def test_health_routes_through_complete_stack(
    protected_test_app: ASGIApp,
    path: str,
    expected_payload: dict[str, str],
) -> None:
    """Verify normal routes through every HTTP middleware."""

    async def scenario() -> None:
        async with make_client(protected_test_app) as client:
            response = await client.get(
                path,
                headers={
                    "X-Request-ID": UNTRUSTED_REQUEST_ID,
                },
            )

        assert response.status_code == 200
        assert response.json() == expected_payload

        verify_protected_response(response)

    run_scenario(scenario)


# Trusted host and CORS boundaries.


def test_invalid_host_retains_outer_security(
    protected_test_app: ASGIApp,
    allowed_origin: str,
) -> None:
    """Reject invalid hosts before CORS and inner middleware."""

    async def scenario() -> None:
        async with make_client(protected_test_app) as client:
            response = await client.get(
                "/health/live",
                headers={
                    "Host": "untrusted.example",
                    "Origin": allowed_origin,
                    "X-Request-ID": UNTRUSTED_REQUEST_ID,
                },
            )

        assert response.status_code == 400

        verify_protected_response(response)

        assert "access-control-allow-origin" not in response.headers

    run_scenario(scenario)


@pytest.mark.parametrize(
    ("origin", "approved"),
    [
        ("http://localhost:3000", True),
        ("https://untrusted.example", False),
    ],
)
def test_cors_policy_through_complete_stack(
    protected_test_app: ASGIApp,
    origin: str,
    approved: bool,
) -> None:
    """Verify cross-origin response permission boundaries."""

    async def scenario() -> None:
        async with make_client(protected_test_app) as client:
            response = await client.get(
                "/health/live",
                headers={"Origin": origin},
            )

        assert response.status_code == 200

        verify_protected_response(response)

        if approved:
            assert response.headers["access-control-allow-origin"] == origin

            exposed = response.headers["access-control-expose-headers"].lower()

            assert "x-request-id" in exposed
            assert "retry-after" in exposed

        else:
            assert "access-control-allow-origin" not in response.headers

        assert "access-control-allow-credentials" not in response.headers

    run_scenario(scenario)


# Request body enforcement.


def test_oversized_body_retains_outer_security(
    protected_test_app: ASGIApp,
    test_settings: Settings,
    allowed_origin: str,
) -> None:
    """Verify body rejection before application route processing."""

    async def scenario() -> None:
        body = PRIVATE_MARKER.encode().ljust(
            test_settings.max_request_body_bytes + 1,
            b"a",
        )

        async with make_client(protected_test_app) as client:
            response = await client.post(
                "/health/live",
                content=body,
                headers={
                    "Origin": allowed_origin,
                    "X-Request-ID": UNTRUSTED_REQUEST_ID,
                },
            )

        verify_error(
            response,
            413,
            "PAYLOAD_TOO_LARGE",
        )

        assert response.headers["access-control-allow-origin"] == allowed_origin

    run_scenario(scenario)


# Rate limiting and identity spoofing.


def test_rate_limit_rejection_through_complete_stack(
    protected_test_app: ASGIApp,
    test_settings: Settings,
    allowed_origin: str,
) -> None:
    """Verify quota exhaustion and spoofing resistance."""

    async def scenario() -> None:
        request_ids = set()

        async with make_client(protected_test_app) as client:
            for _ in range(test_settings.rate_limit_requests):
                response = await client.get("/health/live")

                assert response.status_code == 200

                request_ids.add(response.headers["x-request-id"])

            rejected = await client.get(
                "/health/live",
                headers={
                    "Origin": allowed_origin,
                    "X-Forwarded-For": "198.51.100.10",
                    "X-Real-IP": "198.51.100.20",
                    "X-Request-ID": UNTRUSTED_REQUEST_ID,
                },
            )

        verify_error(
            rejected,
            429,
            "RATE_LIMIT_EXCEEDED",
        )

        assert len(request_ids) == (test_settings.rate_limit_requests)

        assert rejected.headers["x-request-id"] not in request_ids

        retry_after = int(rejected.headers["retry-after"])

        assert 1 <= retry_after <= (test_settings.rate_limit_window_seconds)

        assert rejected.headers["access-control-allow-origin"] == allowed_origin

    run_scenario(scenario)


def test_invalid_hosts_do_not_consume_client_quota(
    protected_test_app: ASGIApp,
    test_settings: Settings,
) -> None:
    """Verify host validation precedes rate limiting."""

    async def scenario() -> None:
        async with make_client(protected_test_app) as client:
            for _ in range(test_settings.rate_limit_requests + 1):
                response = await client.get(
                    "/health/live",
                    headers={"Host": "untrusted.example"},
                )

                assert response.status_code == 400

            for _ in range(test_settings.rate_limit_requests):
                response = await client.get("/health/live")

                assert response.status_code == 200

            rejected = await client.get("/health/live")

        verify_error(
            rejected,
            429,
            "RATE_LIMIT_EXCEEDED",
        )

    run_scenario(scenario)


def test_oversized_requests_consume_rate_limit_quota(
    protected_test_app: ASGIApp,
    test_settings: Settings,
) -> None:
    """Verify rate limiting occurs before body validation."""

    async def scenario() -> None:
        body = b"a" * (test_settings.max_request_body_bytes + 1)

        async with make_client(protected_test_app) as client:
            oversized = await client.post(
                "/health/live",
                content=body,
            )

            verify_error(
                oversized,
                413,
                "PAYLOAD_TOO_LARGE",
            )

            for _ in range(test_settings.rate_limit_requests - 1):
                response = await client.get("/health/live")

                assert response.status_code == 200

            rejected = await client.get("/health/live")

        verify_error(
            rejected,
            429,
            "RATE_LIMIT_EXCEEDED",
        )

    run_scenario(scenario)


# Known residual risk: CORS preflight bypass.


def test_known_preflight_bypass_is_documented(
    protected_test_app: ASGIApp,
    test_settings: Settings,
    allowed_origin: str,
) -> None:
    """MED-RISK-014: Record current preflight bypass behavior."""

    async def scenario() -> None:
        async with make_client(protected_test_app) as client:
            for _ in range(test_settings.rate_limit_requests):
                response = await client.get("/health/live")

                assert response.status_code == 200

            rejected = await client.get("/health/live")

            assert rejected.status_code == 429

            preflight = await client.options(
                "/health/live",
                headers={
                    "Origin": allowed_origin,
                    "Access-Control-Request-Method": "GET",
                },
            )

        # Known limitation, not a desired security guarantee.
        # Revisit this assertion when preflight protection changes.
        assert preflight.status_code == 200

        verify_protected_response(preflight)

        assert preflight.headers["access-control-allow-origin"] == allowed_origin

    run_scenario(scenario)


# Concurrency and resource recovery.


def test_concurrency_rejection_and_recovery(
    fastapi_test_app: FastAPI,
    test_settings: Settings,
) -> None:
    """Verify concurrency protection across the full stack."""

    async def scenario() -> None:
        entered: asyncio.Queue[bool] = asyncio.Queue()
        release = asyncio.Event()

        capacity = test_settings.max_concurrent_requests

        @fastapi_test_app.get("/__test__/hold")
        async def hold():
            entered.put_nowait(True)
            await release.wait()

            return {"status": "ok"}

        application = wrap_application(fastapi_test_app)

        async with make_client(application) as client:
            tasks = [
                asyncio.create_task(client.get("/__test__/hold"))
                for _ in range(capacity)
            ]

            try:
                for _ in range(capacity):
                    await entered.get()

                rejected = await client.get("/health/live")

                verify_error(
                    rejected,
                    503,
                    "SERVICE_UNAVAILABLE",
                )

                assert rejected.headers["retry-after"] == "1"

                release.set()

                responses = await asyncio.gather(*tasks)

                assert all(response.status_code == 200 for response in responses)

                recovered = await client.get("/health/live")

                assert recovered.status_code == 200

                verify_protected_response(recovered)

            finally:
                release.set()

                for task in tasks:
                    if not task.done():
                        task.cancel()

                await asyncio.gather(
                    *tasks,
                    return_exceptions=True,
                )

    run_scenario(scenario)


def test_timeout_cleanup_and_capacity_recovery(
    fastapi_test_app: FastAPI,
    allowed_origin: str,
) -> None:
    """Verify deadline cancellation and resource recovery."""

    async def scenario() -> None:
        blocker = asyncio.Event()
        cleaned = asyncio.Event()

        @fastapi_test_app.get("/__test__/slow")
        async def slow():
            try:
                await blocker.wait()
            finally:
                cleaned.set()

            return {"status": "ok"}

        application = wrap_application(fastapi_test_app)

        async with make_client(application) as client:
            response = await client.get(
                "/__test__/slow",
                headers={"Origin": allowed_origin},
            )

            verify_error(
                response,
                504,
                "REQUEST_TIMEOUT",
            )

            assert cleaned.is_set()

            assert response.headers["access-control-allow-origin"] == allowed_origin

            recovered = await client.get("/health/live")

            assert recovered.status_code == 200

            verify_protected_response(recovered)

    run_scenario(scenario)


# Combined internal exception protection.


def test_internal_failure_retains_outer_security(
    fastapi_test_app: FastAPI,
    allowed_origin: str,
) -> None:
    """Verify exception sanitization across middleware boundaries."""

    @fastapi_test_app.get("/__test__/failure")
    async def failure():
        raise RuntimeError(PRIVATE_MARKER)

    application = wrap_application(fastapi_test_app)

    async def scenario() -> None:
        async with make_client(application) as client:
            response = await client.get(
                "/__test__/failure",
                headers={
                    "Origin": allowed_origin,
                    "X-Request-ID": UNTRUSTED_REQUEST_ID,
                },
            )

            verify_error(
                response,
                500,
                "INTERNAL_ERROR",
            )

            assert response.headers["access-control-allow-origin"] == allowed_origin

            recovered = await client.get("/health/live")

            assert recovered.status_code == 200

    run_scenario(scenario)
