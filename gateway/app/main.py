from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import authenticate_agent
from app.config import Settings, get_settings
from app.db import get_session, init_db
from app.http import get_http_client
from app.limits import RateLimiter, get_limiter
from app.models import Agent
from app.proxy import handle_mcp, rpc_error
from app.routes import agents, billing, logs, servers, usage
from app.schemas import HealthOut

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await init_db()
    yield


app = FastAPI(title="MCP Control Plane", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router)
app.include_router(servers.router)
app.include_router(logs.router)
app.include_router(usage.router)
app.include_router(billing.router)


@app.get("/healthz", response_model=HealthOut)
async def healthz() -> HealthOut:
    return HealthOut(status="ok")


@app.get("/readyz", response_model=HealthOut)
async def readyz(session: AsyncSession = Depends(get_session)) -> HealthOut:
    await session.execute(text("SELECT 1"))
    return HealthOut(status="ready")


@app.api_route(
    "/mcp/{team}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def mcp_gateway(
    team: str,
    request: Request,
    agent: Agent = Depends(authenticate_agent),
    session: AsyncSession = Depends(get_session),
    limiter: RateLimiter = Depends(get_limiter),
    http_client: httpx.AsyncClient = Depends(get_http_client),
    app_settings: Settings = Depends(get_settings),
) -> Response:
    if request.method == "OPTIONS":
        return Response(
            status_code=204,
            headers={
                "Allow": "POST, OPTIONS",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
            },
        )
    if request.method != "POST":
        return rpc_error(None, -32000, "Only POST is supported for MCP messages", 405)
    return await handle_mcp(
        request=request,
        team_slug=team,
        agent=agent,
        session=session,
        limiter=limiter,
        client=http_client,
        settings=app_settings,
    )


@app.get("/.well-known/oauth-protected-resource/{team}")
async def protected_resource_metadata(team: str) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": "oauth_not_configured", "resource": f"{settings.public_base_url}/mcp/{team}"},
    )
