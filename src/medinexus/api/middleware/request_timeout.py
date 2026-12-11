"""Deadline-based HTTP request timeout protection."""

import asyncio
import math

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from medinexus.api.error_handlers import build_error_response


class RequestTimeoutMiddleware:
    """Enforce a cooperative deadline for HTTP request processing."""

    def __init__(
        self,
        app: ASGIApp,
        timeout_seconds: float,
    ) -> None:
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("Request timeout must be positive and finite.")

        self.app = app
        self.timeout_seconds = timeout_seconds

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Cancel overdue HTTP processing without duplicate responses."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal response_started

            if message["type"] == "http.response.start":
                response_started = True

            await send(message)

        deadline = asyncio.timeout(self.timeout_seconds)

        try:
            async with deadline:
                await self.app(scope, receive, send_wrapper)

        except TimeoutError:
            # Do not confuse an application-raised TimeoutError
            # with expiration of the middleware deadline.
            if not deadline.expired():
                raise

            # HTTP status and headers cannot be replaced once sent.
            if response_started:
                raise

            response = build_error_response(
                request=Request(scope, receive=receive),
                status_code=504,
            )

            await response(scope, receive, send)
