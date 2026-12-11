"""Bounded HTTP request body protection."""

from collections import deque

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from medinexus.api.error_handlers import build_error_response


class RequestBodyLimitMiddleware:
    """Reject oversized or malformed HTTP request bodies."""

    def __init__(
        self,
        app: ASGIApp,
        max_body_bytes: int,
    ) -> None:
        if max_body_bytes <= 0:
            raise ValueError("Request body limit must be positive.")

        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Validate the complete body before downstream processing."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def reject(status_code: int) -> None:
            response = build_error_response(
                request=Request(scope, receive=receive),
                status_code=status_code,
            )
            await response(scope, receive, send)

        content_lengths = [
            value
            for name, value in scope.get("headers", [])
            if name.lower() == b"content-length"
        ]

        declared_length: int | None = None

        if content_lengths:
            if len(content_lengths) != 1:
                await reject(400)
                return

            raw_length = content_lengths[0]

            if not raw_length.isdigit() or len(raw_length) > 20:
                await reject(400)
                return

            declared_length = int(raw_length)

            if declared_length > self.max_body_bytes:
                await reject(413)
                return

        buffered_messages: deque[Message] = deque()
        received_bytes = 0
        buffered_body = bytearray()

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                await reject(400)
                return

            body = message.get("body", b"")
            received_bytes += len(body)

            if received_bytes > self.max_body_bytes:
                await reject(413)
                return

            buffered_body.extend(body)

            if not message.get("more_body", False):
                break

        if declared_length is not None and declared_length != received_bytes:
            await reject(400)
            return

        buffered_messages.append(
            {
                "type": "http.request",
                "body": bytes(buffered_body),
                "more_body": False,
            }
        )

        del buffered_body
        del body
        del message

        async def replay_receive() -> Message:
            if buffered_messages:
                return buffered_messages.popleft()

            return await receive()

        await self.app(scope, replay_receive, send)
