from __future__ import annotations

import json
import os
import sys
import uuid
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("ADMIN_TOKEN", "dev-admin-token")
os.environ.setdefault("API_KEY_PEPPER", "test-pepper")
os.environ.setdefault("ALLOW_INSECURE_UPSTREAMS", "true")

from app.config import Settings, get_settings  # noqa: E402
from app.http import get_http_client  # noqa: E402
from app.main import app  # noqa: E402

ADMIN_HEADERS = {"X-Admin-Token": "dev-admin-token"}
UPSTREAM_URL = "https://mcp.example.test/mcp"


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def mock_upstream():
    def install(handler: Callable[[httpx.Request], httpx.Response]) -> None:
        async def override():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
                yield transport_client

        app.dependency_overrides[get_http_client] = override

    yield install
    app.dependency_overrides.pop(get_http_client, None)


@pytest.fixture
def settings_override():
    def install(**changes: Any) -> Settings:
        updated = replace(get_settings(), **changes)
        app.dependency_overrides[get_settings] = lambda: updated
        return updated

    yield install
    app.dependency_overrides.pop(get_settings, None)


def default_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/hooks/budget"):
        return httpx.Response(200, json={"ok": True})
    body = json.loads(request.content)
    method = body.get("method")
    request_id = body.get("id")
    if method == "tools/list":
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "tools": [
                        {"name": "read_file", "description": "Read a file"},
                        {"name": "delete_file", "description": "Delete a file"},
                    ]
                },
            },
        )
    return httpx.Response(
        200,
        json={
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 10, "output_tokens": 20},
            },
        },
    )


def create_team(client: TestClient, name: str | None = None) -> dict[str, Any]:
    response = client.post(
        "/v1/teams",
        headers=ADMIN_HEADERS,
        json={"name": name or f"team-{uuid.uuid4().hex[:8]}", "plan": "free"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_agent(
    client: TestClient,
    team_id: str,
    name: str | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": name or f"agent-{uuid.uuid4().hex[:8]}",
        "monthly_budget": 1000.0,
        "rate_limit_per_min": 100,
    }
    payload.update(overrides)
    response = client.post(
        "/v1/agents",
        headers=ADMIN_HEADERS,
        params={"team_id": team_id},
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_server(
    client: TestClient,
    team_id: str,
    name: str = "files",
    url: str = UPSTREAM_URL,
) -> dict[str, Any]:
    response = client.post(
        "/v1/servers",
        headers=ADMIN_HEADERS,
        params={"team_id": team_id},
        json={"name": name, "url": url, "auth_config": {"Authorization": "Bearer upstream-secret"}},
    )
    assert response.status_code == 201, response.text
    return response.json()


def put_permissions(client: TestClient, agent_id: str, server_id: str, tools: list[str]) -> None:
    response = client.put(
        f"/v1/agents/{agent_id}/permissions",
        headers=ADMIN_HEADERS,
        json={
            "items": [
                {"server_id": server_id, "tool_name": tool, "allowed": True}
                for tool in tools
            ]
        },
    )
    assert response.status_code == 200, response.text


def mcp_post(
    client: TestClient,
    api_key: str,
    method: str,
    params: dict[str, Any] | None = None,
    team: str = "acme",
    server: str = "files",
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    request_headers = {
        "Authorization": f"Bearer {api_key}",
        "X-MCP-Server": server,
        "Accept": "application/json, text/event-stream",
    }
    if headers:
        request_headers.update(headers)
    return client.post(
        f"/mcp/{team}",
        headers=request_headers,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )


@pytest.fixture
def setup(client: TestClient) -> dict[str, Any]:
    team = create_team(client)
    agent = create_agent(client, team["id"], "support-agent")
    server = create_server(client, team["id"])
    return {"team": team, "agent": agent, "server": server}
