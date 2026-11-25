from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import viewer_session
from app.models import ToolCall
from app.schemas import LogOut, LogPage

router = APIRouter(prefix="/v1/logs", tags=["logs"])


@router.get("", response_model=LogPage)
async def list_logs(
    team_id: str = Query(...),
    agent_id: str | None = Query(default=None),
    tool: str | None = Query(default=None),
    status: str | None = Query(default=None),
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(viewer_session),
) -> LogPage:
    filters = [ToolCall.team_id == team_id]
    if agent_id:
        filters.append(ToolCall.agent_id == agent_id)
    if tool:
        filters.append(ToolCall.tool_name == tool)
    if status:
        filters.append(ToolCall.status == status)
    if from_dt:
        filters.append(ToolCall.created_at >= from_dt)
    if to_dt:
        filters.append(ToolCall.created_at < to_dt)

    total = int(await session.scalar(select(func.count(ToolCall.id)).where(*filters)) or 0)
    rows = list(
        (
            await session.scalars(
                select(ToolCall)
                .where(*filters)
                .order_by(ToolCall.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
    )
    return LogPage(
        total=total,
        limit=limit,
        offset=offset,
        items=[LogOut.model_validate(row) for row in rows],
    )
