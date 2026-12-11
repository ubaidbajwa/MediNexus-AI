"""Privacy-conscious HTTP request logging middleware."""

from time import perf_counter

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from medinexus.core.logging import get_logger

logger = get_logger(__name__)


class RequestLoggingMiddleware:
    """Record minimal operational request metadata."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Measure request execution without collecting patient data."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started_at = perf_counter()
        status_code: int | None = None
        failed = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)

        except BaseException:
            failed = True
            raise

        finally:
            duration_ms = (perf_counter() - started_at) * 1000
            state = scope.get("state", {})

            event = (
                "request_failed"
                if failed or status_code is None or status_code >= 500
                else "request_completed"
            )

            logger.log(
                40 if event == "request_failed" else 20,
                event,
                extra={
                    "event": event,
                    "request_id": state.get("request_id"),
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
