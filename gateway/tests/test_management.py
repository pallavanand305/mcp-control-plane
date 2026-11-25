from __future__ import annotations

from conftest import ADMIN_HEADERS, default_handler, mcp_post


def test_health_and_admin_auth(client) -> None:
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["status"] == "ready"
    assert client.get("/v1/agents", headers={"X-Admin-Token": "wrong"}).status_code == 401


def test_create_agent_and_kill_switch(client, setup, mock_upstream) -> None:
    mock_upstream(default_handler)
    agent = setup["agent"]
    team_name = setup["team"]["name"]
    assert agent["api_key"].startswith("mcp_")

    first = mcp_post(client, agent["api_key"], "initialize", team=team_name)
    assert first.status_code == 200, first.text

    disabled = client.patch(
        f"/v1/agents/{agent['id']}",
        headers=ADMIN_HEADERS,
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    blocked = mcp_post(client, agent["api_key"], "initialize", team=team_name)
    assert blocked.status_code == 403

    enabled = client.patch(
        f"/v1/agents/{agent['id']}",
        headers=ADMIN_HEADERS,
        json={"status": "active"},
    )
    assert enabled.json()["status"] == "active"


def test_permissions_are_team_scoped(client, setup) -> None:
    from conftest import create_server, create_team, put_permissions

    other_team = create_team(client)
    other_server = create_server(client, other_team["id"], name="other")
    agent_id = setup["agent"]["id"]
    own_server_id = setup["server"]["id"]

    put_permissions(client, agent_id, own_server_id, ["read_file"])

    foreign = client.put(
        f"/v1/agents/{agent_id}/permissions",
        headers=ADMIN_HEADERS,
        json={"items": [{"server_id": other_server["id"], "tool_name": "read_file"}]},
    )
    assert foreign.status_code == 422

    listed = client.get(f"/v1/agents/{agent_id}/permissions", headers=ADMIN_HEADERS).json()
    assert listed == [{"server_id": own_server_id, "tool_name": "read_file", "allowed": True}]
