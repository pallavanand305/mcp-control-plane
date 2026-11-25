from __future__ import annotations

import json

import httpx
from conftest import ADMIN_HEADERS, default_handler, mcp_post, put_permissions


def test_denied_tool_is_blocked_and_logged(client, setup, mock_upstream) -> None:
    mock_upstream(default_handler)
    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "tools/call",
        {"name": "delete_file", "arguments": {"path": "/etc/passwd"}},
        team=setup["team"]["name"],
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == -32003

    logs = client.get(
        "/v1/logs",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"], "status": "denied"},
    ).json()
    assert logs["total"] == 1
    assert logs["items"][0]["tool_name"] == "delete_file"
    assert logs["items"][0]["status"] == "denied"


def test_allowed_tool_logs_redacted_args_and_usage(client, setup, mock_upstream, settings_override) -> None:
    mock_upstream(default_handler)
    settings_override(token_price_per_million=1_000_000)
    put_permissions(client, setup["agent"]["id"], setup["server"]["id"], ["read_file"])

    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "tools/call",
        {
            "name": "read_file",
            "arguments": {"path": "/tmp/a.txt", "api_key": "super-secret"},
        },
        team=setup["team"]["name"],
    )
    assert response.status_code == 200
    assert response.json()["result"]["content"][0]["text"] == "ok"

    logs = client.get(
        "/v1/logs",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"], "tool": "read_file"},
    ).json()
    assert logs["total"] == 1
    row = logs["items"][0]
    assert row["status"] == "success"
    assert row["tokens_in"] == 10
    assert row["tokens_out"] == 20
    assert row["cost"] > 0
    assert "super-secret" not in row["args_json"]
    assert "***" in row["args_json"]


def test_tools_list_is_filtered_by_allowlist(client, setup, mock_upstream) -> None:
    mock_upstream(default_handler)
    put_permissions(client, setup["agent"]["id"], setup["server"]["id"], ["read_file"])

    response = mcp_post(client, setup["agent"]["api_key"], "tools/list", team=setup["team"]["name"])
    assert response.status_code == 200
    tools = response.json()["result"]["tools"]
    assert [tool["name"] for tool in tools] == ["read_file"]


def test_rate_limit_returns_429(client, setup, mock_upstream) -> None:
    mock_upstream(default_handler)
    patched = client.patch(
        f"/v1/agents/{setup['agent']['id']}",
        headers=ADMIN_HEADERS,
        json={"rate_limit_per_min": 1},
    )
    assert patched.status_code == 200

    first = mcp_post(client, setup["agent"]["api_key"], "initialize", team=setup["team"]["name"])
    second = mcp_post(client, setup["agent"]["api_key"], "initialize", team=setup["team"]["name"])
    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["error"]["code"] == -32029


def test_budget_blocks_after_spend_exceeds_budget(client, setup, mock_upstream, settings_override) -> None:
    mock_upstream(default_handler)
    settings_override(
        token_price_per_million=10_000_000,
        budget_alert_thresholds=(0.5, 1.0),
        alert_webhook_url="https://alerts.example.test/hooks/budget",
    )
    patched = client.patch(
        f"/v1/agents/{setup['agent']['id']}",
        headers=ADMIN_HEADERS,
        json={"monthly_budget": 1.0},
    )
    assert patched.status_code == 200

    first = mcp_post(client, setup["agent"]["api_key"], "initialize", team=setup["team"]["name"])
    second = mcp_post(client, setup["agent"]["api_key"], "initialize", team=setup["team"]["name"])
    assert first.status_code == 200
    assert second.status_code == 403
    assert second.json()["error"]["code"] == -32030

    logs = client.get(
        "/v1/logs",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"], "status": "budget_exceeded"},
    ).json()
    assert logs["total"] == 1


def test_origin_header_is_validated(client, setup, mock_upstream) -> None:
    mock_upstream(default_handler)
    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "initialize",
        team=setup["team"]["name"],
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == -32000


def test_sse_response_is_passed_through(client, setup, mock_upstream) -> None:
    def sse_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream", "mcp-protocol-version": "2026-07-28"},
            content=b"data: {\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{}}\n\n",
        )

    mock_upstream(sse_handler)
    put_permissions(client, setup["agent"]["id"], setup["server"]["id"], ["read_file"])
    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "tools/call",
        {"name": "read_file", "arguments": {}},
        team=setup["team"]["name"],
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream"
    assert "data:" in response.text
    assert response.headers["mcp-protocol-version"] == "2026-07-28"

    logs = client.get(
        "/v1/logs",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"], "status": "success"},
    ).json()
    assert logs["total"] == 1


def test_non_post_method_is_rejected(client, setup) -> None:
    response = client.get(
        f"/mcp/{setup['team']['name']}",
        headers={"Authorization": f"Bearer {setup['agent']['api_key']}"},
    )
    assert response.status_code == 405
    assert json.loads(response.text)["error"]["message"].startswith("Only POST")
