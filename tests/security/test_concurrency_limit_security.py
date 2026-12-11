"""Concurrency protection security regression tests.

Security control:
    MED-SEC-012: Bounded concurrent HTTP requests.

Risk alignment:
    OWASP API4 - Unrestricted Resource Consumption.
"""

import asyncio
import json

import pytest
from starlette.types import ASGIApp, Message, Scope

from medinexus.api.middleware.concurrency_limit import (
    ConcurrencyLimitMiddleware,
)

REQUEST_ID = "a" * 32
PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"


def make_scope(path: str = "/synthetic") -> Scope:
    """Create an isolated synthetic HTTP scope."""

    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("192.0.2.10", 12345),
        "server": ("localhost", 8000),
        "state": {"request_id": REQUEST_ID},
    }


async def invoke(
    application: ASGIApp,
    scope: Scope,
) -> list[Message]:
    """Execute a synthetic ASGI request."""

    messages: list[Message] = []

    async def receive():
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    async def send(message):
        messages.append(message)

    await application(scope, receive, send)

    return messages


async def send_success(send) -> None:
    """Return a deterministic successful response."""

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


def response_status(messages: list[Message]) -> int:
    """Extract the ASGI response status."""

    return next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )


def verify_capacity_rejection(
    messages: list[Message],
) -> None:
    """Verify the secure capacity rejection contract."""

    assert response_status(messages) == 503

    starts = [
        message for message in messages if message["type"] == "http.response.start"
    ]

    assert len(starts) == 1

    headers = dict(starts[0]["headers"])

    assert headers[b"retry-after"] == b"1"
    assert headers[b"cache-control"] == b"no-store"

    body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )

    payload = json.loads(body)

    assert payload["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert payload["error"]["request_id"] == REQUEST_ID
    assert PRIVATE_MARKER not in body.decode()


@pytest.mark.parametrize("invalid_limit", [0, -1])
def test_invalid_concurrency_rejected(
    invalid_limit: int,
) -> None:
    """MED-SEC-012: Reject invalid concurrency configuration."""

    async def downstream(scope, receive, send):
        await send_success(send)

    with pytest.raises(ValueError):
        ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=invalid_limit,
        )


def test_sequential_requests_release_slots() -> None:
    """MED-SEC-012: Release capacity after successful requests."""

    async def scenario() -> None:
        downstream_calls = 0

        async def downstream(scope, receive, send):
            nonlocal downstream_calls

            downstream_calls += 1

            await send_success(send)

        middleware = ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=1,
        )

        for _ in range(5):
            messages = await invoke(
                middleware,
                make_scope(),
            )

            assert response_status(messages) == 200

        assert downstream_calls == 5

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


@pytest.mark.parametrize("capacity", [1, 2])
def test_capacity_exhaustion_and_recovery(
    capacity: int,
) -> None:
    """MED-SEC-012: Reject excess requests and recover capacity."""

    async def scenario() -> None:
        entered: asyncio.Queue[bool] = asyncio.Queue()
        release = asyncio.Event()

        downstream_calls = 0
        active = 0
        peak = 0

        async def downstream(scope, receive, send):
            nonlocal downstream_calls, active, peak

            downstream_calls += 1
            active += 1
            peak = max(peak, active)

            try:
                if scope["path"] == "/hold":
                    entered.put_nowait(True)
                    await release.wait()

                await send_success(send)

            finally:
                active -= 1

        middleware = ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=capacity,
        )

        tasks = [
            asyncio.create_task(invoke(middleware, make_scope("/hold")))
            for _ in range(capacity)
        ]

        try:
            for _ in range(capacity):
                await entered.get()

            assert active == capacity

            for _ in range(3):
                rejected = await invoke(
                    middleware,
                    make_scope("/excess"),
                )

                verify_capacity_rejection(rejected)

            assert downstream_calls == capacity
            assert peak == capacity

            release.set()

            completed = await asyncio.gather(*tasks)

            assert all(response_status(messages) == 200 for messages in completed)

            recovered = await invoke(
                middleware,
                make_scope("/recovered"),
            )

            assert response_status(recovered) == 200
            assert downstream_calls == capacity + 1
            assert active == 0
            assert peak == capacity

        finally:
            release.set()

            for task in tasks:
                if not task.done():
                    task.cancel()

            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_exception_releases_concurrency_slot() -> None:
    """MED-SEC-012: Recover capacity after downstream failure."""

    async def scenario() -> None:
        async def downstream(scope, receive, send):
            if scope["path"] == "/fail":
                raise RuntimeError(PRIVATE_MARKER)

            await send_success(send)

        middleware = ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=1,
        )

        with pytest.raises(
            RuntimeError,
            match=PRIVATE_MARKER,
        ):
            await invoke(
                middleware,
                make_scope("/fail"),
            )

        recovered = await invoke(
            middleware,
            make_scope("/recovered"),
        )

        assert response_status(recovered) == 200

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_cancellation_releases_concurrency_slot() -> None:
    """MED-SEC-012: Recover capacity after task cancellation."""

    async def scenario() -> None:
        entered = asyncio.Event()
        release = asyncio.Event()
        cleaned = asyncio.Event()

        async def downstream(scope, receive, send):
            if scope["path"] == "/hold":
                entered.set()

                try:
                    await release.wait()
                finally:
                    cleaned.set()

            await send_success(send)

        middleware = ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=1,
        )

        task = asyncio.create_task(invoke(middleware, make_scope("/hold")))

        try:
            await entered.wait()

            rejected = await invoke(
                middleware,
                make_scope("/excess"),
            )

            verify_capacity_rejection(rejected)

            task.cancel()

            with pytest.raises(asyncio.CancelledError):
                await task

            assert cleaned.is_set()

            recovered = await invoke(
                middleware,
                make_scope("/recovered"),
            )

            assert response_status(recovered) == 200

        finally:
            release.set()

            if not task.done():
                task.cancel()

            await asyncio.gather(
                task,
                return_exceptions=True,
            )

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_non_http_scope_bypasses_concurrency_limit() -> None:
    """MED-SEC-012: Preserve non-HTTP lifecycle messages."""

    async def scenario() -> None:
        entered = asyncio.Event()
        release = asyncio.Event()

        async def downstream(scope, receive, send):
            if scope["type"] == "lifespan":
                await send(
                    {
                        "type": "lifespan.startup.complete",
                    }
                )
                return

            entered.set()
            await release.wait()

            await send_success(send)

        middleware = ConcurrencyLimitMiddleware(
            downstream,
            max_concurrent_requests=1,
        )

        task = asyncio.create_task(invoke(middleware, make_scope()))

        try:
            await entered.wait()

            messages = await invoke(
                middleware,
                {"type": "lifespan"},
            )

            assert messages == [
                {"type": "lifespan.startup.complete"},
            ]

            release.set()

            completed = await task

            assert response_status(completed) == 200

        finally:
            release.set()

            if not task.done():
                task.cancel()

            await asyncio.gather(
                task,
                return_exceptions=True,
            )

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))
