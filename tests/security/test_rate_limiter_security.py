"""Sliding window rate-limiting engine security regression tests.

Security control:
    MED-SEC-014: Bounded sliding window rate limiting.

Risk alignment:
    OWASP API4 - Unrestricted Resource Consumption.
"""

from dataclasses import FrozenInstanceError

import pytest

from medinexus.core.rate_limiter import (
    RateLimitDecision,
    SlidingWindowRateLimiter,
)


class FakeClock:
    """Provide deterministic monotonic time for security tests."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Clock cannot move backwards.")

        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    """Create an independent clock for each test."""

    return FakeClock()


@pytest.fixture
def limiter(clock: FakeClock) -> SlidingWindowRateLimiter:
    """Create a small isolated rate-limiting engine."""

    return SlidingWindowRateLimiter(
        max_requests=3,
        window_seconds=10,
        max_clients=2,
        clock=clock,
    )


# Configuration security.


@pytest.mark.parametrize(
    ("max_requests", "window_seconds", "max_clients"),
    [
        (0, 10, 2),
        (-1, 10, 2),
        (3, 0, 2),
        (3, -1, 2),
        (3, 10, 0),
        (3, 10, -1),
    ],
    ids=[
        "zero-request-quota",
        "negative-request-quota",
        "zero-window",
        "negative-window",
        "zero-client-capacity",
        "negative-client-capacity",
    ],
)
def test_invalid_configuration_rejected(
    max_requests: int,
    window_seconds: int,
    max_clients: int,
) -> None:
    """MED-SEC-014: Reject invalid rate-limiting configuration."""

    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(
            max_requests=max_requests,
            window_seconds=window_seconds,
            max_clients=max_clients,
        )


@pytest.mark.parametrize(
    "client_key",
    ["", "a" * 129],
    ids=[
        "empty-client-key",
        "oversized-client-key",
    ],
)
def test_invalid_client_key_rejected(
    limiter,
    client_key: str,
) -> None:
    """Reject invalid keys without allocating client state."""

    with pytest.raises(ValueError):
        limiter.check(client_key)

    assert limiter.tracked_clients == 0


def test_maximum_client_key_length_accepted(limiter) -> None:
    """Accept a client identifier at the allowed length boundary."""

    decision = limiter.check("a" * 128)

    assert decision.allowed is True
    assert limiter.tracked_clients == 1


# Quota enforcement.


def test_initial_client_state_is_empty(limiter) -> None:
    """Start without allocated client tracking state."""

    assert limiter.tracked_clients == 0


def test_request_quota_decreases_correctly(limiter) -> None:
    """Consume exactly one quota unit per accepted request."""

    for expected_remaining in [2, 1, 0]:
        decision = limiter.check("client-a")

        assert decision.allowed is True
        assert decision.remaining == expected_remaining
        assert decision.retry_after == 0
        assert decision.capacity_exhausted is False

    assert limiter.tracked_clients == 1


def test_exhausted_quota_rejected(limiter) -> None:
    """Reject requests after the configured quota is exhausted."""

    for _ in range(3):
        assert limiter.check("client-a").allowed is True

    decision = limiter.check("client-a")

    assert decision.allowed is False
    assert decision.remaining == 0
    assert decision.retry_after == 10
    assert decision.capacity_exhausted is False


def test_rejected_requests_do_not_extend_window(
    limiter,
    clock,
) -> None:
    """Prevent rejected requests from prolonging quota exhaustion."""

    for _ in range(3):
        assert limiter.check("client-a").allowed is True

    clock.advance(4)

    for _ in range(20):
        decision = limiter.check("client-a")

        assert decision.allowed is False
        assert decision.retry_after == 6

    clock.advance(6)

    recovered = limiter.check("client-a")

    assert recovered.allowed is True
    assert recovered.remaining == 2


def test_client_quotas_are_independent(limiter) -> None:
    """Keep separate quotas for distinct client identities."""

    for _ in range(3):
        assert limiter.check("client-a").allowed is True

    assert limiter.check("client-a").allowed is False

    decision = limiter.check("client-b")

    assert decision.allowed is True
    assert decision.remaining == 2
    assert limiter.tracked_clients == 2


# Sliding window expiration.


def test_exact_window_boundary_releases_quota(
    limiter,
    clock,
) -> None:
    """Expire timestamps exactly at the sliding window boundary."""

    for _ in range(3):
        limiter.check("client-a")

    clock.advance(9.75)

    decision = limiter.check("client-a")

    assert decision.allowed is False
    assert decision.retry_after == 1

    clock.advance(0.25)

    decision = limiter.check("client-a")

    assert decision.allowed is True
    assert decision.remaining == 2


def test_sliding_window_expires_only_oldest_request(
    limiter,
    clock,
) -> None:
    """Release expired quota without resetting newer timestamps."""

    limiter.check("client-a")

    clock.advance(2)
    limiter.check("client-a")

    clock.advance(2)
    limiter.check("client-a")

    clock.advance(6)

    decision = limiter.check("client-a")

    assert decision.allowed is True
    assert decision.remaining == 0

    rejected = limiter.check("client-a")

    assert rejected.allowed is False
    assert rejected.retry_after == 2


@pytest.mark.parametrize(
    ("elapsed", "expected_retry"),
    [
        (0.0, 10),
        (2.25, 8),
        (9.75, 1),
    ],
)
def test_retry_after_rounded_up(
    limiter,
    clock,
    elapsed: float,
    expected_retry: int,
) -> None:
    """Return positive Retry-After values rounded up to seconds."""

    for _ in range(3):
        limiter.check("client-a")

    clock.advance(elapsed)

    decision = limiter.check("client-a")

    assert decision.allowed is False
    assert decision.retry_after == expected_retry


# Client-state capacity protection.


def test_client_capacity_exhaustion_rejects_new_client(
    limiter,
) -> None:
    """Prevent unbounded client-state allocation."""

    assert limiter.check("client-a").allowed is True
    assert limiter.check("client-b").allowed is True

    decision = limiter.check("client-c")

    assert decision.allowed is False
    assert decision.remaining == 0
    assert decision.capacity_exhausted is True
    assert decision.retry_after == 10
    assert limiter.tracked_clients == 2


def test_existing_clients_keep_quota_at_capacity(
    limiter,
) -> None:
    """Permit existing clients with quota at full client capacity."""

    limiter.check("client-a")
    limiter.check("client-b")

    assert limiter.check("client-c").allowed is False

    existing = limiter.check("client-a")

    assert existing.allowed is True
    assert existing.remaining == 1
    assert limiter.tracked_clients == 2


def test_active_clients_not_evicted_by_new_keys(
    limiter,
) -> None:
    """Prevent new identities from resetting active client quotas."""

    for _ in range(3):
        limiter.check("client-a")

    limiter.check("client-b")

    for index in range(50):
        decision = limiter.check(f"synthetic-client-{index}")

        assert decision.allowed is False
        assert decision.capacity_exhausted is True
        assert limiter.tracked_clients == 2

    existing = limiter.check("client-a")

    assert existing.allowed is False
    assert existing.capacity_exhausted is False


def test_expired_client_state_reclaimed(
    limiter,
    clock,
) -> None:
    """Reclaim expired client state and admit new identities."""

    limiter.check("client-a")

    clock.advance(2)
    limiter.check("client-b")

    assert limiter.tracked_clients == 2

    clock.advance(8)

    decision = limiter.check("client-c")

    assert decision.allowed is True
    assert decision.capacity_exhausted is False
    assert limiter.tracked_clients == 2

    existing = limiter.check("client-b")

    assert existing.allowed is True
    assert existing.remaining == 1


def test_capacity_retry_after_uses_oldest_active_client(
    limiter,
    clock,
) -> None:
    """Calculate client capacity recovery from oldest activity."""

    limiter.check("client-a")

    clock.advance(2)
    limiter.check("client-b")

    clock.advance(2)
    limiter.check("client-a")

    decision = limiter.check("client-c")

    assert decision.allowed is False
    assert decision.capacity_exhausted is True
    assert decision.retry_after == 8

    clock.advance(8)

    recovered = limiter.check("client-c")

    assert recovered.allowed is True
    assert limiter.tracked_clients == 2


# Decision integrity.


def test_rate_limit_decision_is_immutable() -> None:
    """Prevent mutation of an existing rate-limit decision."""

    decision = RateLimitDecision(
        allowed=False,
        remaining=0,
        retry_after=10,
        capacity_exhausted=False,
    )

    with pytest.raises(FrozenInstanceError):
        decision.allowed = True  # type: ignore[misc]
