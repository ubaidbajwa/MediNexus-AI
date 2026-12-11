"""HTTP security headers for the application."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class SecurityHeadersMiddleware:
    """Apply security headers to HTTP responses."""

    def __init__(
        self,
        app: ASGIApp,
        development: bool = False,
    ) -> None:
        self.app = app
        self.development = development

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Apply security policies without buffering responses."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)

                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"

                headers["Permissions-Policy"] = (
                    "camera=(), microphone=(), geolocation=()"
                )

                headers["Cache-Control"] = "no-store"

                is_dev_docs = self.development and scope.get("path") in {
                    "/docs",
                    "/docs/oauth2-redirect",
                }

                if not is_dev_docs:
                    headers["Content-Security-Policy"] = (
                        "default-src 'none'; "
                        "frame-ancestors 'none'; "
                        "base-uri 'none'; "
                        "form-action 'none'"
                    )

            await send(message)

        await self.app(scope, receive, send_wrapper)
