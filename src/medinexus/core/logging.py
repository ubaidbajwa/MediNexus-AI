"""Privacy-conscious structured application logging."""

import json
import logging
import re
import sys
from datetime import UTC, datetime

from medinexus.core.config import Settings, get_settings

ALLOWED_EVENTS = frozenset(
    {
        "system_event",
        "logging_initialized",
        "application_started",
        "application_stopped",
        "request_completed",
        "request_failed",
        "security_violation",
    }
)

REQUEST_ID_PATTERN = re.compile(r"[0-9a-f]{32}")


class JsonFormatter(logging.Formatter):
    """Serialize only approved operational logging fields."""

    def format(self, record: logging.LogRecord) -> str:
        """Build a privacy-conscious JSON log record."""

        event = getattr(record, "event", "system_event")

        if not isinstance(event, str) or event not in ALLOWED_EVENTS:
            event = "system_event"

        payload: dict[str, str | int | float] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "event": event,
        }

        request_id = getattr(record, "request_id", None)

        if isinstance(request_id, str) and REQUEST_ID_PATTERN.fullmatch(request_id):
            payload["request_id"] = request_id

        status_code = getattr(record, "status_code", None)

        if type(status_code) is int and 100 <= status_code <= 599:
            payload["status_code"] = status_code

        duration_ms = getattr(record, "duration_ms", None)

        if (
            isinstance(duration_ms, (int, float))
            and type(duration_ms) in (int, float)
            and 0 <= duration_ms <= 86_400_000
        ):
            payload["duration_ms"] = round(duration_ms, 3)

        return json.dumps(payload, ensure_ascii=True)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure centralized structured logging."""

    settings = settings if settings is not None else get_settings()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(settings.log_level)


def get_logger(name: str) -> logging.Logger:
    """Return a named application logger."""

    return logging.getLogger(name)
