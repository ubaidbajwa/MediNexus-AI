"""Request body limit security regression tests.

Security control:
    MED-SEC-011: Bounded HTTP request body protection.

Risk alignment:
    OWASP API4 - Unrestricted Resource Consumption.
"""

import asyncio
import json
from collections import deque
from dataclasses import dataclass, field

import pytest
from starlette.types import Message, Scope

from medinexus.api.middleware.body_limit import (
    RequestBodyLimitMiddleware,
)

BODY_LIMIT = 1024
REQUEST_ID = "a" * 32
PRIVATE_MARKER = b"SYNTHETIC_PRIVATE_INFORMATION"


@dataclass
class ASGIExecutionResult:
    """Capture synthetic ASGI execution results."""

    messages: list[Message] = field(default_factory=list)
    downstream_calls: int = 0
    received_body: bytes = b""
    receive_calls: int = 0


def make_scope(
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Scope:
    """Construct a synthetic HTTP request scope."""

    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/synthetic-upload",
        "raw_path": b"/synthetic-upload",
        "query_string": b"",
        "headers": headers or [],
        "client": ("192.0.2.10", 12345),
        "server": ("localhost", 8000),
        "state": {"request_id": REQUEST_ID},
    }


def body_message(
    body: bytes,
    more_body: bool = False,
) -> Message:
    """Construct a synthetic ASGI body message."""

    return {
        "type": "http.request",
        "body": body,
        "more_body": more_body,
    }


def execute(
    incoming_messages: list[Message],
    headers: list[tuple[bytes, bytes]] | None = None,
) -> ASGIExecutionResult:
    """Execute middleware with deterministic synthetic body messages."""

    result = ASGIExecutionResult()
    incoming = deque(incoming_messages)

    async def receive():
        result.receive_calls += 1

        if incoming:
            return incoming.popleft()

        return {"type": "http.disconnect"}

    async def send(message):
        result.messages.append(message)

    async def downstream(scope, receive, send):
        result.downstream_calls += 1

        chunks = []

        while True:
            message = await receive()

            assert message["type"] == "http.request"

            chunks.append(message.get("body", b""))

            if not message.get("more_body", False):
                break

        result.received_body = b"".join(chunks)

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

    middleware = RequestBodyLimitMiddleware(
        downstream,
        max_body_bytes=BODY_LIMIT,
    )

    asyncio.run(
        middleware(
            make_scope(headers),
            receive,
            send,
        )
    )

    return result


def response_status(result: ASGIExecutionResult) -> int:
    """Extract the recorded response status."""

    return next(
        message["status"]
        for message in result.messages
        if message["type"] == "http.response.start"
    )


def verify_rejection(
    result: ASGIExecutionResult,
    expected_status: int,
    expected_code: str,
) -> None:
    """Verify the secure rejection contract."""

    assert response_status(result) == expected_status
    assert result.downstream_calls == 0
    assert result.received_body == b""

    starts = [
        message
        for message in result.messages
        if message["type"] == "http.response.start"
    ]

    assert len(starts) == 1

    headers = dict(starts[0]["headers"])

    assert headers[b"cache-control"] == b"no-store"

    body = b"".join(
        message.get("body", b"")
        for message in result.messages
        if message["type"] == "http.response.body"
    )

    payload = json.loads(body)

    assert payload["error"]["code"] == expected_code
    assert payload["error"]["request_id"] == REQUEST_ID
    assert PRIVATE_MARKER not in body


# Valid request body boundaries.


@pytest.mark.parametrize(
    "size",
    [0, 1, BODY_LIMIT - 1, BODY_LIMIT],
    ids=[
        "empty-body",
        "single-byte",
        "below-boundary",
        "exact-boundary",
    ],
)
def test_valid_body_sizes_accepted(size: int) -> None:
    """MED-SEC-011: Accept bodies within the configured limit."""

    body = b"a" * size

    result = execute(
        [body_message(body)],
        headers=[
            (b"content-length", str(size).encode()),
        ],
    )

    assert response_status(result) == 200
    assert result.downstream_calls == 1
    assert result.received_body == body


@pytest.mark.parametrize(
    "body",
    [b"", b"synthetic", b"a" * BODY_LIMIT],
    ids=[
        "empty-without-length",
        "small-without-length",
        "boundary-without-length",
    ],
)
def test_missing_content_length_supported(body: bytes) -> None:
    """MED-SEC-011: Count actual bytes without Content-Length."""

    result = execute([body_message(body)])

    assert response_status(result) == 200
    assert result.downstream_calls == 1
    assert result.received_body == body


# Oversized payload protection.


def test_oversized_declared_length_rejected_early() -> None:
    """Reject oversized declarations before reading the body."""

    result = execute(
        [body_message(PRIVATE_MARKER)],
        headers=[
            (b"content-length", b"1025"),
        ],
    )

    verify_rejection(
        result,
        413,
        "PAYLOAD_TOO_LARGE",
    )

    assert result.receive_calls == 0


