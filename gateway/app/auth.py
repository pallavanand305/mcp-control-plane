from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import AsyncIterator
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, status
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.models import Agent


@dataclass(frozen=True)
class AuthContext:
    subject: str
    roles: tuple[str, ...]
    source: str


def generate_api_key() -> str:
    return "mcp_" + secrets.token_urlsafe(32)


def hash_api_key(api_key: str, settings: Settings) -> str:
    return hashlib.sha256(f"{settings.api_key_pepper}:{api_key}".encode()).hexdigest()


async def authenticate_agent(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Agent:
    api_key: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        api_key = authorization[7:].strip()
    elif x_api_key:
        api_key = x_api_key.strip()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing agent API key",
            headers={"WWW-Authenticate": 'Bearer realm="mcp-gateway"'},
        )

    key_hash = hash_api_key(api_key, settings)
    agent = await session.scalar(select(Agent).where(Agent.api_key_hash == key_hash))
    if agent is None or not hmac.compare_digest(agent.api_key_hash, key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agent API key",
            headers={"WWW-Authenticate": 'Bearer realm="mcp-gateway", error="invalid_token"'},
        )
    if agent.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agent is disabled")
    return agent


_jwks_clients: dict[str, PyJWKClient] = {}


def _jwks_client(url: str) -> PyJWKClient:
    if url not in _jwks_clients:
        _jwks_clients[url] = PyJWKClient(url)
    return _jwks_clients[url]


def verify_oidc_token(token: str, settings: Settings) -> AuthContext:
    signing_key = _jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256", "ES256"],
        audience=settings.oidc_audience,
        issuer=settings.oidc_issuer,
    )
    raw_roles = claims.get("roles")
    if not raw_roles:
        realm = claims.get("realm_access")
        raw_roles = realm.get("roles") if isinstance(realm, dict) else None
    roles = tuple(str(role) for role in raw_roles) if isinstance(raw_roles, list) else ()
    return AuthContext(subject=str(claims.get("sub", "unknown")), roles=roles, source="oidc")


async def authenticate_admin(
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    if authorization and authorization.lower().startswith("bearer ") and settings.oidc_enabled:
        try:
            return verify_oidc_token(authorization[7:].strip(), settings)
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Invalid OIDC token") from exc
        except ValueError as exc:
            raise HTTPException(status_code=401, detail="Invalid OIDC token") from exc

    token_allowed = not settings.oidc_enabled or settings.allow_admin_token_fallback
    if x_admin_token and token_allowed and hmac.compare_digest(x_admin_token, settings.admin_token):
        return AuthContext(
            subject="admin-token",
            roles=(settings.oidc_admin_role, settings.oidc_viewer_role),
            source="token",
        )
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Admin authentication required",
        headers={"WWW-Authenticate": 'Bearer realm="mcp-control-plane"'},
    )


async def require_admin(
    context: AuthContext = Depends(authenticate_admin),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    if context.source != "token" and settings.oidc_admin_role not in context.roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return context


async def require_viewer(
    context: AuthContext = Depends(authenticate_admin),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    if context.source != "token" and not (
        settings.oidc_admin_role in context.roles or settings.oidc_viewer_role in context.roles
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewer role required")
    return context


async def admin_session(
    session: AsyncSession = Depends(get_session),
    _context: AuthContext = Depends(require_admin),
) -> AsyncIterator[AsyncSession]:
    yield session


async def viewer_session(
    session: AsyncSession = Depends(get_session),
    _context: AuthContext = Depends(require_viewer),
) -> AsyncIterator[AsyncSession]:
    yield session
