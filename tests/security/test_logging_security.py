"""Privacy-safe logging security regression tests.

Security control:
    MED-SEC-005: Restricted structured JSON logging.
"""

import json
import logging
import sys
from datetime import datetime, timedelta

import pytest

from medinexus.core.logging import (
    JsonFormatter,
    configure_logging,
    get_logger,
)

PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"
REQUEST_ID = "a" * 32


def make_record(**extra: object) -> logging.LogRecord:
    """Construct a synthetic log record containing private input."""

    record = logging.LogRecord(
        name="medinexus.synthetic",
        level=logging.INFO,
        pathname="synthetic.py",
        lineno=1,
        msg=PRIVATE_MARKER,
        args=(),
        exc_info=None,
    )

    record.__dict__.update(extra)

    return record


def format_record(**extra: object) -> dict:
    """Format a synthetic record using the restricted JSON formatter."""

    formatter = JsonFormatter()

    return json.loads(formatter.format(make_record(**extra)))


def test_default_log_fields_are_allowlisted() -> None:
    """MED-SEC-005: Only approved default fields are emitted."""

    payload = format_record()

    assert set(payload) == {
        "timestamp",
        "level",
        "event",
    }

    assert payload["level"] == "INFO"
    assert payload["event"] == "system_event"


def test_log_timestamp_is_timezone_aware_utc() -> None:
    """MED-SEC-005: Operational timestamps must use UTC."""

    payload = format_record()

    timestamp = datetime.fromisoformat(payload["timestamp"])

    assert timestamp.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "event",
    [
        "system_event",
        "logging_initialized",
        "application_started",
        "application_stopped",
        "request_completed",
        "request_failed",
        "security_violation",
    ],
)
def test_approved_events_preserved(event: str) -> None:
    """MED-SEC-005: Preserve approved operational event identifiers."""

    payload = format_record(event=event)

    assert payload["event"] == event


@pytest.mark.parametrize(
    "event",
    [
        PRIVATE_MARKER,
        "",
        None,
        123,
        [],
    ],
    ids=[
        "private-event",
        "empty-event",
        "null-event",
        "numeric-event",
        "list-event",
    ],
)
def test_unapproved_events_replaced(event: object) -> None:
    """MED-SEC-005: Prevent arbitrary event content from leaking."""

    payload = format_record(event=event)

    assert payload["event"] == "system_event"
    assert PRIVATE_MARKER not in json.dumps(payload)


def test_valid_operational_metadata_preserved() -> None:
    """MED-SEC-005: Preserve validated request metadata."""

    payload = format_record(
        event="request_completed",
        request_id=REQUEST_ID,
        status_code=200,
        duration_ms=1.234567,
    )

    assert payload["request_id"] == REQUEST_ID
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 1.235

    assert set(payload) == {
        "timestamp",
        "level",
        "event",
        "request_id",
        "status_code",
        "duration_ms",
    }


@pytest.mark.parametrize(
    "request_id",
    [
        PRIVATE_MARKER,
        "a" * 31,
        "a" * 33,
        "A" * 32,
        "g" * 32,
        None,
        123,
    ],
)
def test_invalid_request_identifiers_excluded(
    request_id: object,
) -> None:
    """MED-SEC-005: Reject untrusted request identifiers."""

    payload = format_record(request_id=request_id)

    assert "request_id" not in payload


@pytest.mark.parametrize(
    "status_code",
    [
        99,
        600,
        -1,
        "200",
        200.0,
        True,
        None,
    ],
)
def test_invalid_http_status_excluded(
    status_code: object,
) -> None:
    """MED-SEC-005: Reject invalid HTTP status metadata."""

    payload = format_record(status_code=status_code)

    assert "status_code" not in payload


@pytest.mark.parametrize("status_code", [100, 599])
def test_http_status_boundaries_accepted(
    status_code: int,
) -> None:
    """MED-SEC-005: Preserve valid HTTP status boundaries."""

    payload = format_record(status_code=status_code)

    assert payload["status_code"] == status_code


@pytest.mark.parametrize(
    "duration",
    [
        -1,
        86400001,
        float("inf"),
        float("-inf"),
        float("nan"),
        "123",
        True,
        None,
    ],
)
def test_invalid_durations_excluded(duration: object) -> None:
    """MED-SEC-005: Reject invalid request duration metadata."""

    payload = format_record(duration_ms=duration)

    assert "duration_ms" not in payload


@pytest.mark.parametrize("duration", [0, 86400000])
def test_duration_boundaries_accepted(
    duration: int,
) -> None:
    """MED-SEC-005: Preserve valid duration boundaries."""

    payload = format_record(duration_ms=duration)

    assert payload["duration_ms"] == duration


def test_private_messages_and_extra_fields_excluded() -> None:
    """MED-SEC-005: Do not serialize arbitrary private fields."""

    record = make_record(
        patient_name=PRIVATE_MARKER,
        document_content=PRIVATE_MARKER,
        request_body=PRIVATE_MARKER,
        authorization=PRIVATE_MARKER,
        api_key=PRIVATE_MARKER,
        password=PRIVATE_MARKER,
        query_string=PRIVATE_MARKER,
    )

    output = JsonFormatter().format(record)

    assert PRIVATE_MARKER not in output

    payload = json.loads(output)

    assert set(payload) == {
        "timestamp",
        "level",
        "event",
    }


def test_exception_information_excluded() -> None:
    """MED-SEC-005: Prevent raw exception traceback leakage."""

    try:
        raise RuntimeError(PRIVATE_MARKER)
    except RuntimeError:
        record = make_record(
            event="request_failed",
            exc_info=sys.exc_info(),
            exc_text=PRIVATE_MARKER,
            stack_info=PRIVATE_MARKER,
        )

        output = JsonFormatter().format(record)

    assert PRIVATE_MARKER not in output
    assert "Traceback" not in output

    assert json.loads(output)["event"] == "request_failed"


def test_configure_logging_installs_json_handler(
    monkeypatch,
    test_settings,
) -> None:
    """MED-SEC-005: Install structured logging without duplicate handlers."""

    root = logging.getLogger()

    original_handlers = root.handlers[:]
    original_level = root.level

    monkeypatch.setattr(
        "medinexus.core.logging.get_settings",
        lambda: test_settings,
    )

    try:
        configure_logging()
        configure_logging()

        assert len(root.handlers) == 1

        handler = root.handlers[0]

        assert isinstance(handler, logging.StreamHandler)
        assert isinstance(handler.formatter, JsonFormatter)
        assert root.level == logging.INFO

    finally:
        for handler in root.handlers[:]:
            root.removeHandler(handler)

            if handler not in original_handlers:
                handler.close()

        for handler in original_handlers:
            root.addHandler(handler)

        root.setLevel(original_level)


def test_named_logger_retrieval() -> None:
    """MED-SEC-005: Retrieve the requested application logger."""

    logger = get_logger("medinexus.security.synthetic")

    assert isinstance(logger, logging.Logger)
    assert logger.name == "medinexus.security.synthetic"
