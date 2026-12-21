from __future__ import annotations

import time
from typing import Any

from crm_eval.schemas import EventType

from agent_system_lab.mcp.adapter import MockCrmAdapter
from agent_system_lab.mcp.registry import ToolRegistry, UnknownToolError
from agent_system_lab.models import ToolErrorCode, ToolErrorPayload, ToolResult
from agent_system_lab.observability.trace import TraceRecorder


class ToolExecutor:
    def __init__(self, registry: ToolRegistry, adapter: MockCrmAdapter) -> None:
        self.registry = registry
        self.adapter = adapter

    def execute(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        tenant_id: str,
        trace: TraceRecorder,
        turn_index: int,
        idempotency_key: str | None = None,
    ) -> ToolResult:
        del idempotency_key  # Phase 1 tools are read_only
        t0 = time.perf_counter()
        try:
            spec = self.registry.get(tool_name=tool_name, tenant_id=tenant_id)
        except UnknownToolError:
            result = ToolResult(
                success=False,
                tool=tool_name,
                error=ToolErrorPayload(
                    code=ToolErrorCode.INVALID_ARGUMENT,
                    message=f"Unknown tool {tool_name}",
                    retryable=False,
                ),
            )
            trace.emit(
                event_type="TOOL_CALL",
                status="failed",
                turn_index=turn_index,
                tool_name=tool_name,
                args_summary=arguments,
                error_type=result.error.code.value if result.error else None,
                error_message=result.error.message if result.error else None,
            )
            return result

        if spec.idempotency != "read_only" and spec.risk_level == "high":
            return ToolResult(
                success=False,
                tool=tool_name,
                error=ToolErrorPayload(
                    code=ToolErrorCode.PERMISSION_DENIED,
                    message="High-risk write tools are not enabled in Phase 1",
                    retryable=False,
                ),
            )

        trace.emit(
            event_type="TOOL_CALL",
            status="success",
            turn_index=turn_index,
            tool_name=tool_name,
            args_summary=arguments,
        )
        result = self.adapter.invoke(
            tool_name=tool_name,
            arguments=arguments,
            timeout_ms=spec.timeout_ms,
            max_retries=spec.retry_policy.max_retries,
            retryable_errors=spec.retry_policy.retryable_errors,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        for event in self.adapter.last_runtime_events:
            if event.event_type == EventType.VALIDATION:
                trace.emit(
                    event_type="VALIDATION",
                    status=event.status.value,
                    turn_index=turn_index,
                    tool_name=tool_name,
                    args_summary=arguments,
                    error_type=None
                    if event.error_type is None
                    else result.error.code.value
                    if result.error
                    else event.error_type.value,
                    error_message=event.error_message,
                    latency_ms=event.latency_ms,
                    attempt=event.attempt,
                )
            elif event.event_type == EventType.RETRY:
                trace.emit(
                    event_type="RETRY",
                    status="retrying",
                    turn_index=turn_index,
                    tool_name=tool_name,
                    error_type=None
                    if result.error is None and event.error_type is None
                    else (
                        "TOOL_TIMEOUT"
                        if event.error_type and event.error_type.value == "timeout"
                        else event.error_type.value
                        if event.error_type
                        else None
                    ),
                    error_message=event.error_message,
                    attempt=event.attempt,
                )
        if result.success:
            trace.emit(
                event_type="TOOL_RESULT",
                status="success",
                turn_index=turn_index,
                tool_name=tool_name,
                args_summary=arguments,
                latency_ms=latency_ms,
                attempt=result.attempts,
                evidence_id=result.evidence_id,
            )
        else:
            trace.emit(
                event_type="TOOL_RESULT",
                status="failed",
                turn_index=turn_index,
                tool_name=tool_name,
                args_summary=arguments,
                error_type=result.error.code.value if result.error else None,
                error_message=result.error.message if result.error else None,
                latency_ms=latency_ms,
                attempt=result.attempts,
            )
        return result
