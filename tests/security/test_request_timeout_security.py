"""Request timeout security regression tests.

Security control:
    MED-SEC-013: HTTP request deadline enforcement.

Risk alignment:
    OWASP API4 - Unrestricted Resource Consumption.
"""

import asyncio
import json

import pytest
from starlette.types import ASGIApp, Message, Scope

from medinexus.api.middleware.body_limit import (
    RequestBodyLimitMiddleware,
)
from medinexus.api.middleware.request_timeout import (
    RequestTimeoutMiddleware,
)

REQUEST_ID = "a" * 32
PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"
TEST_TIMEOUT = 0.1
WATCHDOG_TIMEOUT = 5


def make_scope(path: str = "/synthetic") -> Scope:
    """Construct an isolated HTTP request scope."""

    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("192.0.2.10", 12345),
        "server": ("localhost", 8000),
        "state": {"request_id": REQUEST_ID},
    }


async def default_receive() -> Message:
    """Return a deterministic empty request body."""

    return {
        "type": "http.request",
        "body": b"",
        "more_body": False,
    }


async def invoke(
    application: ASGIApp,
    scope: Scope,
    receive=default_receive,
    messages: list[Message] | None = None,
) -> list[Message]:
    """Execute an ASGI request without network traffic."""

    captured = messages if messages is not None else []

    async def send(message):
        captured.append(message)

    await application(scope, receive, send)

    return captured


async def send_success(send) -> None:
    """Return a deterministic successful HTTP response."""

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
    """Extract the recorded HTTP response status."""

    return next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )


def verify_timeout_response(
    messages: list[Message],
) -> None:
    """Verify the standardized timeout response contract."""

    starts = [
        message for message in messages if message["type"] == "http.response.start"
    ]

    assert len(starts) == 1
    assert starts[0]["status"] == 504

    headers = dict(starts[0]["headers"])

    assert headers[b"cache-control"] == b"no-store"

    body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )

    payload = json.loads(body)

    assert payload == {
        "error": {
            "code": "REQUEST_TIMEOUT",
            "message": ("The request exceeded the processing deadline."),
            "request_id": REQUEST_ID,
        },
    }

    assert PRIVATE_MARKER not in body.decode()
    assert "Traceback" not in body.decode()


# Invalid deadline configuration.


@pytest.mark.parametrize(
    "invalid_timeout",
    [
        0,
        -1,
        float("inf"),
        float("-inf"),
        float("nan"),
    ],
    ids=[
        "zero-timeout",
        "negative-timeout",
        "positive-infinity",
        "negative-infinity",
        "not-a-number",
    ],
)
def test_invalid_timeout_rejected(
    invalid_timeout: float,
) -> None:
    """MED-SEC-013: Reject invalid timeout configuration."""

    async def downstream(scope, receive, send):
        await send_success(send)

    with pytest.raises(ValueError):
        RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=invalid_timeout,
        )


# Normal request execution.


def test_fast_request_completes_successfully() -> None:
    """MED-SEC-013: Preserve successful requests."""

    async def scenario() -> None:
        async def downstream(scope, receive, send):
            await send_success(send)

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages = await invoke(
            middleware,
            make_scope(),
        )

        assert response_status(messages) == 200

        assert messages[-1]["body"] == b"OK"

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


# Deadline enforcement.


def test_slow_processing_returns_safe_timeout() -> None:
    """MED-SEC-013: Cancel slow asynchronous processing."""

    async def scenario() -> None:
        blocker = asyncio.Event()
        entered = asyncio.Event()

        async def downstream(scope, receive, send):
            entered.set()

            await blocker.wait()

            await send_success(send)

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages = await invoke(
            middleware,
            make_scope(),
        )

        assert entered.is_set()

        verify_timeout_response(messages)

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


def test_timeout_executes_downstream_cleanup() -> None:
    """MED-SEC-013: Execute finally blocks on cancellation."""

    async def scenario() -> None:
        blocker = asyncio.Event()
        cleaned = asyncio.Event()
        cancelled = asyncio.Event()

        async def downstream(scope, receive, send):
            try:
                await blocker.wait()

            except asyncio.CancelledError:
                cancelled.set()
                raise

            finally:
                cleaned.set()

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages = await invoke(
            middleware,
            make_scope(),
        )

        verify_timeout_response(messages)

        assert cancelled.is_set()
        assert cleaned.is_set()

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


