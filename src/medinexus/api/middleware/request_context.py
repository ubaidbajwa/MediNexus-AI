"""Server-generated request identification and timing middleware."""

from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestContextMiddleware:
    """Assign trusted identifiers to incoming HTTP requests."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Create isolated context for each HTTP request."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        started_at = perf_counter()

        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        state["started_at"] = started_at

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)

                headers["X-Request-ID"] = request_id

            await send(message)

        await self.app(scope, receive, send_wrapper)
