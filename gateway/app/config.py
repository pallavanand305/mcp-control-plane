from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


def _str(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, str(default)))


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, str(default)))


def _bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: _str(
            "DATABASE_URL", "postgresql+asyncpg://mcp:mcp@localhost:5432/mcp"
        )
    )
    redis_url: str = field(default_factory=lambda: _str("REDIS_URL", "redis://localhost:6379/0"))
    admin_token: str = field(default_factory=lambda: _str("ADMIN_TOKEN", "dev-admin-token"))
    api_key_pepper: str = field(default_factory=lambda: _str("API_KEY_PEPPER", "dev-pepper"))
    oidc_issuer: str = field(default_factory=lambda: _str("OIDC_ISSUER", ""))
    oidc_audience: str = field(default_factory=lambda: _str("OIDC_AUDIENCE", ""))
    oidc_jwks_url: str = field(default_factory=lambda: _str("OIDC_JWKS_URL", ""))
    oidc_admin_role: str = field(default_factory=lambda: _str("OIDC_ADMIN_ROLE", "mcp-admin"))
    oidc_viewer_role: str = field(default_factory=lambda: _str("OIDC_VIEWER_ROLE", "mcp-viewer"))
    allow_admin_token_fallback: bool = field(
        default_factory=lambda: _bool("ALLOW_ADMIN_TOKEN_FALLBACK", True)
    )
    auto_create_schema: bool = field(default_factory=lambda: _bool("AUTO_CREATE_SCHEMA", True))
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            item.strip()
            for item in _str("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if item.strip()
        )
    )
    public_base_url: str = field(default_factory=lambda: _str("PUBLIC_BASE_URL", "http://localhost:8000"))
    allow_insecure_upstreams: bool = field(default_factory=lambda: _bool("ALLOW_INSECURE_UPSTREAMS", False))
    require_secret_refs: bool = field(default_factory=lambda: _bool("REQUIRE_SECRET_REFS", False))
    default_rate_limit: int = field(default_factory=lambda: _int("DEFAULT_RATE_LIMIT", 60))
    default_monthly_budget: float = field(default_factory=lambda: _float("DEFAULT_MONTHLY_BUDGET", 50.0))
    token_price_per_million: float = field(default_factory=lambda: _float("TOKEN_PRICE_PER_MILLION", 0.0))
    token_price_input_per_million: float = field(
        default_factory=lambda: _float("TOKEN_PRICE_INPUT_PER_MILLION", 0.0)
    )
    token_price_output_per_million: float = field(
        default_factory=lambda: _float("TOKEN_PRICE_OUTPUT_PER_MILLION", 0.0)
    )
    budget_alert_thresholds: tuple[float, ...] = field(
        default_factory=lambda: tuple(
            float(item)
            for item in _str("BUDGET_ALERT_THRESHOLDS", "0.8,1.0").split(",")
            if item.strip()
        )
    )
    alert_webhook_url: str = field(default_factory=lambda: _str("ALERT_WEBHOOK_URL", ""))
    upstream_timeout_seconds: float = field(default_factory=lambda: _float("UPSTREAM_TIMEOUT_SECONDS", 30.0))
    max_request_bytes: int = field(default_factory=lambda: _int("MAX_REQUEST_BYTES", 1048576))
    max_response_bytes: int = field(default_factory=lambda: _int("MAX_RESPONSE_BYTES", 5242880))
    stripe_secret_key: str = field(default_factory=lambda: _str("STRIPE_SECRET_KEY", ""))
    stripe_webhook_secret: str = field(default_factory=lambda: _str("STRIPE_WEBHOOK_SECRET", ""))
    stripe_price_pro: str = field(default_factory=lambda: _str("STRIPE_PRICE_PRO", ""))
    stripe_price_team: str = field(default_factory=lambda: _str("STRIPE_PRICE_TEAM", ""))
    razorpay_webhook_secret: str = field(default_factory=lambda: _str("RAZORPAY_WEBHOOK_SECRET", ""))

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def oidc_enabled(self) -> bool:
        return bool(self.oidc_issuer and self.oidc_audience and self.oidc_jwks_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