def test_oversized_body_without_length_rejected() -> None:
    """Reject oversized bodies without Content-Length."""

    body = PRIVATE_MARKER.ljust(
        BODY_LIMIT + 1,
        b"a",
    )

    result = execute([body_message(body)])

    verify_rejection(
        result,
        413,
        "PAYLOAD_TOO_LARGE",
    )


def test_underreported_length_cannot_bypass_limit() -> None:
    """Do not trust a smaller declared length over actual bytes."""

    result = execute(
        [
            body_message(b"a" * (BODY_LIMIT + 1)),
        ],
        headers=[
            (b"content-length", b"10"),
        ],
    )

    verify_rejection(
        result,
        413,
        "PAYLOAD_TOO_LARGE",
    )


# Malformed Content-Length protection.


@pytest.mark.parametrize(
    "invalid_length",
    [
        b"",
        b"-1",
        b"+10",
        b"1.5",
        b"abc",
        b"10, 10",
        b" 10",
        b"10 ",
        b"1" * 21,
    ],
    ids=[
        "empty-length",
        "negative-length",
        "signed-length",
        "decimal-length",
        "non-numeric-length",
        "combined-lengths",
        "leading-whitespace",
        "trailing-whitespace",
        "excessive-digit-count",
    ],
)
def test_malformed_content_length_rejected(
    invalid_length: bytes,
) -> None:
    """Reject malformed length declarations before body reception."""

    result = execute(
        [body_message(PRIVATE_MARKER)],
        headers=[
            (b"content-length", invalid_length),
        ],
    )

    verify_rejection(
        result,
        400,
        "BAD_REQUEST",
    )

    assert result.receive_calls == 0


@pytest.mark.parametrize(
    "headers",
    [
        [
            (b"content-length", b"10"),
            (b"content-length", b"10"),
        ],
        [
            (b"content-length", b"10"),
            (b"Content-Length", b"20"),
        ],
    ],
    ids=[
        "duplicate-identical-length",
        "duplicate-conflicting-length",
    ],
)
def test_duplicate_content_length_rejected(headers) -> None:
    """Reject ambiguous duplicate body length declarations."""

    result = execute(
        [body_message(b"a" * 10)],
        headers=headers,
    )

    verify_rejection(
        result,
        400,
        "BAD_REQUEST",
    )

    assert result.receive_calls == 0


@pytest.mark.parametrize(
    ("declared_length", "actual_length"),
    [(10, 5), (5, 10)],
    ids=[
        "declared-length-too-large",
        "declared-length-too-small",
    ],
)
def test_content_length_mismatch_rejected(
    declared_length: int,
    actual_length: int,
) -> None:
    """Reject mismatched declared and actual body lengths."""

    result = execute(
        [
            body_message(b"a" * actual_length),
        ],
        headers=[
            (
                b"content-length",
                str(declared_length).encode(),
            ),
        ],
    )

    verify_rejection(
        result,
        400,
        "BAD_REQUEST",
    )


# Multi-message body handling.


def test_chunked_body_reassembled_correctly() -> None:
    """Preserve body content across multiple ASGI messages."""

    result = execute(
        [
            body_message(b"first-", more_body=True),
            body_message(b"second-", more_body=True),
            body_message(b"third"),
        ]
    )

    assert response_status(result) == 200
    assert result.received_body == b"first-second-third"
    assert result.downstream_calls == 1


def test_chunked_body_exact_boundary_accepted() -> None:
    """Accept a multi-message body at the exact configured limit."""

    result = execute(
        [
            body_message(b"a" * 512, more_body=True),
            body_message(b"b" * 512),
        ]
    )

    assert response_status(result) == 200
    assert len(result.received_body) == BODY_LIMIT
    assert result.received_body == (b"a" * 512 + b"b" * 512)


def test_chunked_body_exceeding_limit_rejected() -> None:
    """Reject cumulative body sizes that exceed the limit."""

    result = execute(
        [
            body_message(b"a" * 512, more_body=True),
            body_message(b"b" * 513),
        ]
    )

    verify_rejection(
        result,
        413,
        "PAYLOAD_TOO_LARGE",
    )


def test_body_reception_stops_after_limit_exceeded() -> None:
    """Do not consume additional messages after oversized input."""

    result = execute(
        [
            body_message(
                b"a" * (BODY_LIMIT + 1),
                more_body=True,
            ),
            body_message(b"unnecessary-input"),
        ]
    )

    verify_rejection(
        result,
        413,
        "PAYLOAD_TOO_LARGE",
    )

    assert result.receive_calls == 1


