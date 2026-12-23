"""Pydantic models. Field names follow docs/04-core-interfaces.md."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    RETRYING = "RETRYING"


class PlanNode(BaseModel):
    plan_id: str
    parent_plan_id: str | None = None
    intent: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    dependencies: list[str] = Field(default_factory=list)
    execution_result: Any | None = None
    failure_reason: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    tool_name: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    parallel_group: str | None = None
    node_kind: Literal["root", "task"] = "task"


class Plan(BaseModel):
    plan_id: str
    session_id: str
    tenant_id: str
    intent: str
    entities: dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    nodes: list[PlanNode] = Field(default_factory=list)
    version: int = 1
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class IntentLabel(str, Enum):
    CUSTOMER_PROFILE = "CUSTOMER_PROFILE"
    CUSTOMER_PURCHASE = "CUSTOMER_PURCHASE"
    CUSTOMER_RISK = "CUSTOMER_RISK"
    CUSTOMER_OPPORTUNITY = "CUSTOMER_OPPORTUNITY"
    CUSTOMER_FOLLOWUP = "CUSTOMER_FOLLOWUP"
    CUSTOMER_COMPREHENSIVE = "CUSTOMER_COMPREHENSIVE"
    RAG_SEARCH = "RAG_SEARCH"
    SEO_ANALYSIS = "SEO_ANALYSIS"
    GENERAL_QA = "GENERAL_QA"


class IntentResult(BaseModel):
    intent: IntentLabel
    entities: dict[str, Any] = Field(default_factory=dict)
    required_data: list[str] = Field(default_factory=list)
    requires_tools: bool = False
    complexity: Literal["low", "medium", "high"] = "low"
    inherited_from_session: bool = False
    corrected: bool = False


class ToolErrorCode(str, Enum):
    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    TOOL_UNAVAILABLE = "TOOL_UNAVAILABLE"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    EMPTY_RESULT = "EMPTY_RESULT"
    DATA_CONFLICT = "DATA_CONFLICT"
    RATE_LIMIT = "RATE_LIMIT"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    NOT_FOUND = "NOT_FOUND"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class ToolErrorPayload(BaseModel):
    code: ToolErrorCode
    message: str
    retryable: bool = False
    field: str | None = None


class ToolResult(BaseModel):
    success: bool
    tool: str
    data: Any | None = None
    source: str = "crm-mock-v1"
    timestamp: str = Field(default_factory=utc_now_iso)
    record_count: int = 0
    error: ToolErrorPayload | None = None
    evidence_id: str | None = None
    empty_result: bool = False
    attempts: int = 1


class EvidenceItem(BaseModel):
    claim: str
    source_tool: str
    record_ids: list[str] = Field(default_factory=list)


class AnalysisReport(BaseModel):
    conclusion: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    confidence: float = 1.0
    empty_result: bool = False
    query_failed: bool = False


class SessionMessage(BaseModel):
    message_id: str
    turn_index: int
    role: Literal["user", "assistant", "system"]
    content: str
    intent_snapshot: IntentResult | None = None
    trace_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class SessionRecord(BaseModel):
    session_id: str
    user_id: str
    tenant_id: str
    status: Literal["active", "closed", "expired"] = "active"
    conversation_history: list[SessionMessage] = Field(default_factory=list)
    current_task: dict[str, Any] | None = None
    current_plan: dict[str, Any] | None = None
    session_summary: str | None = None
    memory_reference: str | None = None
    last_intent: IntentResult | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class RetryPolicy(BaseModel):
    max_retries: int = 2
    retryable_errors: list[ToolErrorCode] = Field(
        default_factory=lambda: [
            ToolErrorCode.TOOL_TIMEOUT,
            ToolErrorCode.TOOL_UNAVAILABLE,
        ]
    )


class ToolSpec(BaseModel):
    tool_name: str
    server_id: str = "crm-mock-v1"
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permission: str = "crm.read"
    tenant_scope: str = "global_mock"
    timeout_ms: int = 5000
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    idempotency: Literal["read_only", "idempotent", "non_idempotent"] = "read_only"
    risk_level: Literal["low", "medium", "high"] = "low"
    enabled: bool = True


class TraceEvent(BaseModel):
    trace_id: str
    session_id: str
    tenant_id: str
    task_id: str
    step: int
    turn_index: int
    event_type: str
    tool_name: str | None = None
    args_summary: dict[str, Any] | None = None
    status: str
    error_type: str | None = None
    error_message: str | None = None
    latency_ms: int = 0
    attempt: int = 1
    evidence_id: str | None = None
    timestamp: str = Field(default_factory=utc_now_iso)


class UserTurnRequest(BaseModel):
    session_id: str | None = None
    user_id: str
    tenant_id: str
    query: str
    task_id: str = "CRM-DEMO"
    fault_pack: str | None = None


class Observation(BaseModel):
    tool: str
    success: bool
    empty_result: bool = False
    record_count: int = 0
    record_ids: list[str] = Field(default_factory=list)
    summary: str
    fields: dict[str, Any] = Field(default_factory=dict)
    raw_result_id: str
    error_code: str | None = None
    error_message: str | None = None
    duplicate_of: str | None = None


class TokenBudget(BaseModel):
    max_tokens: int = 1200
    recent_message_limit: int = 6
    long_term_limit: int = 5


class TaskContext(BaseModel):
    intent: str
    entities: dict[str, Any] = Field(default_factory=dict)
    plan_id: str | None = None
    observations: list[Observation] = Field(default_factory=list)


class ContextBundle(BaseModel):
    system: str
    task: dict[str, Any] = Field(default_factory=dict)
    recent: list[dict[str, Any]] = Field(default_factory=list)
    long_term: list[dict[str, Any]] = Field(default_factory=list)
    estimated_tokens: int = 0
    compressed: bool = False
    over_budget: bool = False
    dropped_recent: int = 0
    raw_result_ids: list[str] = Field(default_factory=list)
    record_ids: list[str] = Field(default_factory=list)


class MemoryItem(BaseModel):
    memory_id: str
    tenant_id: str
    user_id: str
    kind: Literal["customer_focus", "last_report", "inactive_stop"]
    content: dict[str, Any] = Field(default_factory=dict)
    source_trace_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class RawToolResult(BaseModel):
    result_id: str
    trace_id: str
    tenant_id: str
    tool_name: str
    success: bool
    record_count: int = 0
    source: str = "crm-mock-v1"
    data: Any | None = None
    error: dict[str, Any] | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class ClaimCheck(BaseModel):
    claim: str
    source_tool: str
    record_ids: list[str] = Field(default_factory=list)
    supported: bool
    reason: str


class VerificationResult(BaseModel):
    verification_id: str
    trace_id: str
    tenant_id: str
    passed: bool
    evidence_coverage: float
    supported_claims: int
    total_claims: int
    unsupported_claims: list[str] = Field(default_factory=list)
    claim_checks: list[ClaimCheck] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    empty_vs_failure: str | None = None
    notes: list[str] = Field(default_factory=list)
    skipped: bool = False
    report: dict[str, Any] | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class RecoveryAction(BaseModel):
    kind: Literal[
        "retry",
        "replan",
        "prune",
        "terminate",
        "disclose_empty",
        "disclose_conflict",
    ]
    reason: str
    retryable: bool = False


class AgentVariant(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class EvalTaskScore(BaseModel):
    task_id: str
    variant: AgentVariant
    passed: bool
    tool_selection_correct: bool
    parameter_correct: bool
    evidence_coverage: float
    claim_evidence_coverage: float
    tool_calls: int
    latency_ms: int
    intent_correct: bool
    execution_success: bool
    hallucination: bool
    recoverable_event: bool = False
    recovery_success: bool | None = None
    estimated_tokens: int = 0
    failure_category: str | None = None
    predicted_intent: str | None = None
    selected_tools: list[str] = Field(default_factory=list)
    gold_tools: list[str] = Field(default_factory=list)
    error_code: str | None = None
    trace_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class EvalMetrics(BaseModel):
    tool_selection_accuracy: float
    parameter_accuracy: float
    task_success_rate: float
    evidence_coverage: float
    claim_evidence_coverage: float
    average_tool_calls: float
    average_latency_ms: float
    intent_accuracy: float
    execution_success_rate: float
    recovery_success_rate: float | None
    hallucination_rate: float
    cost_per_task_tool_calls: float
    cost_per_task_estimated_tokens: float
    total_tasks: int
    passed_tasks: list[str] = Field(default_factory=list)
    failed_tasks: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class EvalRun(BaseModel):
    run_id: str
    tenant_id: str
    dataset_version: str
    variant: AgentVariant
    policy_version: str
    metrics: EvalMetrics
    scores: list[EvalTaskScore] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


class UserTurnResponse(BaseModel):
    session_id: str
    trace_id: str
    intent: IntentResult
    report: AnalysisReport | None = None
    tool_results: list[ToolResult] = Field(default_factory=list)
    error: ToolErrorPayload | None = None
    policy_version: str
    termination_reason: str | None = None
    plan: Plan | None = None
    observations: list[Observation] = Field(default_factory=list)
    context: ContextBundle | None = None
    memory_reference: str | None = None
    verification: VerificationResult | None = None
    recovery: RecoveryAction | None = None
