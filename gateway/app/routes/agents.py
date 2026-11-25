from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import admin_session, generate_api_key, hash_api_key, viewer_session
from app.config import Settings, get_settings
from app.models import Agent, MCPServer, Permission, Team
from app.schemas import (
    AgentCreate,
    AgentCreated,
    AgentOut,
    AgentUpdate,
    PermissionOut,
    PermissionsPut,
    TeamCreate,
    TeamOut,
)

router = APIRouter(prefix="/v1", tags=["management"])


@router.post("/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
async def create_team(payload: TeamCreate, session: AsyncSession = Depends(admin_session)) -> Team:
    team = Team(name=payload.name, plan=payload.plan)
    session.add(team)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Team name already exists") from exc
    await session.refresh(team)
    return team


@router.get("/teams", response_model=list[TeamOut])
async def list_teams(session: AsyncSession = Depends(viewer_session)) -> list[Team]:
    return list((await session.scalars(select(Team).order_by(Team.name))).all())


@router.post("/agents", response_model=AgentCreated, status_code=status.HTTP_201_CREATED)
async def create_agent(
    team_id: str = Query(...),
    payload: AgentCreate = Body(...),
    session: AsyncSession = Depends(admin_session),
    settings: Settings = Depends(get_settings),
) -> AgentCreated:
    team = await session.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    api_key = generate_api_key()
    agent = Agent(
        team_id=team.id,
        name=payload.name,
        api_key_hash=hash_api_key(api_key, settings),
        monthly_budget=payload.monthly_budget,
        rate_limit_per_min=payload.rate_limit_per_min,
        status="active",
    )
    session.add(agent)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Agent name already exists") from exc
    await session.refresh(agent)
    data = AgentOut.model_validate(agent).model_dump()
    return AgentCreated(**data, api_key=api_key)


@router.get("/agents", response_model=list[AgentOut])
async def list_agents(
    team_id: str | None = Query(default=None),
    session: AsyncSession = Depends(viewer_session),
) -> list[Agent]:
    statement = select(Agent)
    if team_id:
        statement = statement.where(Agent.team_id == team_id)
    return list((await session.scalars(statement.order_by(Agent.created_at.desc()))).all())


@router.patch("/agents/{agent_id}", response_model=AgentOut)
async def update_agent(
    agent_id: str,
    payload: AgentUpdate,
    session: AsyncSession = Depends(admin_session),
) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    if payload.status is not None:
        agent.status = payload.status
    if payload.monthly_budget is not None:
        agent.monthly_budget = payload.monthly_budget
    if payload.rate_limit_per_min is not None:
        agent.rate_limit_per_min = payload.rate_limit_per_min
    await session.commit()
    await session.refresh(agent)
    return agent


@router.put("/agents/{agent_id}/permissions", response_model=list[PermissionOut])
async def put_permissions(
    agent_id: str,
    payload: PermissionsPut,
    session: AsyncSession = Depends(admin_session),
) -> list[Permission]:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    desired: dict[tuple[str, str], bool] = {}
    for item in payload.items:
        server = await session.get(MCPServer, item.server_id)
        if server is None or server.team_id != agent.team_id:
            raise HTTPException(status_code=422, detail=f"Unknown server {item.server_id}")
        desired[(item.server_id, item.tool_name)] = item.allowed

    existing_rows = list(
        (await session.scalars(select(Permission).where(Permission.agent_id == agent.id))).all()
    )
    for row in existing_rows:
        key = (row.server_id, row.tool_name)
        if key in desired:
            row.allowed = desired[key]
        else:
            await session.delete(row)

    for (server_id, tool_name), allowed in desired.items():
        existing_row: Permission | None = next(
            (
                item
                for item in existing_rows
                if item.server_id == server_id and item.tool_name == tool_name
            ),
            None,
        )
        if existing_row is None:
            session.add(
                Permission(agent_id=agent.id, server_id=server_id, tool_name=tool_name, allowed=allowed)
            )

    await session.commit()
    rows = list(
        (await session.scalars(select(Permission).where(Permission.agent_id == agent.id))).all()
    )
    return rows


@router.get("/agents/{agent_id}/permissions", response_model=list[PermissionOut])
async def get_permissions(
    agent_id: str,
    session: AsyncSession = Depends(viewer_session),
) -> list[Permission]:
    return list((await session.scalars(select(Permission).where(Permission.agent_id == agent_id))).all())
