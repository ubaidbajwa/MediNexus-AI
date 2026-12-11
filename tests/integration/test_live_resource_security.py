"""Live network resource protection and shutdown regression tests.

Security controls:
    MED-SEC-005: Restricted structured logging.
    MED-SEC-012: Concurrency protection.
    MED-SEC-013: Request deadline enforcement.
    MED-SEC-018: Disabled HTTP access logging.
    MED-SEC-019: Localhost binding.
    MED-SEC-020: Application lifecycle.

All HTTP traffic remains on the loopback interface.
"""

import asyncio
import json
import logging
import re
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field

import httpx
import uvicorn

from medinexus.api.main import create_app, wrap_application
from medinexus.core.config import Settings

PRIVATE_MARKER = "SYNTHETIC_PRIVATE_INFORMATION"

STARTUP_TIMEOUT = 10
SHUTDOWN_TIMEOUT = 10
CLIENT_TIMEOUT = 15


@dataclass
class LiveControls:
    """Coordinate synthetic requests across server and test threads."""

    entered: threading.Semaphore = field(default_factory=lambda: threading.Semaphore(0))
    release: threading.Event = field(default_factory=threading.Event)
    timeout_cleaned: threading.Event = field(default_factory=threading.Event)
    shutdown_entered: threading.Event = field(default_factory=threading.Event)


class ObservedServer(uvicorn.Server):
    """Expose a synchronization event for graceful shutdown tests."""

    def __init__(self, config, controls):
        super().__init__(config)
        self.controls = controls

    async def shutdown(self, sockets=None):
        self.controls.shutdown_entered.set()

        await super().shutdown(sockets=sockets)


@dataclass
class LiveRuntime:
    """Store the isolated network test server runtime."""

    base_url: str
    server: ObservedServer
    thread: threading.Thread
    controls: LiveControls


@contextmanager
def running_server(
    test_settings,
    capacity: int = 2,
    deadline: int = 10,
):
    """Run a real Uvicorn server with validated isolated settings."""

    data = test_settings.model_dump()

    data.update(
        {
            "max_concurrent_requests": capacity,
            "max_concurrent_ocr_jobs": 1,
            "max_concurrent_llm_jobs": 1,
            "request_timeout_seconds": deadline,
            "log_level": "INFO",
        }
    )

    settings = Settings.model_validate(data)

    application = create_app(settings)
    controls = LiveControls()

    @application.get("/__test__/hold")
    async def hold():
        controls.entered.release()

        while not controls.release.is_set():
            await asyncio.sleep(0.01)

        return {"status": "ok"}

    @application.get("/__test__/timeout")
    async def slow():
        blocker = asyncio.Event()

        try:
            await blocker.wait()

        finally:
            controls.timeout_cleaned.set()

        return {"status": "ok"}

    protected_app = wrap_application(application)

    root = logging.getLogger()

    original_handlers = root.handlers[:]
    original_level = root.level

    failures: list[BaseException] = []

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as listener:
        listener.bind(("127.0.0.1", 0))

        host, port = listener.getsockname()

        config = uvicorn.Config(
            app=protected_app,
            host=host,
            port=port,
            workers=1,
            proxy_headers=False,
            access_log=False,
            server_header=False,
            log_config=None,
            lifespan="on",
            timeout_keep_alive=5,
            timeout_graceful_shutdown=30,
            limit_concurrency=50,
            backlog=128,
        )

        server = ObservedServer(config, controls)

        def run() -> None:
            try:
                server.run(sockets=[listener])

            except BaseException as exc:
                failures.append(exc)

        thread = threading.Thread(
            target=run,
            name="medinexus-resource-test-server",
            daemon=True,
        )

        thread.start()

        try:
            startup_deadline = time.monotonic() + STARTUP_TIMEOUT

            while not server.started:
                assert not failures, "Server startup failed."
                assert thread.is_alive(), "Server exited early."

                assert time.monotonic() < startup_deadline, "Server startup timed out."

                time.sleep(0.01)

            yield LiveRuntime(
                base_url=f"http://{host}:{port}",
                server=server,
                thread=thread,
                controls=controls,
            )

        finally:
            controls.release.set()

            try:
                server.should_exit = True

                thread.join(timeout=SHUTDOWN_TIMEOUT)

                if thread.is_alive():
                    server.force_exit = True

                    thread.join(timeout=2)

                assert not thread.is_alive(), "Network test server did not terminate."

                assert not failures, "Unexpected network test server failure."

            finally:
                for handler in root.handlers[:]:
                    root.removeHandler(handler)

                    if handler not in original_handlers:
                        handler.close()

                for handler in original_handlers:
                    root.addHandler(handler)

                root.setLevel(original_level)


def make_client(runtime: LiveRuntime) -> httpx.Client:
    """Create a real loopback HTTP client."""

    return httpx.Client(
        base_url=runtime.base_url,
        timeout=CLIENT_TIMEOUT,
        trust_env=False,
    )


