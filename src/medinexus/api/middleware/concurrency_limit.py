"""Bounded per-worker HTTP concurrency protection."""

import asyncio

from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from medinexus.api.error_handlers import build_error_response


class ConcurrencyLimitMiddleware:
    """Reject excess concurrent HTTP requests without queueing."""

    def __init__(
        self,
        app: ASGIApp,
        max_concurrent_requests: int,
    ) -> None:
        if max_concurrent_requests <= 0:
            raise ValueError("Concurrency limit must be positive.")

        self.app = app
        self.max_concurrent_requests = max_concurrent_requests
        self._active_requests = 0
        self._lock = asyncio.Lock()

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Enforce the configured concurrent request capacity."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        admitted = False

        async with self._lock:
            if self._active_requests < self.max_concurrent_requests:
                self._active_requests += 1
                admitted = True

        if not admitted:
            response = build_error_response(
                request=Request(scope, receive=receive),
                status_code=503,
                headers={"Retry-After": "1"},
            )

            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)

        finally:
            self._active_requests -= 1
