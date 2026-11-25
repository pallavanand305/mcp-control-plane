# Architecture

## Protocol decisions

The gateway implements the current MCP Streamable HTTP shape from revision 2026-07-28:

- One endpoint per team: `POST /mcp/{team}`.
- Each JSON-RPC message is forwarded as its own POST to the selected upstream server.
- `X-MCP-Server` (or `?server=`) selects a registered MCP server.
- `Accept`, `Content-Type`, `MCP-Protocol-Version`, `Mcp-Session-Id` and `Last-Event-ID` are forwarded for compatibility with older servers.
- JSON responses are passed through with `tools/list` filtered to the allowlist. SSE responses are streamed event by event, with the audit row written when the stream completes.
- `Origin` is checked against `ALLOWED_ORIGINS`; unknown origins get 403.
- GET, PUT, PATCH and DELETE return 405; OPTIONS returns 204.

The gateway does not implement OAuth 2.1 authorization server discovery for its own API keys. Management APIs accept OIDC bearer tokens with `mcp-admin` or `mcp-viewer` roles; local development can fall back to `X-Admin-Token`. Upstream servers that require OAuth are configured with an auth reference (`env_var` or `secret_ref`) resolved at request time. The client's agent key is never forwarded upstream.

## Request flow

1. Validate agent API key and kill switch status.
2. Validate team slug and Origin.
3. Parse one JSON-RPC 2.0 message.
4. Resolve the server from `X-MCP-Server`.
5. For `tools/call`, require an explicit allow row. Default is deny.
6. Apply the Redis sliding-window rate limit.
7. Check current-month spend against the agent budget.
8. Forward to the upstream MCP server without the agent key.
9. For `tools/list`, filter `result.tools` to the allowlist.
10. Extract token usage from upstream `usage`, `_meta.usage`, or common token fields; otherwise estimate from JSON size.
11. Write an audit row with redacted arguments, status, latency, tokens and cost.
12. Send budget webhooks once per threshold per month.

## Schema

| Table | Columns |
| --- | --- |
| `teams` | id, name, plan, created_at |
| `agents` | id, team_id, name, api_key_hash, status, monthly_budget, rate_limit_per_min, created_at |
| `mcp_servers` | id, team_id, name, url, auth_config_json, pricing_json, created_at |
| `permissions` | agent_id, server_id, tool_name, allowed |
| `tool_calls` | id, team_id, agent_id, server_id, method, tool_name, args_json, status, http_status, latency_ms, tokens_in, tokens_out, cost, error_message, created_at |
| `budget_alerts` | id, agent_id, period, threshold, created_at |

Production schema changes are managed by Alembic in `gateway/migrations`; the container entrypoint runs `alembic upgrade head` before serving. `create_all` remains available for local SQLite development via `AUTO_CREATE_SCHEMA=true`.

## Limits of v1

- Cost is an estimate unless the upstream MCP server reports token usage; set `TOKEN_PRICE_PER_MILLION` or per-server `pricing_config` to real rates.
- SSE is streamed but the audit row is written only after the stream ends; clients that disconnect early are still logged in the stream generator's cleanup path.
- RBAC covers admin and viewer roles through the configured OIDC provider; finer per-team roles, SSO provisioning and custom redaction rules are out of scope.
- The admin-token fallback exists for local development only; disable it in production.
- Tool arguments are stored for auditability. Configure retention and access controls accordingly.
