"""JSON-schema-aligned Pydantic models for simulated MCP tools."""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class ErrorType(str, Enum):
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    VALIDATION_ERROR = "validation_error"
    PERMISSION_ERROR = "permission_error"
    NOT_FOUND = "not_found"
    UNKNOWN = "unknown"


class EventType(str, Enum):
    TASK_START = "task_start"
    TOOL_SELECTED = "tool_selected"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    VALIDATION = "validation"
    RETRY = "retry"
    VERIFY = "verify"
    TASK_END = "task_end"


class Status(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"
    DEGRADED = "degraded"
    STOPPED = "stopped"


class ToolError(Exception):
    def __init__(
        self,
        error_type: ErrorType,
        message: str,
        *,
        retryable: bool | None = None,
        field: str | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.field = field
        self.retryable = (
            retryable
            if retryable is not None
            else error_type in {ErrorType.TIMEOUT, ErrorType.CONNECTION_ERROR}
        )


class CustomerProfileInput(BaseModel):
    customer_id: str = Field(..., min_length=1)

    model_config = {"json_schema_extra": {"examples": [{"customer_id": "CUST-001"}]}}


class CustomerProfile(BaseModel):
    customer_id: str
    customer_name: str
    industry: str
    country: str
    status: str


class OrderListInput(BaseModel):
    customer_id: str
    start_date: str
    end_date: str

    @field_validator("start_date", "end_date")
    @classmethod
    def iso_date(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Date must be YYYY-MM-DD, got '{value}'") from exc
        return value

    @model_validator(mode="after")
    def order_dates(self) -> OrderListInput:
        if date.fromisoformat(self.start_date) > date.fromisoformat(self.end_date):
            raise ValueError("start_date must not be later than end_date")
        return self


class OrderItem(BaseModel):
    order_id: str
    amount: float
    currency: str
    status: str
    created_at: str


class OrderListOutput(BaseModel):
    items: list[OrderItem]
    total: int


class OpportunityListInput(BaseModel):
    customer_id: str
    status: str = "open"


class OpportunityItem(BaseModel):
    opportunity_id: str
    name: str
    amount: float
    currency: str
    stage: str
    status: str = "open"


class OpportunityListOutput(BaseModel):
    items: list[OpportunityItem]
    total: int


class TraceEvent(BaseModel):
    trace_id: str
    task_id: str
    step: int
    event_type: EventType
    tool_name: str | None = None
    args_summary: dict[str, Any] | None = None
    status: Status
    error_type: ErrorType | None = None
    error_message: str | None = None
    latency_ms: int = 0
    attempt: int = 1
    evidence_id: str | None = None
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ToolCallSpec(BaseModel):
    tool_name: str
    args: dict[str, Any]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def tool_json_schemas() -> dict[str, dict[str, Any]]:
    return {
        "customer.get_profile": {
            "name": "customer.get_profile",
            "description": "Get CRM customer profile by id",
            "parameters": CustomerProfileInput.model_json_schema(),
        },
        "order.list": {
            "name": "order.list",
            "description": "List customer orders in a date range",
            "parameters": OrderListInput.model_json_schema(),
        },
        "opportunity.list": {
            "name": "opportunity.list",
            "description": "List customer opportunities by status",
            "parameters": OpportunityListInput.model_json_schema(),
        },
    }