def verify_error(
    response: httpx.Response,
    status: int,
    code: str,
) -> None:
    """Verify the protected network error response contract."""

    assert response.status_code == status

    request_id = response.headers["x-request-id"]

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)

    payload = response.json()

    assert set(payload) == {"error"}

    assert set(payload["error"]) == {
        "code",
        "message",
        "request_id",
    }

    assert payload["error"]["code"] == code
    assert payload["error"]["request_id"] == request_id

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"

    assert "content-security-policy" in response.headers
    assert "server" not in response.headers

    assert PRIVATE_MARKER not in response.text
    assert "Traceback" not in response.text


def test_live_concurrency_rejection_and_recovery(
    test_settings,
) -> None:
    """MED-SEC-012: Verify real simultaneous HTTP requests."""

    with running_server(
        test_settings,
        capacity=2,
        deadline=10,
    ) as runtime:
        with (
            make_client(runtime) as client,
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            futures = [
                executor.submit(
                    client.get,
                    "/__test__/hold",
                )
                for _ in range(2)
            ]

            try:
                for _ in range(2):
                    assert runtime.controls.entered.acquire(timeout=3), (
                        "Concurrent request did not enter."
                    )

                rejected = client.get(
                    "/health/live",
                    headers={
                        "Origin": "http://localhost:3000",
                    },
                )

                verify_error(
                    rejected,
                    503,
                    "SERVICE_UNAVAILABLE",
                )

                assert rejected.headers["retry-after"] == "1"

                assert (
                    rejected.headers["access-control-allow-origin"]
                    == "http://localhost:3000"
                )

                runtime.controls.release.set()

                for future in futures:
                    response = future.result(timeout=5)

                    assert response.status_code == 200
                    assert response.json() == {"status": "ok"}

                recovered = client.get("/health/live")

                assert recovered.status_code == 200

            finally:
                runtime.controls.release.set()


def test_live_timeout_cleanup_and_slot_recovery(
    test_settings,
) -> None:
    """MED-SEC-013: Verify a real timeout and capacity recovery."""

    with running_server(
        test_settings,
        capacity=1,
        deadline=1,
    ) as runtime:
        with make_client(runtime) as client:
            response = client.get(
                "/__test__/timeout",
                params={"private": PRIVATE_MARKER},
            )

            verify_error(
                response,
                504,
                "REQUEST_TIMEOUT",
            )

            assert runtime.controls.timeout_cleaned.wait(timeout=2), (
                "Timeout cleanup was not executed."
            )

            recovered = client.get("/health/live")

            assert recovered.status_code == 200
            assert recovered.json() == {"status": "ok"}


def test_graceful_shutdown_completes_inflight_request(
    test_settings,
) -> None:
    """MED-SEC-020: Preserve an admitted request during shutdown."""

    with running_server(
        test_settings,
        capacity=1,
        deadline=10,
    ) as runtime:
        with (
            make_client(runtime) as client,
            ThreadPoolExecutor(max_workers=1) as executor,
        ):
            future = executor.submit(
                client.get,
                "/__test__/hold",
            )

            try:
                assert runtime.controls.entered.acquire(timeout=3), (
                    "In-flight request did not enter."
                )

                runtime.server.should_exit = True

                assert runtime.controls.shutdown_entered.wait(timeout=3), (
                    "Graceful shutdown did not begin."
                )

                assert runtime.thread.is_alive()

                runtime.controls.release.set()

                response = future.result(timeout=5)

                assert response.status_code == 200
                assert response.json() == {"status": "ok"}

            finally:
                runtime.controls.release.set()

        runtime.thread.join(timeout=SHUTDOWN_TIMEOUT)

        assert not runtime.thread.is_alive(), "Graceful shutdown did not complete."


def test_live_logging_privacy_and_lifecycle(
    test_settings,
    capsys,
) -> None:
    """MED-SEC-005: Verify actual structured server log output."""

    with running_server(test_settings) as runtime:
        assert runtime.server.config.access_log is False

        with make_client(runtime) as client:
            response = client.get(
                "/health/live",
                params={"private": PRIVATE_MARKER},
                headers={
                    "Authorization": f"Bearer {PRIVATE_MARKER}",
                    "X-Request-ID": "a" * 32,
                },
            )

            assert response.status_code == 200

            request_id = response.headers["x-request-id"]

    captured = capsys.readouterr()

    output = captured.out + captured.err

    assert PRIVATE_MARKER not in output
    assert "Traceback" not in output
    assert "/health/live" not in output

    records = [json.loads(line) for line in captured.out.splitlines() if line.strip()]

    events = [record["event"] for record in records]

    assert events.count("application_started") == 1
    assert events.count("application_stopped") == 1

    matching = [record for record in records if record.get("request_id") == request_id]

    assert len(matching) == 1

    record = matching[0]

    assert record["event"] == "request_completed"
    assert record["status_code"] == 200
    assert record["duration_ms"] >= 0

    assert events.index("application_started") < (events.index("request_completed"))

    assert events.index("request_completed") < (events.index("application_stopped"))

    assert set(record) == {
        "timestamp",
        "level",
        "event",
        "request_id",
        "status_code",
        "duration_ms",
    }
