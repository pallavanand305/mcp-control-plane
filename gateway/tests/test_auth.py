from __future__ import annotations

import pytest
from app.auth import AuthContext, authenticate_admin
from app.main import app
from app.proxy import _resolve_auth_config
from conftest import ADMIN_HEADERS


def test_viewer_can_read_but_not_write(client, setup) -> None:
    def viewer() -> AuthContext:
        return AuthContext("viewer@example.test", ("mcp-viewer",), "oidc")

    app.dependency_overrides[authenticate_admin] = viewer
    try:
        listed = client.get("/v1/agents")
        created = client.post("/v1/teams", json={"name": "viewer-denied", "plan": "free"})
        assert listed.status_code == 200
        assert created.status_code == 403
    finally:
        app.dependency_overrides.pop(authenticate_admin, None)


def test_oidc_disables_admin_token_fallback(client, settings_override) -> None:
    settings_override(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="mcp-control-plane",
        oidc_jwks_url="https://issuer.example.test/.well-known/jwks.json",
        allow_admin_token_fallback=False,
    )
    response = client.get("/v1/agents", headers=ADMIN_HEADERS)
    assert response.status_code == 401


def test_literal_credentials_are_rejected(client, setup, settings_override) -> None:
    settings_override(require_secret_refs=True)
    literal = client.post(
        "/v1/servers",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"]},
        json={
            "name": "literal",
            "url": "https://literal.example.test/mcp",
            "auth_config": {"Authorization": "Bearer secret"},
        },
    )
    referenced = client.post(
        "/v1/servers",
        headers=ADMIN_HEADERS,
        params={"team_id": setup["team"]["id"]},
        json={
            "name": "referenced",
            "url": "https://referenced.example.test/mcp",
            "auth_config": {"env_var": "MCP_UPSTREAM_TOKEN"},
        },
    )
    assert literal.status_code == 400
    assert referenced.status_code == 201


def test_env_secret_reference_is_resolved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_UPSTREAM_TOKEN", "resolved-token")
    headers = _resolve_auth_config(
        {"env_var": "MCP_UPSTREAM_TOKEN", "header": "X-Api-Key", "scheme": ""}
    )
    assert headers == {"X-Api-Key": "resolved-token"}
