from __future__ import annotations

import hashlib
import hmac
import json
import time

import httpx
from conftest import ADMIN_HEADERS


def test_stripe_webhook_updates_team_plan(client, setup, settings_override) -> None:
    secret = "whsec_test"
    settings_override(stripe_webhook_secret=secret)
    payload = json.dumps(
        {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "metadata": {"team_id": setup["team"]["id"], "plan": "pro"}
                }
            },
        }
    ).encode("utf-8")
    timestamp = str(int(time.time()))
    digest = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()

    response = client.post(
        "/v1/billing/stripe/webhook",
        headers={"stripe-signature": f"t={timestamp},v1={digest}"},
        content=payload,
    )
    assert response.status_code == 200

    teams = client.get("/v1/teams", headers=ADMIN_HEADERS).json()
    updated = next(team for team in teams if team["id"] == setup["team"]["id"])
    assert updated["plan"] == "pro"


def test_webhook_rejects_bad_signature(client, setup, settings_override) -> None:
    settings_override(stripe_webhook_secret="whsec_test")
    response = client.post(
        "/v1/billing/stripe/webhook",
        headers={"stripe-signature": "t=1,v1=deadbeef"},
        content=b"{}",
    )
    assert response.status_code == 400


def test_checkout_returns_provider_url(client, setup, mock_upstream, settings_override) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer sk_test"
        return httpx.Response(200, json={"url": "https://checkout.stripe.com/c/pay/test"})

    mock_upstream(handler)
    settings_override(stripe_secret_key="sk_test", stripe_price_pro="price_pro")

    response = client.post(
        "/v1/billing/checkout",
        headers=ADMIN_HEADERS,
        json={
            "team_id": setup["team"]["id"],
            "plan": "pro",
            "success_url": "https://app.example/billing/success",
            "cancel_url": "https://app.example/billing/cancel",
        },
    )
    assert response.status_code == 200
    assert response.json()["url"] == "https://checkout.stripe.com/c/pay/test"
