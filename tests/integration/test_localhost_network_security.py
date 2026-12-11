"""Actual localhost HTTP network security regression tests.

Security controls:
    MED-SEC-003: HTTP security headers.
    MED-SEC-004: Request identification.
    MED-SEC-009: Trusted host validation.
    MED-SEC-010: CORS restrictions.
    MED-SEC-011: Request body protection.
    MED-SEC-016: HTTP rate-limit enforcement.
    MED-SEC-017: Disabled proxy-header trust.
    MED-SEC-018: Disabled access logging.
    MED-SEC-019: Localhost binding.
    MED-SEC-020: Application lifecycle.

All network traffic is restricted to the loopback interface.
"""

import logging
import re
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from medinexus.api.main import create_app, wrap_application

PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"
UNTRUSTED_REQUEST_ID = "a" * 32

STARTUP_TIMEOUT = 10
SHUTDOWN_TIMEOUT = 10
CLIENT_TIMEOUT = 5


@pytest.fixture
def network_server(test_settings):
    """Start a real isolated Uvicorn server on an available port."""

    root = logging.getLogger()

    original_handlers = root.handlers[:]
    original_level = root.level

    application = wrap_application(create_app(test_settings))

    failures: list[BaseException] = []

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as listener:
        listener.bind(("127.0.0.1", 0))

        host, port = listener.getsockname()

        config = uvicorn.Config(
            app=application,
            host=host,
            port=port,
            workers=1,
            proxy_headers=False,
            access_log=False,
            server_header=False,
            log_config=None,
            lifespan="on",
            timeout_keep_alive=5,
            timeout_graceful_shutdown=30,
            limit_concurrency=50,
            backlog=128,
        )

        server = uvicorn.Server(config)

        def run_server() -> None:
            try:
                server.run(sockets=[listener])

            except BaseException as exc:
                failures.append(exc)

        thread = threading.Thread(
            target=run_server,
            name="medinexus-test-server",
            daemon=True,
        )

        thread.start()

        try:
            deadline = time.monotonic() + STARTUP_TIMEOUT

            while not server.started:
                if failures or not thread.is_alive():
                    pytest.fail("Localhost test server failed to start.")

                if time.monotonic() >= deadline:
                    pytest.fail("Localhost test server startup timed out.")

                time.sleep(0.01)

            yield f"http://{host}:{port}", server

        finally:
            try:
                server.should_exit = True

                thread.join(timeout=SHUTDOWN_TIMEOUT)

                if thread.is_alive():
                    server.force_exit = True

                    thread.join(timeout=2)

                assert not thread.is_alive(), "Localhost test server did not stop."

                assert not failures, "Unexpected localhost server failure."

            finally:
                for handler in root.handlers[:]:
                    root.removeHandler(handler)

                    if handler not in original_handlers:
                        handler.close()

                for handler in original_handlers:
                    root.addHandler(handler)

                root.setLevel(original_level)


@pytest.fixture
def network_client(network_server):
    """Create a real HTTP client without proxy environment trust."""

    base_url, _ = network_server

    with httpx.Client(
        base_url=base_url,
        timeout=CLIENT_TIMEOUT,
        trust_env=False,
    ) as client:
        yield client


def verify_protected_response(
    response: httpx.Response,
) -> None:
    """Verify HTTP protections received over a real connection."""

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

    assert "server" not in response.headers


def verify_error(
    response: httpx.Response,
    expected_status: int,
    expected_code: str,
) -> None:
    """Verify standardized errors received over the network."""

    assert response.status_code == expected_status

    verify_protected_response(response)

    payload = response.json()

    assert set(payload) == {"error"}

    assert set(payload["error"]) == {
        "code",
        "message",
        "request_id",
    }

    assert payload["error"]["code"] == expected_code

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
def test_health_endpoints_over_real_network(
    network_client,
    path,
    expected_payload,
) -> None:
    """Verify actual HTTP health and status responses."""

    response = network_client.get(
        path,
        headers={
            "X-Request-ID": UNTRUSTED_REQUEST_ID,
        },
    )

    assert response.status_code == 200
    assert response.json() == expected_payload
    assert response.http_version == "HTTP/1.1"

    verify_protected_response(response)