def test_empty_intermediate_chunks_supported() -> None:
    """Handle empty intermediate ASGI request messages safely."""

    result = execute(
        [
            body_message(b"first", more_body=True),
            body_message(b"", more_body=True),
            body_message(b"second"),
        ]
    )

    assert response_status(result) == 200
    assert result.received_body == b"firstsecond"


# Disconnect and invalid ASGI message handling.


def test_premature_disconnect_stops_processing() -> None:
    """Do not execute business logic for an incomplete request."""

    result = execute(
        [
            body_message(b"partial", more_body=True),
            {"type": "http.disconnect"},
        ]
    )

    assert result.downstream_calls == 0
    assert result.messages == []
    assert result.received_body == b""


def test_invalid_asgi_message_rejected() -> None:
    """Reject unexpected message types during body reception."""

    result = execute(
        [
            {"type": "synthetic.invalid"},
        ]
    )

    verify_rejection(
        result,
        400,
        "BAD_REQUEST",
    )


# Middleware configuration and lifecycle.


@pytest.mark.parametrize("invalid_limit", [0, -1])
def test_invalid_body_limit_rejected(invalid_limit: int) -> None:
    """Reject invalid middleware resource configuration."""

    async def downstream(scope, receive, send):
        return None

    with pytest.raises(ValueError):
        RequestBodyLimitMiddleware(
            downstream,
            max_body_bytes=invalid_limit,
        )


def test_non_http_lifecycle_scope_preserved() -> None:
    """Preserve application lifecycle communication."""

    messages = []

    async def downstream(scope, receive, send):
        assert scope["type"] == "lifespan"

        await send(
            {
                "type": "lifespan.startup.complete",
            }
        )

    async def receive():
        return {"type": "lifespan.startup"}

    async def send(message):
        messages.append(message)

    middleware = RequestBodyLimitMiddleware(
        downstream,
        max_body_bytes=BODY_LIMIT,
    )

    asyncio.run(
        middleware(
            {"type": "lifespan"},
            receive,
            send,
        )
    )

    assert messages == [
        {"type": "lifespan.startup.complete"},
    ]


# Post-buffer receive forwarding regression tests.


def test_replay_receive_forwards_disconnect() -> None:
    """MED-SEC-011: Preserve disconnect after buffered body replay."""

    async def scenario() -> None:
        incoming = deque(
            [
                body_message(b"synthetic-payload"),
                {"type": "http.disconnect"},
            ]
        )

        received = []
        responses = []
        receive_calls = 0

        async def receive():
            nonlocal receive_calls

            receive_calls += 1

            return incoming.popleft()

        async def send(message):
            responses.append(message)

        async def downstream(scope, receive, send):
            received.append(await receive())
            received.append(await receive())

        middleware = RequestBodyLimitMiddleware(
            downstream,
            max_body_bytes=BODY_LIMIT,
        )

        await middleware(
            make_scope(),
            receive,
            send,
        )

        assert received == [
            {
                "type": "http.request",
                "body": b"synthetic-payload",
                "more_body": False,
            },
            {"type": "http.disconnect"},
        ]

        assert receive_calls == 2
        assert not incoming
        assert responses == []

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_replay_receive_preserves_subsequent_calls() -> None:
    """MED-SEC-011: Forward subsequent receive calls unchanged."""

    async def scenario() -> None:
        receive_calls = 0
        received = []

        async def receive():
            nonlocal receive_calls

            receive_calls += 1

            if receive_calls == 1:
                return body_message(b"synthetic")

            return {"type": "http.disconnect"}

        async def send(message):
            return None

        async def downstream(scope, receive, send):
            for _ in range(3):
                received.append(await receive())

        middleware = RequestBodyLimitMiddleware(
            downstream,
            max_body_bytes=BODY_LIMIT,
        )

        await middleware(
            make_scope(),
            receive,
            send,
        )

        assert received == [
            {
                "type": "http.request",
                "body": b"synthetic",
                "more_body": False,
            },
            {"type": "http.disconnect"},
            {"type": "http.disconnect"},
        ]

        assert receive_calls == 3

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_replay_receive_propagates_receive_exception() -> None:
    """MED-SEC-011: Preserve transport failures after body replay."""

    async def scenario() -> None:
        receive_calls = 0
        responses = []

        async def receive():
            nonlocal receive_calls

            receive_calls += 1

            if receive_calls == 1:
                return body_message(b"synthetic")

            raise ConnectionError("Synthetic transport failure")

        async def send(message):
            responses.append(message)

        async def downstream(scope, receive, send):
            message = await receive()

            assert message["body"] == b"synthetic"

            await receive()

        middleware = RequestBodyLimitMiddleware(
            downstream,
            max_body_bytes=BODY_LIMIT,
        )

        with pytest.raises(
            ConnectionError,
            match="Synthetic transport failure",
        ):
            await middleware(
                make_scope(),
                receive,
                send,
            )

        assert receive_calls == 2
        assert responses == []

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))
