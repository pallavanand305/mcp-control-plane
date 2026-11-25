from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import viewer_session
from app.db import utcnow
from app.models import Agent, ToolCall
from app.schemas import UsageResponse, UsageRow

router = APIRouter(prefix="/v1/usage", tags=["usage"])


@router.get("", response_model=UsageResponse)
async def get_usage(
    team_id: str = Query(...),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    session: AsyncSession = Depends(viewer_session),
) -> UsageResponse:
    now = utcnow()
    start_date = from_date or now.replace(day=1).date()
    end_date = to_date or (now.date() + timedelta(days=1))
    start = datetime.combine(start_date, time.min, tzinfo=UTC)
    end = datetime.combine(end_date, time.min, tzinfo=UTC)

    statement = (
        select(
            Agent.id,
            Agent.name,
            func.date(ToolCall.created_at).label("day"),
            func.count(ToolCall.id).label("calls"),
            func.coalesce(func.sum(ToolCall.tokens_in), 0).label("tokens_in"),
            func.coalesce(func.sum(ToolCall.tokens_out), 0).label("tokens_out"),
            func.coalesce(func.sum(ToolCall.cost), 0).label("cost"),
        )
        .join(Agent, Agent.id == ToolCall.agent_id)
        .where(
            ToolCall.team_id == team_id,
            ToolCall.created_at >= start,
            ToolCall.created_at < end,
        )
        .group_by(Agent.id, Agent.name, func.date(ToolCall.created_at))
        .order_by(func.date(ToolCall.created_at), Agent.name)
    )
    result = await session.execute(statement)
    rows = [
        UsageRow(
            agent_id=row[0],
            agent_name=row[1],
            day=str(row[2])[:10],
            calls=int(row[3]),
            tokens_in=int(row[4]),
            tokens_out=int(row[5]),
            cost=float(row[6]),
        )
        for row in result.all()
    ]
    return UsageResponse(
        from_date=start_date.isoformat(),
        to_date=end_date.isoformat(),
        rows=rows,
    )
