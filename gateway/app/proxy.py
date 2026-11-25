from __future__ import annotations

import json
import os
import re
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.limits import RateLimiter, budget_snapshot, register_alerts, send_budget_alert
from app.models import Agent, MCPServer, Permission, Team, ToolCall
from app.usage import compact_json, compute_cost, estimate_tokens, extract_usage, redact

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def rpc_error(request_id: Any, code: int, message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message},
        },
    )


def _load_json(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


async def _record_call(
    session: AsyncSession,
    *,
    agent: Agent,
    team_id: str,
    server_id: str | None,
    method: str,
    tool_name: str | None,
    params: Any,
    status: str,
    http_status: int | None,
    latency_ms: int,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost: float = 0.0,
    error_message: str | None = None,
) -> ToolCall:
    call = ToolCall(
        team_id=team_id,
        agent_id=agent.id,
        server_id=server_id,
        method=method,
        tool_name=tool_name,
        args_json=compact_json(redact(params if params is not None else {})),
        status=status,
        http_status=http_status,
        latency_ms=latency_ms,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost=cost,
        error_message=error_message,
    )
    session.add(call)
    return call


def _resolve_value(value: Any) -> str | None:
    if isinstance(value, str):
        return _ENV_PATTERN.sub(lambda match: os.environ.get(match.group(1), ""), value)
    if isinstance(value, dict):
        for name in ("env_var", "secret_ref"):
            if name in value:
                return os.environ.get(str(value[name]), "")
        if "value" in value:
            return str(value["value"])
    return None


def _resolve_auth_config(auth_config: dict[str, Any]) -> dict[str, str]:
    if "env_var" in auth_config or "secret_ref" in auth_config or "value" in auth_config:
        secret = _resolve_value(auth_config)
        if not secret:
            return {}
        header = str(auth_config.get("header", "Authorization"))
        scheme = str(auth_config.get("scheme", "Bearer"))
        return {header: f"{scheme} {secret}".strip()}
    resolved: dict[str, str] = {}
    for name, value in auth_config.items():
        secret = _resolve_value(value)
        if secret is not None and name.lower() not in {"host", "content-length", "connection"}:
            resolved[name] = secret
    return resolved


def _upstream_headers(request: Request, auth_config: dict[str, Any]) -> dict[str, str]:
    headers = {
        "content-type": "application/json",
        "accept": request.headers.get("accept", "application/json, text/event-stream"),
    }
    for name in ("mcp-protocol-version", "mcp-session-id", "last-event-id"):
        value = request.headers.get(name)
        if value:
            headers[name] = value
    headers.update(_resolve_auth_config(auth_config))
    return headers


def _response_headers(upstream: httpx.Response, overrides: dict[str, str] | None = None) -> dict[str, str]:
    headers: dict[str, str] = {}
    for name in ("content-type", "mcp-protocol-version", "mcp-session-id", "cache-control"):
        value = upstream.headers.get(name)
        if value:
            headers[name] = value
    if overrides:
        headers.update(overrides)
    return headers


def _usage_and_error(parsed: dict[str, Any], body: Any, http_status: int) -> tuple[int, int, str, str | None]:
    tokens_in, tokens_out = extract_usage(parsed, body)
    status = "success" if http_status < 400 else "error"
    error_message: str | None = None
    error = parsed.get("error")
    result = parsed.get("result")
    if isinstance(error, dict):
        status = "error"
        error_message = str(error.get("message", "upstream error"))
    elif isinstance(result, dict) and result.get("isError"):
        status = "error"
        error_message = "Tool returned isError"
    return tokens_in, tokens_out, status, error_message


def _filter_tools(parsed: Any, allowed_names: set[str]) -> Any:
    if not isinstance(parsed, dict):
        return parsed
    result = parsed.get("result")
    if isinstance(result, dict) and isinstance(result.get("tools"), list):
        result["tools"] = [
            tool
            for tool in result["tools"]
            if isinstance(tool, dict) and tool.get("name") in allowed_names
        ]
    return parsed


def _sse_data(lines: list[str]) -> Any | None:
    for line in lines:
        if line.startswith("data:"):
            data = line[5:].lstrip()
            if data:
                try:
                    return json.loads(data)
                except json.JSONDecodeError:
                    return None
    return None


def _filtered_sse_event(
    lines: list[str], method: str, allowed_names: set[str]
) -> list[str]:
    if method != "tools/list":
        return lines
    parsed = _sse_data(lines)
    if parsed is None:
        return lines
    payload = compact_json(_filter_tools(parsed, allowed_names))
    filtered: list[str] = []
    replaced = False
    for line in lines:
        if line.startswith("data:") and not replaced:
            filtered.append(f"data: {payload}")
            replaced = True
        elif line.startswith("data:"):
            continue
        else:
            filtered.append(line)
    return filtered


async def _finalize_call(
    session: AsyncSession,
    *,
    client: httpx.AsyncClient,
    settings: Settings,
    agent: Agent,
    team: Team,
    server: MCPServer,
    method: str,
    tool_name: str | None,
    params: Any,
    status: str,
    http_status: int,
    started: float,
    tokens_in: int,
    tokens_out: int,
    error_message: str | None,
) -> None:
    pricing = _load_json(server.pricing_json)
    cost = compute_cost(tokens_in, tokens_out, settings, pricing, tool_name)
    await _record_call(
        session,
        agent=agent,
        team_id=team.id,
        server_id=server.id,
        method=method,
        tool_name=tool_name,
        params=params,
        status=status,
        http_status=http_status,
        latency_ms=int((time.perf_counter() - started) * 1000),
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost=cost,
        error_message=error_message,
    )
    final_snapshot = await budget_snapshot(session, agent, settings)
    created_alerts = await register_alerts(session, agent, final_snapshot)
    await session.commit()
    for threshold in created_alerts:
        await send_budget_alert(
            client,
            {
                "type": "budget_alert",
                "agent_id": agent.id,
                "agent_name": agent.name,
                "team_id": team.id,
                "spend": final_snapshot.spend,
                "budget": final_snapshot.budget,
                "threshold": threshold,
            },
            settings,
        )


async def _stream_sse(
    upstream: httpx.Response,
    *,
    session: AsyncSession,
    client: httpx.AsyncClient,
    settings: Settings,
    agent: Agent,
    team: Team,
    server: MCPServer,
    method: str,
    tool_name: str | None,
    params: Any,
    body: Any,
    allowed_names: set[str],
    started: float,
) -> AsyncIterator[bytes]:
    status = "success" if upstream.status_code < 400 else "error"
    error_message: str | None = None
    tokens_in = 0
    tokens_out = 0
    captured: list[str] = []
    total_bytes = 0
    try:
        lines: list[str] = []
        async for line in upstream.aiter_lines():
            if line:
                lines.append(line)
                continue
            if not lines:
                continue
            payload = "\n".join(_filtered_sse_event(lines, method, allowed_names)) + "\n\n"
            total_bytes += len(payload.encode("utf-8"))
            if total_bytes > settings.max_response_bytes:
                status = "error"
                error_message = "Upstream response too large"
                break
            captured.append(payload)
            parsed = _sse_data(lines)
            if isinstance(parsed, dict):
                incoming, outgoing, event_status, event_error = _usage_and_error(
                    parsed, body, upstream.status_code
                )
                if incoming or outgoing:
                    tokens_in, tokens_out = incoming, outgoing
                if event_status == "error" or event_error:
                    status, error_message = event_status, event_error
            yield payload.encode("utf-8")
            lines = []
        if lines and status != "error":
            payload = "\n".join(_filtered_sse_event(lines, method, allowed_names)) + "\n\n"
            captured.append(payload)
            yield payload.encode("utf-8")
    finally:
        if not tokens_in:
            tokens_in = estimate_tokens(body)
        if not tokens_out:
            tokens_out = estimate_tokens("".join(captured))
        await _finalize_call(
            session,
            client=client,
            settings=settings,
            agent=agent,
            team=team,
            server=server,
            method=method,
            tool_name=tool_name,
            params=params,
            status=status,
            http_status=upstream.status_code,
            started=started,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            error_message=error_message,
        )


async def handle_mcp(
    request: Request,
    team_slug: str,
    agent: Agent,
    session: AsyncSession,
    limiter: RateLimiter,
    client: httpx.AsyncClient,
    settings: Settings,
) -> Response:
    origin = request.headers.get("origin")
    if origin and origin not in settings.allowed_origins:
        return rpc_error(None, -32000, "Origin not allowed", 403)

    team = await session.scalar(select(Team).where(Team.name == team_slug))
    if team is None or team.id != agent.team_id:
        return rpc_error(None, -32001, "Unknown team", 404)

    payload = await request.body()
    if len(payload) > settings.max_request_bytes:
        return rpc_error(None, -32600, "Request body too large", 413)
    try:
        body = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return rpc_error(None, -32700, "Parse error", 400)

    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"), str):
        return rpc_error(body.get("id") if isinstance(body, dict) else None, -32600, "Invalid request", 400)

    request_id = body.get("id")
    method = body["method"]
    raw_params = body.get("params")
    params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}
    tool_name = params.get("name") if isinstance(params.get("name"), str) else None

    server_name = request.headers.get("x-mcp-server") or request.query_params.get("server")
    if not server_name:
        return rpc_error(request_id, -32602, "Missing X-MCP-Server header", 400)
    server = await session.scalar(
        select(MCPServer).where(MCPServer.team_id == team.id, MCPServer.name == server_name)
    )
    if server is None:
        return rpc_error(request_id, -32602, "Unknown MCP server", 404)
    if server.url.startswith("http://") and not (
        settings.allow_insecure_upstreams
        or any(host in server.url for host in ("localhost", "127.0.0.1"))
    ):
        return rpc_error(request_id, -32602, "Insecure upstream URL is not allowed", 400)

    if method == "tools/call":
        if not tool_name:
            return rpc_error(request_id, -32602, "Missing tool name", 400)
        allowed = await session.scalar(
            select(Permission).where(
                Permission.agent_id == agent.id,
                Permission.server_id == server.id,
                Permission.tool_name == tool_name,
                Permission.allowed.is_(True),
            )
        )
        if allowed is None:
            await _record_call(
                session,
                agent=agent,
                team_id=team.id,
                server_id=server.id,
                method=method,
                tool_name=tool_name,
                params=params,
                status="denied",
                http_status=403,
                latency_ms=0,
                error_message="Tool not allowed for this agent",
            )
            await session.commit()
            return rpc_error(request_id, -32003, "Tool not allowed for this agent", 403)

    allowed_request, _ = await limiter.allow(f"rl:{agent.id}", agent.rate_limit_per_min, 60)
    if not allowed_request:
        await _record_call(
            session,
            agent=agent,
            team_id=team.id,
            server_id=server.id,
            method=method,
            tool_name=tool_name,
            params=params,
            status="rate_limited",
            http_status=429,
            latency_ms=0,
            error_message="Rate limit exceeded",
        )
        await session.commit()
        return rpc_error(request_id, -32029, "Rate limit exceeded", 429)

    snapshot = await budget_snapshot(session, agent, settings)
    if snapshot.blocked:
        await _record_call(
            session,
            agent=agent,
            team_id=team.id,
            server_id=server.id,
            method=method,
            tool_name=tool_name,
            params=params,
            status="budget_exceeded",
            http_status=403,
            latency_ms=0,
            error_message="Monthly budget exceeded",
        )
        await session.commit()
        return rpc_error(request_id, -32030, "Monthly budget exceeded", 403)

    auth_config = _load_json(server.auth_config_json)
    allowed_names = set(
        (
            await session.scalars(
                select(Permission.tool_name).where(
                    Permission.agent_id == agent.id,
                    Permission.server_id == server.id,
                    Permission.allowed.is_(True),
                )
            )
        ).all()
    )
    started = time.perf_counter()
    try:
        upstream = await client.post(
            server.url,
            content=payload,
            headers=_upstream_headers(request, auth_config),
        )
    except httpx.HTTPError as exc:
        await _record_call(
            session,
            agent=agent,
            team_id=team.id,
            server_id=server.id,
            method=method,
            tool_name=tool_name,
            params=params,
            status="upstream_error",
            http_status=502,
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_message=str(exc),
        )
        await session.commit()
        return rpc_error(request_id, -32000, "Upstream MCP request failed", 502)

    content_type = upstream.headers.get("content-type", "")
    if "text/event-stream" in content_type:
        return StreamingResponse(
            _stream_sse(
                upstream,
                session=session,
                client=client,
                settings=settings,
                agent=agent,
                team=team,
                server=server,
                method=method,
                tool_name=tool_name,
                params=params,
                body=body,
                allowed_names=allowed_names,
                started=started,
            ),
            status_code=upstream.status_code,
            headers=_response_headers(upstream),
        )

    if len(upstream.content) > settings.max_response_bytes:
        await _record_call(
            session,
            agent=agent,
            team_id=team.id,
            server_id=server.id,
            method=method,
            tool_name=tool_name,
            params=params,
            status="error",
            http_status=502,
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_message="Upstream response too large",
        )
        await session.commit()
        return rpc_error(request_id, -32000, "Upstream response too large", 502)

    parsed: Any = None
    if "application/json" in content_type:
        try:
            parsed = upstream.json()
        except ValueError:
            parsed = None

    if isinstance(parsed, dict):
        tokens_in, tokens_out, status, error_message = _usage_and_error(
            parsed, body, upstream.status_code
        )
        response_body: Any = parsed
        if method == "tools/list":
            response_body = _filter_tools(parsed, allowed_names)
        response_content = compact_json(response_body).encode("utf-8")
        response_overrides = {"content-type": "application/json"}
    else:
        tokens_in = estimate_tokens(body)
        tokens_out = estimate_tokens(upstream.content.decode("utf-8", errors="replace"))
        status = "success" if upstream.status_code < 400 else "error"
        error_message = None
        response_content = upstream.content
        response_overrides = {}

    await _finalize_call(
        session,
        client=client,
        settings=settings,
        agent=agent,
        team=team,
        server=server,
        method=method,
        tool_name=tool_name,
        params=params,
        status=status,
        http_status=upstream.status_code,
        started=started,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        error_message=error_message,
    )
    return Response(
        content=response_content,
        status_code=upstream.status_code,
        headers=_response_headers(upstream, response_overrides),
    )
