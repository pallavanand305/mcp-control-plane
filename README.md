# MCP Control Plane

A small control-plane/gateway project for proxying MCP (Model Context Protocol) JSON-RPC requests to registered upstream MCP servers, with a Next.js dashboard for admin operations.

## What it does

- **Gateway (FastAPI)**:
  - Exposes health/readiness endpoints (`/healthz`, `/readyz`)
  - Accepts MCP requests at `POST /mcp/{team}`
  - Authenticates agents, applies rate limiting, and proxies MCP calls to configured upstream servers
  - Includes admin/API routes for agents, servers, logs, usage, and billing (see `gateway/app/routes/`)
- **Dashboard (Next.js)**:
  - Admin UI that talks to the gateway (configured via `GATEWAY_URL` / admin token env vars)
- **Docker Compose** setup for Postgres, Redis, gateway, and dashboard.

## Tech stack

- Python, FastAPI, SQLAlchemy (async), PostgreSQL, Redis
- Next.js (React, TypeScript) dashboard
- Docker / Docker Compose

## Project layout

- `gateway/` – FastAPI gateway service (`app/main.py`, routes, auth, proxy, models)
- `dashboard/` – Next.js admin dashboard
- `infra/` – infrastructure assets
- `docs/` – documentation
- `docker-compose.yml` – local stack

## Setup

### Prerequisites

- Docker and Docker Compose (recommended)
- Or Python + Node.js if running services separately

### Configure

Copy the example env file and adjust values:

```bash
copy .env.example .env
```

`docker-compose.yml` reads values such as `ADMIN_TOKEN`, `ADMIN_BEARER_TOKEN`, and `AUTO_CREATE_SCHEMA`.

## Run

### With Docker Compose

```bash
docker compose up --build
```

Services (from compose defaults):
- Gateway: `http://localhost:8000`
- Dashboard: `http://localhost:3000`

## Usage example

Check gateway health:

```bash
curl http://localhost:8000/healthz
```

MCP endpoint (requires configured team/agent auth; exact request depends on your setup):

```bash
curl -X POST http://localhost:8000/mcp/<team> ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer <agent-token>" ^
  -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\",\"params\":{}}"
```

## Development notes

- Gateway entry point: `gateway/app/main.py`
- Dashboard scripts: `npm run dev`, `npm run build`, `npm run start` (in `dashboard/`)
