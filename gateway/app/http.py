from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
from fastapi import Depends

from app.config import Settings, get_settings


async def get_http_client(settings: Settings = Depends(get_settings)) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.upstream_timeout_seconds),
        follow_redirects=False,
    ) as client:
        yield client
