"""HTTP rate-limit middleware security regression tests.

Security controls:
    MED-SEC-014: Sliding window rate limiting.
    MED-SEC-015: Client identity pseudonymization.
    MED-SEC-016: HTTP rate-limit enforcement.
    MED-SEC-008: Standardized error responses.

Risk alignment:
    OWASP API4 - Unrestricted Resource Consumption.
"""

import asyncio
import json
from dataclasses import dataclass, field

import pytest
from starlette.types import ASGIApp, Message, Scope

from medinexus.api.middleware.rate_limit import RateLimitMiddleware
from medinexus.core.rate_limiter import SlidingWindowRateLimiter

REQUEST_ID = "a" * 32
PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"


class FakeClock:
    """Provide deterministic monotonic time."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@dataclass
class DownstreamRecorder:
    """Track downstream execution and received request content."""

    calls: int = 0
    bodies: list[bytes] = field(default_factory=list)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            await send(
                {
                    "type": "lifespan.startup.complete",
                }
            )
            return

        self.calls += 1

        message = await receive()

        self.bodies.append(message.get("body", b""))

        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b"OK",
                "more_body": False,
            }
        )


@pytest.fixture
def clock() -> FakeClock:
    """Create an independent test clock."""

    return FakeClock()


@pytest.fixture
def limiter(clock) -> SlidingWindowRateLimiter:
    """Create an isolated rate-limiting engine."""

    return SlidingWindowRateLimiter(
        max_requests=3,
        window_seconds=10,
        max_clients=2,
        clock=clock,
    )


@pytest.fixture
def downstream() -> DownstreamRecorder:
    """Create an independent downstream execution recorder."""

    return DownstreamRecorder()


@pytest.fixture
def middleware(
    limiter,
    downstream,
) -> RateLimitMiddleware:
    """Connect the real limiter to the HTTP middleware."""

    return RateLimitMiddleware(
        downstream,
        limiter=limiter,
    )


def make_scope(
    client: tuple[str, int] | None = ("192.0.2.10", 12345),
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Scope:
    """Construct a synthetic HTTP request scope."""

    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/synthetic",
        "raw_path": b"/synthetic",
        "query_string": b"",
        "headers": headers or [],
        "client": client,
        "server": ("localhost", 8000),
        "state": {"request_id": REQUEST_ID},
    }


def execute(
    application: ASGIApp,
    scope: Scope,
    body: bytes = b"",
) -> list[Message]:
    """Execute middleware without external network traffic."""

    messages: list[Message] = []

    async def receive():
        return {
            "type": "http.request",
            "body": body,
            "more_body": False,
        }

    async def send(message):
        messages.append(message)

    async def run_application() -> None:
        await application(scope, receive, send)

    asyncio.run(run_application())

    return messages


def response_status(messages: list[Message]) -> int:
    """Extract the recorded HTTP response status."""

    return next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )


def response_headers(
    messages: list[Message],
) -> dict[bytes, bytes]:
    """Extract recorded HTTP response headers."""

    return next(
        dict(message["headers"])
        for message in messages
        if message["type"] == "http.response.start"
    )


def verify_rejection(
    messages: list[Message],
    expected_status: int,
    expected_code: str,
    expected_retry: int,
) -> None:
    """Verify the standardized rate-limit rejection contract."""

    starts = [
        message for message in messages if message["type"] == "http.response.start"
    ]

    assert len(starts) == 1
    assert starts[0]["status"] == expected_status

    headers = response_headers(messages)

    assert headers[b"retry-after"] == (str(expected_retry).encode())

    assert headers[b"cache-control"] == b"no-store"

    assert headers[b"content-type"].startswith(b"application/json")

    body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )

    payload = json.loads(body)

    assert set(payload) == {"error"}

    assert set(payload["error"]) == {
        "code",
        "message",
        "request_id",
    }

    assert payload["error"]["code"] == expected_code
    assert payload["error"]["request_id"] == REQUEST_ID

    assert PRIVATE_MARKER not in body.decode()
    assert "Traceback" not in body.decode()


def exhaust_quota(
    middleware,
    client: tuple[str, int] | None = ("192.0.2.10", 12345),
) -> None:
    """Consume the configured three-request test quota."""

    for _ in range(3):
        messages = execute(
            middleware,
            make_scope(client),
        )

        assert response_status(messages) == 200


# Allowed request behavior.


def test_allowed_request_reaches_downstream(
    middleware,
    downstream,
) -> None:
    """MED-SEC-016: Forward requests with available quota."""

    messages = execute(
        middleware,
        make_scope(),
    )

    assert response_status(messages) == 200
    assert downstream.calls == 1


def test_allowed_request_body_preserved(
    middleware,
    downstream,
) -> None:
    """Preserve accepted request content."""

    body = b"synthetic-payload"

    messages = execute(
        middleware,
        make_scope(),
        body=body,
    )

    assert response_status(messages) == 200
    assert downstream.bodies == [body]


def test_exact_quota_is_allowed(
    middleware,
    downstream,
) -> None:
    """Allow exactly the configured number of requests."""

    exhaust_quota(middleware)

    assert downstream.calls == 3


def test_success_response_has_no_retry_after(
    middleware,
) -> None:
    """Do not add rejection headers to accepted requests."""

    messages = execute(
        middleware,
        make_scope(),
    )

    assert response_status(messages) == 200
    assert b"retry-after" not in response_headers(messages)


# HTTP 429 enforcement.


def test_exhausted_quota_returns_429(
    middleware,
    downstream,
) -> None:
    """MED-SEC-016: Reject requests exceeding client quota."""

    exhaust_quota(middleware)

    messages = execute(
        middleware,
        make_scope(),
        body=PRIVATE_MARKER.encode(),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        10,
    )

    assert downstream.calls == 3
    assert len(downstream.bodies) == 3


def test_repeated_rejections_do_not_reach_downstream(
    middleware,
    downstream,
) -> None:
    """Prevent repeated rejected requests reaching business logic."""

    exhaust_quota(middleware)

    for _ in range(10):
        messages = execute(
            middleware,
            make_scope(),
        )

        verify_rejection(
            messages,
            429,
            "RATE_LIMIT_EXCEEDED",
            10,
        )

    assert downstream.calls == 3


@pytest.mark.parametrize(
    ("elapsed", "expected_retry"),
    [
        (2.25, 8),
        (9.75, 1),
    ],
)
def test_retry_after_reflects_remaining_window(
    middleware,
    clock,
    elapsed: float,
    expected_retry: int,
) -> None:
    """Expose the correctly rounded remaining quota delay."""

    exhaust_quota(middleware)

    clock.advance(elapsed)

    messages = execute(
        middleware,
        make_scope(),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        expected_retry,
    )


def test_quota_recovers_after_window_expiration(
    middleware,
    downstream,
    clock,
) -> None:
    """Resume admission once the client window expires."""

    exhaust_quota(middleware)

    rejected = execute(
        middleware,
        make_scope(),
    )

    assert response_status(rejected) == 429

    clock.advance(10)

    recovered = execute(
        middleware,
        make_scope(),
    )

    assert response_status(recovered) == 200
    assert downstream.calls == 4


# Client identity security.


def test_distinct_clients_have_independent_quotas(
    middleware,
) -> None:
    """MED-SEC-015: Maintain independent client quotas."""

    exhaust_quota(middleware)

    messages = execute(
        middleware,
        make_scope(("192.0.2.20", 12345)),
    )

    assert response_status(messages) == 200


def test_source_port_change_cannot_reset_quota(
    middleware,
) -> None:
    """Prevent source port changes from resetting client quota."""

    exhaust_quota(middleware)

    messages = execute(
        middleware,
        make_scope(("192.0.2.10", 54321)),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        10,
    )


def test_ipv4_mapped_ipv6_shares_quota(
    middleware,
) -> None:
    """Normalize equivalent IPv4 and IPv6 identities."""

    exhaust_quota(middleware)

    messages = execute(
        middleware,
        make_scope(("::ffff:192.0.2.10", 12345)),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        10,
    )


@pytest.mark.parametrize(
    ("header_name", "header_value"),
    [
        (b"x-forwarded-for", b"198.51.100.10"),
        (b"x-real-ip", b"198.51.100.20"),
        (b"cf-connecting-ip", b"198.51.100.30"),
        (b"forwarded", b"for=198.51.100.40"),
    ],
    ids=[
        "forwarded-for",
        "real-ip",
        "cloudflare-connecting-ip",
        "forwarded",
    ],
)
def test_untrusted_headers_cannot_reset_quota(
    middleware,
    downstream,
    header_name: bytes,
    header_value: bytes,
) -> None:
    """Reject quota bypass through untrusted identity headers."""

    exhaust_quota(middleware)

    messages = execute(
        middleware,
        make_scope(
            headers=[
                (header_name, header_value),
            ],
        ),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        10,
    )

    assert downstream.calls == 3


def test_unknown_clients_share_quota(
    middleware,
    downstream,
) -> None:
    """Apply a shared quota to unavailable client identities."""

    exhaust_quota(
        middleware,
        client=None,
    )

    messages = execute(
        middleware,
        make_scope(("invalid-address", 12345)),
    )

    verify_rejection(
        messages,
        429,
        "RATE_LIMIT_EXCEEDED",
        10,
    )

    assert downstream.calls == 3


# HTTP 503 client-capacity enforcement.


def test_client_capacity_exhaustion_returns_503(
    middleware,
    downstream,
    limiter,
) -> None:
    """MED-SEC-016: Reject new clients at full tracking capacity."""

    for address in ["192.0.2.10", "192.0.2.20"]:
        messages = execute(
            middleware,
            make_scope((address, 12345)),
        )

        assert response_status(messages) == 200

    messages = execute(
        middleware,
        make_scope(("192.0.2.30", 12345)),
        body=PRIVATE_MARKER.encode(),
    )

    verify_rejection(
        messages,
        503,
        "SERVICE_UNAVAILABLE",
        10,
    )

    assert downstream.calls == 2
    assert limiter.tracked_clients == 2


def test_client_capacity_recovers_after_expiration(
    middleware,
    downstream,
    limiter,
    clock,
) -> None:
    """Reclaim expired client state and resume admission."""

    execute(
        middleware,
        make_scope(("192.0.2.10", 12345)),
    )

    execute(
        middleware,
        make_scope(("192.0.2.20", 12345)),
    )

    rejected = execute(
        middleware,
        make_scope(("192.0.2.30", 12345)),
    )

    assert response_status(rejected) == 503

    clock.advance(10)

    recovered = execute(
        middleware,
        make_scope(("192.0.2.30", 12345)),
    )

    assert response_status(recovered) == 200
    assert downstream.calls == 3
    assert limiter.tracked_clients == 1


# ASGI lifecycle compatibility.


def test_non_http_scope_bypasses_rate_limiting(
    middleware,
    downstream,
    limiter,
) -> None:
    """Preserve lifecycle communication without consuming quota."""

    messages = execute(
        middleware,
        {"type": "lifespan"},
    )

    assert messages == [
        {"type": "lifespan.startup.complete"},
    ]

    assert limiter.tracked_clients == 0
    assert downstream.calls == 0