# Host validation.


def test_untrusted_host_rejected_over_network(
    network_client,
) -> None:
    """Verify trusted host enforcement through Uvicorn."""

    response = network_client.get(
        "/health/live",
        headers={
            "Host": "untrusted.example",
            "X-Request-ID": UNTRUSTED_REQUEST_ID,
        },
    )

    assert response.status_code == 400

    verify_protected_response(response)


# Browser cross-origin policy.


@pytest.mark.parametrize(
    ("origin", "approved"),
    [
        ("http://localhost:3000", True),
        ("https://untrusted.example", False),
    ],
)
def test_cors_policy_over_real_network(
    network_client,
    origin,
    approved,
) -> None:
    """Verify CORS response headers through the HTTP server."""

    response = network_client.get(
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


# Actual request body enforcement.


def test_oversized_request_rejected_over_network(
    network_client,
    test_settings,
    allowed_origin,
) -> None:
    """Verify actual HTTP payload size enforcement."""

    body = PRIVATE_MARKER.encode().ljust(
        test_settings.max_request_body_bytes + 1,
        b"a",
    )

    response = network_client.post(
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

    recovered = network_client.get("/health/live")

    assert recovered.status_code == 200


# Rate limiting and proxy-header trust.


def test_rate_limit_and_proxy_spoofing_over_network(
    network_client,
    test_settings,
) -> None:
    """Verify actual quota enforcement and proxy-header rejection."""

    for _ in range(test_settings.rate_limit_requests):
        response = network_client.get("/health/live")

        assert response.status_code == 200

    rejected = network_client.get(
        "/health/live",
        headers={
            "X-Forwarded-For": "198.51.100.10",
            "X-Real-IP": "198.51.100.20",
            "CF-Connecting-IP": "198.51.100.30",
            "Forwarded": "for=198.51.100.40",
            "X-Request-ID": UNTRUSTED_REQUEST_ID,
        },
    )

    verify_error(
        rejected,
        429,
        "RATE_LIMIT_EXCEEDED",
    )

    retry_after = int(rejected.headers["retry-after"])

    assert 1 <= retry_after <= (test_settings.rate_limit_window_seconds)


# Uvicorn server configuration.


def test_server_security_configuration(
    network_client,
    network_server,
) -> None:
    """Verify hardened test server configuration and HTTP headers."""

    _, server = network_server

    assert server.config.host == "127.0.0.1"
    assert server.config.workers == 1
    assert server.config.proxy_headers is False
    assert server.config.access_log is False
    assert server.config.server_header is False
    assert server.config.timeout_keep_alive == 5
    assert server.config.timeout_graceful_shutdown == 30
    assert server.config.limit_concurrency == 50
    assert server.config.backlog == 128

    response = network_client.get("/health/live")

    assert response.status_code == 200
    assert "server" not in response.headers

    verify_protected_response(response)


# CORS preflight policy.


@pytest.mark.parametrize(
    ("origin", "expected_status"),
    [
        ("http://localhost:3000", 200),
        ("https://untrusted.example", 400),
    ],
)
def test_cors_preflight_over_real_network(
    network_client,
    origin,
    expected_status,
) -> None:
    """Verify approved and rejected preflight requests."""

    response = network_client.options(
        "/health/live",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == expected_status

    verify_protected_response(response)

    if expected_status == 200:
        assert response.headers["access-control-allow-origin"] == origin

    else:
        assert "access-control-allow-origin" not in response.headers


# Request identifier isolation.


def test_request_identifiers_unique_over_network(
    network_client,
) -> None:
    """Verify independent server-generated correlation identifiers."""

    first = network_client.get(
        "/health/live",
        headers={
            "X-Request-ID": UNTRUSTED_REQUEST_ID,
        },
    )

    second = network_client.get(
        "/health/live",
        headers={
            "X-Request-ID": UNTRUSTED_REQUEST_ID,
        },
    )

    assert first.status_code == 200
    assert second.status_code == 200

    verify_protected_response(first)
    verify_protected_response(second)

    assert first.headers["x-request-id"] != (second.headers["x-request-id"])
