from __future__ import annotations

from conftest import ADMIN_HEADERS, default_handler, mcp_post, put_permissions


def test_usage_reports_cost_per_agent_per_day(
    client, setup, mock_upstream, settings_override
) -> None:
    mock_upstream(default_handler)
    settings_override(token_price_per_million=1_000_000)
    put_permissions(client, setup["agent"]["id"], setup["server"]["id"], ["read_file"])

    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "tools/call",
        {"name": "read_file", "arguments": {}},
        team=setup["team"]["name"],
    )
    assert response.status_code == 200

    usage = client.get(
        "/v1/usage",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"]},
    ).json()
    assert len(usage["rows"]) == 1
    row = usage["rows"][0]
    assert row["agent_id"] == setup["agent"]["id"]
    assert row["calls"] == 1
    assert row["tokens_in"] == 10
    assert row["tokens_out"] == 20
    assert row["cost"] > 0


def test_per_server_pricing_overrides_global(client, setup, mock_upstream, settings_override) -> None:
    mock_upstream(default_handler)
    settings_override(
        token_price_per_million=0,
        token_price_input_per_million=0,
        token_price_output_per_million=0,
    )
    created = client.post(
        "/v1/servers",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"]},
        json={
            "name": "priced",
            "url": "https://priced.example.test/mcp",
            "pricing_config": {"input_per_million": 1_000_000, "output_per_million": 2_000_000},
        },
    )
    assert created.status_code == 201
    put_permissions(client, setup["agent"]["id"], created.json()["id"], ["read_file"])

    response = mcp_post(
        client,
        setup["agent"]["api_key"],
        "tools/call",
        {"name": "read_file", "arguments": {}},
        team=setup["team"]["name"],
        server="priced",
    )
    assert response.status_code == 200

    logs = client.get(
        "/v1/logs",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"], "tool": "read_file"},
    ).json()
    assert float(logs["items"][0]["cost"]) == 50.0
