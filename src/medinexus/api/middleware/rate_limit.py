"""HTTP rate-limit enforcement using bounded client quotas."""

from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from medinexus.api.error_handlers import build_error_response
from medinexus.core.client_identity import ClientIdentityResolver
from medinexus.core.rate_limiter import SlidingWindowRateLimiter


class RateLimitMiddleware:
    """Enforce per-client HTTP request quotas."""

    def __init__(
        self,
        app: ASGIApp,
        limiter: SlidingWindowRateLimiter,
    ) -> None:
        self.app = app
        self.limiter = limiter
        self.identity_resolver = ClientIdentityResolver()

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Reject requests that exceed the configured allowance."""

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_key = self.identity_resolver.resolve(scope)
        decision = self.limiter.check(client_key)

        if not decision.allowed:
            status_code = 503 if decision.capacity_exhausted else 429

            response = build_error_response(
                request=Request(scope, receive=receive),
                status_code=status_code,
                headers={
                    "Retry-After": str(decision.retry_after),
                },
            )

            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
