from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    plan: Literal["free", "pro", "team"] = "free"


class TeamOut(ORMModel):
    id: str
    name: str
    plan: str
    created_at: datetime


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    monthly_budget: float = Field(default=50.0, ge=0)
    rate_limit_per_min: int = Field(default=60, ge=1, le=100000)


class AgentOut(ORMModel):
    id: str
    team_id: str
    name: str
    status: str
    monthly_budget: float
    rate_limit_per_min: int
    created_at: datetime


class AgentCreated(AgentOut):
    api_key: str


class AgentUpdate(BaseModel):
    status: Literal["active", "disabled"] | None = None
    monthly_budget: float | None = Field(default=None, ge=0)
    rate_limit_per_min: int | None = Field(default=None, ge=1, le=100000)


class ServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=1, max_length=2048)
    auth_config: dict[str, str] = Field(default_factory=dict)
    pricing_config: dict[str, float] = Field(default_factory=dict)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("url must use http or https")
        return value.rstrip("/")


class ServerOut(ORMModel):
    id: str
    team_id: str
    name: str
    url: str
    created_at: datetime


class PermissionItem(BaseModel):
    server_id: str
    tool_name: str = Field(min_length=1, max_length=200)
    allowed: bool = True


class PermissionOut(ORMModel):
    server_id: str
    tool_name: str
    allowed: bool


class PermissionsPut(BaseModel):
    items: list[PermissionItem]


class LogOut(ORMModel):
    id: str
    team_id: str
    agent_id: str
    server_id: str | None
    method: str
    tool_name: str | None
    args_json: str
    status: str
    http_status: int | None
    latency_ms: int
    tokens_in: int
    tokens_out: int
    cost: float
    error_message: str | None
    created_at: datetime


class LogPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[LogOut]


class UsageRow(BaseModel):
    agent_id: str
    agent_name: str
    day: str
    calls: int
    tokens_in: int
    tokens_out: int
    cost: float


class UsageResponse(BaseModel):
    from_date: str
    to_date: str
    rows: list[UsageRow]


class HealthOut(BaseModel):
    status: str
    version: str = "0.1.0"


class CheckoutRequest(BaseModel):
    team_id: str
    plan: Literal["pro", "team"]
    success_url: str
    cancel_url: str


class CheckoutOut(BaseModel):
    url: str


class AnyDict(BaseModel):
    value: dict[str, Any]
