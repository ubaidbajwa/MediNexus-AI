"""Verify the opted-in local admin session flow with synthetic accounts."""

import asyncio
import re
import socket
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

import pytest
import uvicorn
from fastapi.testclient import TestClient
from httpx import AsyncClient
from starlette.types import Receive, Scope, Send

from medinexus import visitor_demo
from medinexus.admin_sessions import AdminSessions
from medinexus.visitor_onboarding import HospitalIndex

_ORIGIN = "https://localhost:8773"
_COOKIE = "__Host-medinexus-admin"
_NOTICE = b"Help desk location: The help desk is by the blue gate."
_TEST_PASSWORDS = {"cedar": "your_password_here", "maple": "example_password"}


class _TestClientResponse(Protocol):
    """Response fields shared by Starlette's supported test transports."""

    @property
    def status_code(self) -> int: ...

    @property
    def headers(self) -> Mapping[str, str]: ...

    def json(self) -> dict[str, object]: ...


@pytest.fixture
def admin_client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[TestClient, list[float]]:
    clock = [0.0]
    config = visitor_demo._CONFIG.model_dump()
    config.update(
        admin_session_origin=_ORIGIN,
        tenant_admins={"cedar-admin": "cedar", "maple-admin": "maple"},
    )
    monkeypatch.setattr(
        visitor_demo, "_CONFIG", visitor_demo._DemoConfig.model_validate(config)
    )
    monkeypatch.setattr(
        visitor_demo, "_ADMIN_SESSIONS", AdminSessions(clock=lambda: clock[0])
    )
    monkeypatch.setattr(
        visitor_demo, "_INDEX", HospitalIndex(tmp_path / "synthetic.db")
    )
    for tenant, password in _TEST_PASSWORDS.items():
        monkeypatch.setenv(
            f"MEDINEXUS_DEMO_TENANT_PASSWORD_{tenant.upper()}_ADMIN",
            password,
        )
    return TestClient(visitor_demo.app, base_url=_ORIGIN, follow_redirects=False), clock


def _login(client: TestClient, tenant: str = "cedar") -> _TestClientResponse:
    return client.post(
        "/admin/login",
        data={
            "username": f"{tenant}-admin",
            "password": _TEST_PASSWORDS[tenant],
        },
        headers={"Origin": _ORIGIN},
    )


def _csrf(client: TestClient) -> str:
    page = client.get("/admin")
    assert page.status_code == 200
    match = re.search(r'data-csrf-token="([A-Za-z0-9_-]+)"', page.text)
    assert match is not None
    return match[1]


def _stage(
    client: TestClient, tenant: str, origin: str, token: str
) -> _TestClientResponse:
    return client.post(
        f"/onboarding/{tenant}",
        params={
            "hospital_name": tenant,
            "document_title": "Synthetic Notice",
            "origin": "http://127.0.0.1:8765",
        },
        headers={"Origin": origin, "X-CSRF-Token": token, "Content-Type": "text/plain"},
        content=_NOTICE,
    )


def test_admin_routes_require_the_bound_admin_port(
    admin_client: tuple[TestClient, list[float]],
) -> None:
    client, _ = admin_client

    async def widget_listener(scope: Scope, receive: Receive, send: Send) -> None:
        await visitor_demo.app({**scope, "server": ("127.0.0.1", 8765)}, receive, send)

    with TestClient(widget_listener, base_url=_ORIGIN) as widget_client:
        assert widget_client.get("/admin/login").status_code == 404
        assert widget_client.get("/onboarding").status_code == 404
    assert client.get("/admin/login").status_code == 200


