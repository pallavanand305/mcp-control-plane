# API examples

Replace `ADMIN` with your local admin token or an OIDC bearer token, and `KEY` with the agent API key returned at creation. In production, use `Authorization: Bearer <OIDC token>` instead of `X-Admin-Token`.

```bash
export ADMIN=dev-admin-token
export BASE=http://localhost:8000

curl -X POST "$BASE/v1/teams" -H "X-Admin-Token: $ADMIN" \
  -H 'Content-Type: application/json' -d '{"name":"acme","plan":"free"}'

curl -X POST "$BASE/v1/agents?team_id=TEAM_ID" -H "X-Admin-Token: $ADMIN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"support-agent","monthly_budget":50,"rate_limit_per_min":60}'

curl -X POST "$BASE/v1/servers?team_id=TEAM_ID" -H "X-Admin-Token: $ADMIN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"files","url":"https://mcp.example.com/mcp","auth_config":{"Authorization":"Bearer UPSTREAM_TOKEN"}}'

curl -X PUT "$BASE/v1/agents/AGENT_ID/permissions" -H "X-Admin-Token: $ADMIN" \
  -H 'Content-Type: application/json' \
  -d '{"items":[{"server_id":"SERVER_ID","tool_name":"read_file","allowed":true}]}'

curl -X PATCH "$BASE/v1/agents/AGENT_ID" -H "X-Admin-Token: $ADMIN" \
  -H 'Content-Type: application/json' -d '{"status":"disabled"}'

curl "$BASE/v1/logs?team_id=TEAM_ID&tool=read_file&status=success&limit=50" \
  -H "X-Admin-Token: $ADMIN"

curl "$BASE/v1/usage?team_id=TEAM_ID" -H "X-Admin-Token: $ADMIN"

curl -X POST "$BASE/mcp/acme" \
  -H "Authorization: Bearer KEY" \
  -H "X-MCP-Server: files" \
  -H 'Accept: application/json, text/event-stream' \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"/tmp/a.txt"}}}'
```

JSON-RPC error codes used by the gateway:

| Code | Meaning |
| --- | --- |
| -32000 | Origin, upstream or response size failure |
| -32001 | Unknown team |
| -32003 | Tool not allowed |
| -32029 | Rate limit exceeded |
| -32030 | Monthly budget exceeded |
| -32600, -32602, -32700 | Malformed JSON-RPC request |
