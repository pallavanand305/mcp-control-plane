from __future__ import annotations

import json
import math
from typing import Any

from app.config import Settings

_SECRET_PARTS = ("token", "key", "secret", "password", "authorization", "credential")


def compact_json(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), default=str)


def estimate_tokens(value: Any) -> int:
    return max(0, math.ceil(len(compact_json(value)) / 4))


def _as_int(value: Any) -> int | None:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return None


def extract_usage(response: Any, request: Any) -> tuple[int, int]:
    if not isinstance(response, dict):
        return estimate_tokens(request), 0

    result = response.get("result")
    holders: list[Any] = [response, result if isinstance(result, dict) else None]
    if isinstance(result, dict):
        holders.append(result.get("_meta"))
        holders.append(result.get("usage"))

    tokens_in: int | None = None
    tokens_out: int | None = None
    for holder in holders:
        if not isinstance(holder, dict):
            continue
        usage: dict[str, Any] = holder
        nested = holder.get("usage")
        if isinstance(nested, dict):
            usage = nested
        for name_in in ("input_tokens", "prompt_tokens", "tokens_in"):
            if tokens_in is None and name_in in usage:
                tokens_in = _as_int(usage[name_in])
        for name_out in ("output_tokens", "completion_tokens", "tokens_out"):
            if tokens_out is None and name_out in usage:
                tokens_out = _as_int(usage[name_out])

    if tokens_in is None:
        tokens_in = estimate_tokens(request)
    if tokens_out is None:
        tokens_out = estimate_tokens(result if result is not None else response)
    return tokens_in, tokens_out


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def compute_cost(
    tokens_in: int,
    tokens_out: int,
    settings: Settings,
    pricing: dict[str, Any] | None = None,
    tool_name: str | None = None,
) -> float:
    pricing = pricing or {}
    selected: dict[str, Any] = pricing
    tools = pricing.get("tools")
    if tool_name and isinstance(tools, dict):
        candidate = tools.get(tool_name)
        if isinstance(candidate, dict):
            selected = candidate
    default_in = settings.token_price_input_per_million or settings.token_price_per_million
    default_out = settings.token_price_output_per_million or settings.token_price_per_million
    input_price = _as_float(selected.get("input_per_million", default_in), default_in)
    output_price = _as_float(selected.get("output_per_million", default_out), default_out)
    return round((tokens_in * input_price + tokens_out * output_price) / 1_000_000, 8)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if any(part in str(key).lower() for part in _SECRET_PARTS) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value