@pytest.mark.usefixtures("admin_client")
def test_direct_http_listener_ignores_forwarded_https(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def check_listener(listener: socket.socket, port: int) -> None:
        server = uvicorn.Server(
            uvicorn.Config(
                visitor_demo.app,
                proxy_headers=False,
                access_log=False,
                log_config=None,
            )
        )
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if serving.done():
                        await serving
                        pytest.fail("Local HTTP listener stopped during startup.")
                    await asyncio.sleep(0.01)

            async with AsyncClient(
                base_url=f"http://127.0.0.1:{port}", trust_env=False
            ) as client:
                assert (await client.get("/widget")).status_code == 200
                response = await client.get(
                    "/admin/login",
                    headers={"Host": f"localhost:{port}", "X-Forwarded-Proto": "https"},
                )
                assert response.status_code == 404
        finally:
            server.should_exit = True
            await asyncio.wait_for(serving, timeout=10)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        config = visitor_demo._CONFIG.model_copy(
            update={"admin_session_origin": f"https://localhost:{port}"}
        )
        monkeypatch.setattr(visitor_demo, "_CONFIG", config)
        asyncio.run(check_listener(listener, port))


def test_cookie_scope_and_immediate_logout(
    admin_client: tuple[TestClient, list[float]],
) -> None:
    client, _ = admin_client
    assert client.get("/admin").headers["location"] == "/admin/login"
    assert client.get("/admin/login").status_code == 200
    assert (
        client.get(
            "/onboarding", auth=("cedar-admin", _TEST_PASSWORDS["cedar"])
        ).status_code
        == 401
    )
    assert client.get("http://localhost:8773/admin/login").status_code == 404
    assert client.get("https://127.0.0.1:8773/admin/login").status_code == 404
    login = _login(client)
    assert login.status_code == 303
    cookie = login.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert "path=/" in cookie and "domain=" not in cookie
    assert login.headers["cache-control"] == "no-store"
    key = client.cookies[_COOKIE]
    assert (
        client.build_request("GET", "https://127.0.0.1:8773/widget").headers.get(
            "cookie"
        )
        is None
    )
    assert client.post("/admin/logout", headers={"Origin": _ORIGIN}).status_code == 403
    token = _csrf(client)
    assert (
        client.post(
            "/admin/logout", headers={"Origin": _ORIGIN, "X-CSRF-Token": token}
        ).status_code
        == 204
    )
    assert client.cookies.get(_COOKIE) is None
    assert (
        client.get("/onboarding", headers={"Cookie": f"{_COOKIE}={key}"}).status_code
        == 401
    )


def test_expiry_and_login_rotation(
    admin_client: tuple[TestClient, list[float]],
) -> None:
    client, clock = admin_client
    assert _login(client).status_code == 303
    first = client.cookies[_COOKIE]
    assert _login(client).status_code == 303
    second = client.cookies[_COOKIE]
    assert second != first
    assert (
        client.get("/onboarding", headers={"Cookie": f"{_COOKIE}={first}"}).status_code
        == 401
    )
    clock[0] = 899
    assert client.get("/onboarding").status_code == 200
    clock[0] = 900
    assert client.get("/onboarding").status_code == 401


def test_csrf_and_hospital_scope(admin_client: tuple[TestClient, list[float]]) -> None:
    client, _ = admin_client
    cross_site_login = client.post(
        "/admin/login",
        data={"username": "cedar-admin", "password": _TEST_PASSWORDS["cedar"]},
        headers={"Origin": "https://unapproved.example"},
    )
    assert (
        cross_site_login.status_code == 403
        and "set-cookie" not in cross_site_login.headers
    )
    assert _login(client, "maple").status_code == 303
    maple = _stage(client, "maple", _ORIGIN, _csrf(client))
    assert maple.status_code == 201
    assert _login(client).status_code == 303
    token = _csrf(client)
    assert (
        _stage(client, "cedar", "https://unapproved.example", token).status_code == 403
    )
    assert _stage(client, "cedar", _ORIGIN, "invalid").status_code == 403
    assert client.get("/onboarding").json() == {"hospitals": []}
    assert _stage(client, "maple", _ORIGIN, token).status_code == 403
    staged = _stage(client, "cedar", _ORIGIN, token)
    assert staged.status_code == 201
    assert [item["slug"] for item in client.get("/onboarding").json()["hospitals"]] == [
        "cedar"
    ]
    headers = {"Origin": _ORIGIN, "X-CSRF-Token": token}
    assert (
        client.put(
            "/onboarding/maple",
            params={"document_title": "Synthetic Replacement"},
            content=_NOTICE,
            headers={**headers, "Content-Type": "text/plain"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/onboarding/maple/publish",
            json=maple.json()["publication"],
            headers=headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/onboarding/cedar/publish",
            json=staged.json()["publication"],
            headers={"X-CSRF-Token": token},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/onboarding/cedar/publish",
            json=staged.json()["publication"],
            headers=headers,
        ).status_code
        == 204
    )
    assert client.post("/upload", content=_NOTICE, headers=headers).status_code == 404
