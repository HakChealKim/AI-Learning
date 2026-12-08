"""Shared schemas for MCP-style tools, errors, and traces."""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class ErrorType(str, Enum):
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    RATE_LIMIT = "rate_limit"
    VALIDATION_ERROR = "validation_error"
    PERMISSION_ERROR = "permission_error"
    NOT_FOUND = "not_found"
    UNKNOWN = "unknown"


class EventType(str, Enum):
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    RETRY = "retry"
    VALIDATION = "validation"
    TASK_START = "task_start"
    TASK_END = "task_end"


class Status(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"
    DEGRADED = "degraded"


# ---- Tool I/O -------------------------------------------------------------


class CustomerProfileInput(BaseModel):
    customer_id: str = Field(..., min_length=1)


class CustomerProfile(BaseModel):
    customer_id: str
    customer_name: str
    industry: str
    country: str
    status: str


class OrderListInput(BaseModel):
    customer_id: str = Field(..., min_length=1)
    start_date: str
    end_date: str

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_iso_date(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(
                f"Date must be ISO 8601 YYYY-MM-DD, got '{value}'"
            ) from exc
        return value

    @model_validator(mode="after")
    def start_before_end(self) -> OrderListInput:
        start = date.fromisoformat(self.start_date)
        end = date.fromisoformat(self.end_date)
        if start > end:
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
    customer_id: str = Field(..., min_length=1)
    status: str = "open"


class OpportunityItem(BaseModel):
    opportunity_id: str
    name: str
    amount: float
    currency: str
    stage: str


class OpportunityListOutput(BaseModel):
    items: list[OpportunityItem]
    total: int


# ---- Runtime errors / traces ---------------------------------------------


class ToolError(Exception):
    """Structured tool failure used by middleware and evaluators."""

    def __init__(
        self,
        error_type: ErrorType,
        message: str,
        *,
        field: str | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.field = field
        if retryable is None:
            retryable = error_type in {
                ErrorType.TIMEOUT,
                ErrorType.CONNECTION_ERROR,
            }
        self.retryable = retryable


class TraceEvent(BaseModel):
    trace_id: str
    task_id: str
    session_id: str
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


class AnalysisResult(BaseModel):
    task_id: str
    outcome: Status
    summary: str
    profile: CustomerProfile | None = None
    orders: OrderListOutput | None = None
    opportunities: OpportunityListOutput | None = None
    missing: list[str] = Field(default_factory=list)
    error_type: ErrorType | None = None
    error_message: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    trace_id: str
    latency_ms: int = 0


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
