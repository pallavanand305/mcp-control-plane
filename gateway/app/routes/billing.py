from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.config import Settings, get_settings
from app.db import get_session
from app.http import get_http_client
from app.models import Team
from app.schemas import CheckoutOut, CheckoutRequest

router = APIRouter(prefix="/v1/billing", tags=["billing"])

_PLANS = {"free", "pro", "team"}


def _verify_stripe(payload: bytes, signature: str, secret: str) -> bool:
    parts = dict(item.split("=", 1) for item in signature.split(",") if "=" in item)
    timestamp = parts.get("t", "")
    expected = parts.get("v1", "")
    if not timestamp or not expected or not secret:
        return False
    signed = f"{timestamp}.".encode() + payload
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, expected)


def _verify_razorpay(payload: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def _event_metadata(event: dict[str, Any]) -> dict[str, Any]:
    obj = event.get("data", {}).get("object", {}) if isinstance(event.get("data"), dict) else {}
    metadata = obj.get("metadata", {}) if isinstance(obj, dict) else {}
    if not isinstance(metadata, dict):
        metadata = {}
    metadata.update(event.get("metadata", {}) if isinstance(event.get("metadata"), dict) else {})
    return metadata


async def _apply_plan(session: AsyncSession, metadata: dict[str, Any]) -> None:
    team_id = metadata.get("team_id")
    plan = metadata.get("plan")
    if not team_id or plan not in _PLANS:
        return
    team = await session.get(Team, str(team_id))
    if team is not None:
        team.plan = str(plan)
        await session.commit()


@router.post("/checkout", response_model=CheckoutOut)
async def create_checkout(
    payload: CheckoutRequest,
    client: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
    _admin: None = Depends(require_admin),
) -> CheckoutOut:
    if not settings.stripe_secret_key:
        raise HTTPException(status_code=503, detail="Billing is not configured")
    price_id = settings.stripe_price_pro if payload.plan == "pro" else settings.stripe_price_team
    if not price_id:
        raise HTTPException(status_code=503, detail="Price is not configured")
    response = await client.post(
        "https://api.stripe.com/v1/checkout/sessions",
        headers={"Authorization": f"Bearer {settings.stripe_secret_key}"},
        data={
            "mode": "subscription",
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "success_url": payload.success_url,
            "cancel_url": payload.cancel_url,
            "client_reference_id": payload.team_id,
            "metadata[team_id]": payload.team_id,
            "metadata[plan]": payload.plan,
        },
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Billing provider rejected the request")
    body = response.json()
    url = body.get("url")
    if not isinstance(url, str):
        raise HTTPException(status_code=502, detail="Billing provider did not return a checkout URL")
    return CheckoutOut(url=url)


@router.post("/stripe/webhook")
async def stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")
    if not _verify_stripe(payload, signature, settings.stripe_webhook_secret):
        raise HTTPException(status_code=400, detail="Invalid Stripe signature")
    try:
        event = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid event")
    await _apply_plan(session, _event_metadata(event))
    return {"received": "ok"}


@router.post("/razorpay/webhook")
async def razorpay_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    payload = await request.body()
    signature = request.headers.get("x-razorpay-signature", "")
    if not _verify_razorpay(payload, signature, settings.razorpay_webhook_secret):
        raise HTTPException(status_code=400, detail="Invalid Razorpay signature")
    try:
        event = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid event")
    await _apply_plan(session, _event_metadata(event))
    return {"received": "ok"}