def test_slow_body_reception_returns_timeout() -> None:
    """MED-SEC-013: Apply the deadline to request uploads."""

    async def scenario() -> None:
        blocker = asyncio.Event()
        downstream_calls = 0
        receive_started = asyncio.Event()
        receive_cleaned = asyncio.Event()

        async def slow_receive():
            receive_started.set()

            try:
                await blocker.wait()

            finally:
                receive_cleaned.set()

            return {
                "type": "http.request",
                "body": b"synthetic",
                "more_body": False,
            }

        async def downstream(scope, receive, send):
            nonlocal downstream_calls

            downstream_calls += 1

            await send_success(send)

        bounded_app = RequestBodyLimitMiddleware(
            downstream,
            max_body_bytes=1024,
        )

        middleware = RequestTimeoutMiddleware(
            bounded_app,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages = await invoke(
            middleware,
            make_scope(),
            receive=slow_receive,
        )

        verify_timeout_response(messages)

        assert receive_started.is_set()
        assert receive_cleaned.is_set()
        assert downstream_calls == 0

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


# Exception propagation.


def test_unrelated_timeout_error_propagates() -> None:
    """MED-SEC-013: Do not misclassify unrelated TimeoutError."""

    async def scenario() -> None:
        async def downstream(scope, receive, send):
            raise TimeoutError(PRIVATE_MARKER)

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages: list[Message] = []

        with pytest.raises(
            TimeoutError,
            match=PRIVATE_MARKER,
        ):
            await invoke(
                middleware,
                make_scope(),
                messages=messages,
            )

        assert messages == []

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


def test_unexpected_exception_propagates() -> None:
    """MED-SEC-013: Preserve unrelated application failures."""

    async def scenario() -> None:
        async def downstream(scope, receive, send):
            raise RuntimeError(PRIVATE_MARKER)

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages: list[Message] = []

        with pytest.raises(
            RuntimeError,
            match=PRIVATE_MARKER,
        ):
            await invoke(
                middleware,
                make_scope(),
                messages=messages,
            )

        assert messages == []

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


def test_external_cancellation_is_not_timeout() -> None:
    """MED-SEC-013: Preserve external task cancellation."""

    async def scenario() -> None:
        entered = asyncio.Event()
        blocker = asyncio.Event()
        cleaned = asyncio.Event()

        async def downstream(scope, receive, send):
            entered.set()

            try:
                await blocker.wait()

            finally:
                cleaned.set()

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=30,
        )

        messages: list[Message] = []

        task = asyncio.create_task(
            invoke(
                middleware,
                make_scope(),
                messages=messages,
            )
        )

        try:
            await entered.wait()

            task.cancel()

            with pytest.raises(asyncio.CancelledError):
                await task

            assert cleaned.is_set()
            assert messages == []

        finally:
            if not task.done():
                task.cancel()

            await asyncio.gather(
                task,
                return_exceptions=True,
            )

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


# Partially started responses.


def test_started_response_does_not_emit_second_response() -> None:
    """MED-SEC-013: Avoid duplicate response starts on timeout."""

    async def scenario() -> None:
        blocker = asyncio.Event()
        cleaned = asyncio.Event()

        async def downstream(scope, receive, send):
            try:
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
                        "body": b"partial",
                        "more_body": True,
                    }
                )

                await blocker.wait()

            finally:
                cleaned.set()

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages: list[Message] = []

        with pytest.raises(TimeoutError):
            await invoke(
                middleware,
                make_scope(),
                messages=messages,
            )

        starts = [
            message for message in messages if message["type"] == "http.response.start"
        ]

        assert len(starts) == 1
        assert starts[0]["status"] == 200
        assert len(messages) == 2
        assert messages[-1]["body"] == b"partial"
        assert cleaned.is_set()

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


# Recovery after timeout.


def test_subsequent_request_recovers_after_timeout() -> None:
    """MED-SEC-013: Keep subsequent requests operational."""

    async def scenario() -> None:
        blocker = asyncio.Event()

        async def downstream(scope, receive, send):
            if scope["path"] == "/slow":
                await blocker.wait()

            await send_success(send)

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        timed_out = await invoke(
            middleware,
            make_scope("/slow"),
        )

        verify_timeout_response(timed_out)

        recovered = await invoke(
            middleware,
            make_scope("/fast"),
        )

        assert response_status(recovered) == 200
        assert recovered[-1]["body"] == b"OK"

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )


# Non-HTTP lifecycle compatibility.


def test_non_http_scope_preserves_lifecycle() -> None:
    """MED-SEC-013: Do not apply HTTP deadlines to lifespan."""

    async def scenario() -> None:
        async def downstream(scope, receive, send):
            assert scope["type"] == "lifespan"

            await asyncio.sleep(TEST_TIMEOUT * 2)

            await send(
                {
                    "type": "lifespan.startup.complete",
                }
            )

        middleware = RequestTimeoutMiddleware(
            downstream,
            timeout_seconds=TEST_TIMEOUT,
        )

        messages = await invoke(
            middleware,
            {"type": "lifespan"},
        )

        assert messages == [
            {"type": "lifespan.startup.complete"},
        ]

    asyncio.run(
        asyncio.wait_for(
            scenario(),
            timeout=WATCHDOG_TIMEOUT,
        )
    )
