"""Bounded in-memory sliding window rate-limiting engine."""

import math
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    """Immutable result of a rate limit evaluation."""

    allowed: bool
    remaining: int
    retry_after: int
    capacity_exhausted: bool = False


class SlidingWindowRateLimiter:
    """Enforce bounded per-client rolling request quotas."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: int,
        max_clients: int,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if max_requests <= 0:
            raise ValueError("Request limit must be positive.")

        if window_seconds <= 0:
            raise ValueError("Rate limit window must be positive.")

        if max_clients <= 0:
            raise ValueError("Client capacity must be positive.")

        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self._clock = clock

        self._clients: OrderedDict[str, deque[float]] = OrderedDict()

    @property
    def tracked_clients(self) -> int:
        """Return the number of currently tracked client records."""

        return len(self._clients)

    def _prune_expired_clients(self, cutoff: float) -> None:
        """Remove clients whose entire request history has expired."""

        while self._clients:
            oldest_key = next(iter(self._clients))
            timestamps = self._clients[oldest_key]

            if timestamps and timestamps[-1] > cutoff:
                break

            self._clients.popitem(last=False)

    def check(self, client_key: str) -> RateLimitDecision:
        """Evaluate and consume one request allowance."""

        if not client_key or len(client_key) > 128:
            raise ValueError("Invalid rate limit client identifier.")

        now = self._clock()
        cutoff = now - self.window_seconds

        self._prune_expired_clients(cutoff)

        timestamps = self._clients.get(client_key)

        if timestamps is None:
            if len(self._clients) >= self.max_clients:
                oldest = next(iter(self._clients.values()))

                retry_after = max(
                    1,
                    math.ceil(oldest[-1] + self.window_seconds - now),
                )

                return RateLimitDecision(
                    allowed=False,
                    remaining=0,
                    retry_after=retry_after,
                    capacity_exhausted=True,
                )

            timestamps = deque()
            self._clients[client_key] = timestamps

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= self.max_requests:
            retry_after = max(
                1,
                math.ceil(timestamps[0] + self.window_seconds - now),
            )

            return RateLimitDecision(
                allowed=False,
                remaining=0,
                retry_after=retry_after,
            )

        timestamps.append(now)

        self._clients.move_to_end(client_key)

        return RateLimitDecision(
            allowed=True,
            remaining=self.max_requests - len(timestamps),
            retry_after=0,
        )
