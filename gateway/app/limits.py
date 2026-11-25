from __future__ import annotations

import asyncio
import time
import uuid
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models import Agent, BudgetAlert, ToolCall

_SLIDING_WINDOW_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
  return {0, count}
end
redis.call('ZADD', key, now, ARGV[4])
redis.call('PEXPIRE', key, window)
return {1, count + 1}
"""


class RateLimiter:
    async def allow(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        raise NotImplementedError


class MemoryRateLimiter(RateLimiter):
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def allow(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        async with self._lock:
            now = time.monotonic()
            hits = self._hits[key]
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False, len(hits)
            hits.append(now)
            return True, len(hits)


class RedisRateLimiter(RateLimiter):
    def __init__(self, url: str) -> None:
        self._redis = aioredis.from_url(url, decode_responses=True)

    async def allow(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now_ms = int(time.time() * 1000)
        result = await self._redis.eval(
            _SLIDING_WINDOW_SCRIPT,
            1,
            key,
            now_ms,
            window_seconds * 1000,
            limit,
            f"{now_ms}-{uuid.uuid4().hex}",
        )
        allowed, count = result
        return bool(allowed), int(count)

    async def close(self) -> None:
        await self._redis.aclose()


_limiter: RateLimiter | None = None
_limiter_url: str | None = None


async def get_limiter(settings: Settings = Depends(get_settings)) -> AsyncIterator[RateLimiter]:
    global _limiter, _limiter_url
    if _limiter is None or _limiter_url != settings.redis_url:
        if settings.redis_url:
            _limiter = RedisRateLimiter(settings.redis_url)
        else:
            _limiter = MemoryRateLimiter()
        _limiter_url = settings.redis_url
    yield _limiter


@dataclass(frozen=True)
class BudgetSnapshot:
    spend: float
    budget: float
    blocked: bool
    crossed_thresholds: tuple[float, ...]


def month_bounds(now: datetime | None = None) -> tuple[datetime, datetime]:
    current = now or datetime.now(UTC)
    start = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


async def monthly_spend(session: AsyncSession, agent_id: str, now: datetime | None = None) -> float:
    start, end = month_bounds(now)
    value = await session.scalar(
        select(func.coalesce(func.sum(ToolCall.cost), 0.0)).where(
            ToolCall.agent_id == agent_id,
            ToolCall.created_at >= start,
            ToolCall.created_at < end,
        )
    )
    return float(value or 0.0)


async def budget_snapshot(
    session: AsyncSession, agent: Agent, settings: Settings, now: datetime | None = None
) -> BudgetSnapshot:
    spend = await monthly_spend(session, agent.id, now)
    budget = float(agent.monthly_budget)
    crossed: list[float] = []
    if budget > 0:
        for threshold in settings.budget_alert_thresholds:
            if spend >= budget * threshold:
                crossed.append(threshold)
    return BudgetSnapshot(
        spend=spend,
        budget=budget,
        blocked=budget > 0 and spend >= budget,
        crossed_thresholds=tuple(crossed),
    )


async def register_alerts(
    session: AsyncSession,
    agent: Agent,
    snapshot: BudgetSnapshot,
    now: datetime | None = None,
) -> tuple[float, ...]:
    current = now or datetime.now(UTC)
    period = current.strftime("%Y-%m")
    created: list[float] = []
    for threshold in snapshot.crossed_thresholds:
        existing = await session.scalar(
            select(BudgetAlert).where(
                BudgetAlert.agent_id == agent.id,
                BudgetAlert.period == period,
                BudgetAlert.threshold == threshold,
            )
        )
        if existing is None:
            session.add(
                BudgetAlert(agent_id=agent.id, period=period, threshold=threshold)
            )
            created.append(threshold)
    return tuple(created)


async def send_budget_alert(
    client: httpx.AsyncClient,
    payload: dict[str, object],
    settings: Settings,
) -> None:
    if not settings.alert_webhook_url:
        return
    try:
        await client.post(settings.alert_webhook_url, json=payload)
    except httpx.HTTPError:
        return


def rate_limit_exceeded(limit: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Rate limit exceeded: {limit} requests per minute",
        headers={"Retry-After": "60"},
    )
