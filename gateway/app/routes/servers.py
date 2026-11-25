from __future__ import annotations

import json
from urllib.parse import urlparse

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import admin_session, viewer_session
from app.config import Settings, get_settings
from app.models import MCPServer, Team
from app.schemas import ServerCreate, ServerOut

router = APIRouter(prefix="/v1/servers", tags=["management"])


def _validate_url(url: str, settings: Settings) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=422, detail="url must be a valid http or https URL")
    if parsed.scheme == "http" and not settings.allow_insecure_upstreams:
        if parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise HTTPException(status_code=422, detail="https is required for upstream servers")
    return url.rstrip("/")


@router.post("", response_model=ServerOut, status_code=status.HTTP_201_CREATED)
async def create_server(
    team_id: str = Query(...),
    payload: ServerCreate = Body(...),
    session: AsyncSession = Depends(admin_session),
    settings: Settings = Depends(get_settings),
) -> MCPServer:
    team = await session.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    if settings.require_secret_refs:
        for name in payload.auth_config:
            if name.lower() in {"authorization", "proxy-authorization", "x-api-key", "api-key"}:
                raise HTTPException(
                    status_code=400,
                    detail="Literal credential headers are not allowed; use env_var or secret_ref",
                )
    server = MCPServer(
        team_id=team.id,
        name=payload.name,
        url=_validate_url(payload.url, settings),
        auth_config_json=json.dumps(payload.auth_config),
        pricing_json=json.dumps(payload.pricing_config),
    )
    session.add(server)
    await session.commit()
    await session.refresh(server)
    return server


@router.get("", response_model=list[ServerOut])
async def list_servers(
    team_id: str = Query(...),
    session: AsyncSession = Depends(viewer_session),
) -> list[MCPServer]:
    return list(
        (
            await session.scalars(
                select(MCPServer).where(MCPServer.team_id == team_id).order_by(MCPServer.name)
            )
        ).all()
    )
