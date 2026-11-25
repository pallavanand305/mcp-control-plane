# MCP Control Plane

A lightweight governance gateway in front of a team's MCP servers: per-agent keys, tool allowlists, searchable audit logs, token and cost tracking, rate limits, and a kill switch.

Built against MCP revision 2026-07-28 (POST-only Streamable HTTP, Origin validation, JSON or SSE responses). The gateway authenticates agents with API keys; upstream OAuth 2.1 bearer tokens are configured per registered server.

## Quick start

```bash
cp .env.example .env
python -m venv .venv
. .venv/Scripts/activate
pip install -r gateway/requirements.txt
set DATABASE_URL=sqlite+aiosqlite:///./mcp.db
set REDIS_URL=
set PYTHONPATH=gateway
uvicorn app.main:app --app-dir gateway --reload
```

Open `http://localhost:8000/docs`. For the full stack:

```bash
docker compose up --build -d
```

Self-host access: dashboard at `http://localhost:3000`, gateway at `http://localhost:8000`.

## Local URLs

| URL | What it is |
| --- | --- |
| `http://localhost:8000/docs` | Gateway interactive API docs |
| `http://localhost:8000/openapi.json` | OpenAPI schema |
| `http://localhost:8000/healthz` | Liveness check |
| `http://localhost:8000/readyz` | Database readiness check |
| `http://localhost:8000/mcp/{team}` | MCP endpoint agents call |
| `http://localhost:3000/agents` | Agent and permission dashboard |
| `http://localhost:3000/logs` | Searchable audit log |
| `http://localhost:3000/usage` | Cost and token dashboard |

If port 3000 is already used by another process, run `PORT=3001 npm run start` from `dashboard/` and use `http://localhost:3001/agents` instead.

## Agent connection

```bash
curl -X POST http://localhost:8000/mcp/my-team \
  -H "Authorization: Bearer mcp_xxx" \
  -H "X-MCP-Server: files" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"/tmp/a.txt"}}}'
```

Only tools in the agent allowlist are forwarded. `tools/list` is filtered to the same allowlist for JSON and SSE responses. Every request is written to `tool_calls`; SSE responses are streamed and logged after the stream completes.

## Management API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/v1/teams` | Create a team |
| GET | `/v1/teams` | List teams |
| POST | `/v1/agents?team_id=` | Create agent; returns the API key once |
| GET | `/v1/agents?team_id=` | List agents |
| PATCH | `/v1/agents/{id}` | Kill switch, budget, rate limit |
| PUT | `/v1/agents/{id}/permissions` | Replace tool allowlist |
| GET | `/v1/agents/{id}/permissions` | Read allowlist |
| POST | `/v1/servers?team_id=` | Register an MCP server with secret-ref auth and optional pricing |
| GET | `/v1/servers?team_id=` | List servers |
| GET | `/v1/logs?team_id=&tool=&status=&from=&to=` | Search audit log |
| GET | `/v1/usage?team_id=&from_date=&to_date=` | Cost and tokens per agent per day |
| POST | `/v1/billing/checkout` | Stripe Checkout session |
| POST | `/v1/billing/stripe/webhook` | Stripe subscription updates |
| POST | `/v1/billing/razorpay/webhook` | Razorpay subscription updates |

Management endpoints accept an OIDC bearer token with `mcp-admin` or `mcp-viewer` role. Read-only endpoints accept `mcp-viewer` or `mcp-admin`. For local development they also accept `X-Admin-Token`; set `ALLOW_ADMIN_TOKEN_FALLBACK=false` in production. Agent endpoints require `Authorization: Bearer <agent key>` or `X-API-Key`.

Register upstream credentials by reference, not as literal header values:

```json
{
  "name": "files",
  "url": "https://mcp.example.test/mcp",
  "auth_config": {
    "env_var": "MCP_FILES_TOKEN",
    "header": "Authorization",
    "scheme": "Bearer"
  },
  "pricing_config": {
    "input_per_million": 1,
    "output_per_million": 2,
    "tools": { "read_file": { "input_per_million": 0.5 } }
  }
}
```

`env_var` and `secret_ref` are resolved at request time. `pricing_config` overrides `TOKEN_PRICE_*` settings for that server; `tools` entries override it further for a named tool.

## Layout

```text
gateway/app/main.py          FastAPI app and routes
gateway/app/proxy.py         MCP forwarding, allowlist, audit logging
gateway/app/auth.py          Agent key hashing and admin auth
gateway/app/limits.py        Redis rate limits, budgets, alerts
gateway/app/models.py        Postgres schema
gateway/app/routes/          Management, logs, usage, billing APIs
gateway/migrations/          Alembic migrations
gateway/entrypoint.sh        Migration-then-serve container entrypoint
dashboard/                   Next.js dashboard
infra/terraform/             AWS ECS Fargate, RDS, ElastiCache, ALB, TLS, alarms
scripts/                     Backup and restore helpers
docs/                        Validation, architecture, API, runbook, launch, restore drill, sales kit
```

## Verification

```bash
make test
make lint
make typecheck
make dashboard-typecheck
make dashboard-build
```

With a migrated database, run `cd gateway && alembic upgrade head` (or `make migrate` from the root with `DATABASE_URL` exported) and `cd gateway && alembic check`.

## Production readiness

The code now has a production-ready baseline: OIDC bearer auth and `mcp-admin`/`mcp-viewer` RBAC, Alembic migrations with a migration-then-serve entrypoint, secret-reference upstream credentials, per-server and per-tool pricing, streamed SSE with post-stream audit logging, HTTPS at the ALB, SNS/CloudWatch alarms, backup/restore scripts, `SECURITY.md` and an MIT `LICENSE`.

Before taking customer traffic, complete these operational gates in your own environment:

- Set `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`, `ALLOW_ADMIN_TOKEN_FALLBACK=false`, `AUTO_CREATE_SCHEMA=false`, `REQUIRE_SECRET_REFS=true`, and rotate all secrets.
- Supply `certificate_arn`, `alert_email`, `admin_bearer_token`, `gateway_image` and `dashboard_image` to Terraform.
- Run `terraform validate`, `terraform plan`, a real deploy, and `docker compose` smoke tests. Docker and Terraform binaries were not available in this build environment; Compose YAML and Terraform HCL were parsed but not deployed.
- Run the restore drill in `docs/restore-drill.md` and record RPO/RTO.
- Decide the support SLA and status page. The default boundary is business-hours support, not 24/7.
- Confirm pricing and audit retention in `docs/sales-kit.md` before publishing offer pages.

## Status

The implementation is ready for design partners and self-hosted evaluation. The business hypothesis is not validated: interview 15 teams and proceed only if at least 5 describe a recent painful incident and name a price above ₹1,500/month. See `docs/validation.md` and `docs/sales-kit.md`.
