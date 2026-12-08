"""Shared tool execution pipeline: validate → inject → execute → retry → trace."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Type

from pydantic import BaseModel

from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.middleware.retry import RetryPolicy
from crm_agent.middleware.validation import validate_tool_args
from crm_agent.observability.trace import TraceCollector
from crm_agent.observability.trace_store import TraceStore
from crm_agent.schemas import ErrorType, EventType, Status, ToolError


class ToolRuntime:
    """Coordinates middleware and tracing around simulated MCP tool calls."""

    def __init__(
        self,
        *,
        tracer: TraceCollector,
        fault_injector: FaultInjector | None = None,
        retry_policy: RetryPolicy | None = None,
        trace_store: TraceStore | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self.tracer = tracer
        self.fault_injector = fault_injector or FaultInjector([])
        self.retry_policy = retry_policy or RetryPolicy.from_config()
        self.trace_store = trace_store
        self._sleep = sleep if sleep is not None else time.sleep

    def invoke(
        self,
        *,
        tool_name: str,
        args: dict[str, Any],
        input_model: Type[BaseModel],
        execute: Callable[[BaseModel], Any],
    ) -> tuple[Any, str | None]:
        """Execute a tool and return (result, evidence_id)."""
        step = self.tracer.next_step()
        self._record(
            event_type=EventType.TOOL_CALL,
            status=Status.SUCCESS,
            tool_name=tool_name,
            args_summary=args,
            step=step,
            attempt=1,
        )

        attempt = 0
        started_all = time.perf_counter()

        while True:
            attempt += 1
            started = time.perf_counter()
            working_args = self.fault_injector.corrupt_args_if_needed(
                tool_name, args
            )
            try:
                validated = validate_tool_args(input_model, working_args)
                self._record(
                    event_type=EventType.VALIDATION,
                    status=Status.SUCCESS,
                    tool_name=tool_name,
                    args_summary=working_args,
                    step=step,
                    attempt=attempt,
                )
                self.fault_injector.maybe_raise(tool_name, working_args)
                result = execute(validated)
                latency_ms = int((time.perf_counter() - started) * 1000)
                evidence_id = f"EVD-{uuid.uuid4().hex[:8]}"
                self._record(
                    event_type=EventType.TOOL_RESULT,
                    status=Status.SUCCESS,
                    tool_name=tool_name,
                    args_summary=working_args,
                    latency_ms=latency_ms,
                    step=step,
                    attempt=attempt,
                    evidence_id=evidence_id,
                )
                return result, evidence_id
            except ToolError as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                event_type = (
                    EventType.VALIDATION
                    if exc.error_type == ErrorType.VALIDATION_ERROR
                    else EventType.TOOL_RESULT
                )
                self._record(
                    event_type=event_type,
                    status=Status.FAILED,
                    tool_name=tool_name,
                    args_summary=working_args,
                    error_type=exc.error_type,
                    error_message=exc.message,
                    latency_ms=latency_ms,
                    step=step,
                    attempt=attempt,
                )

                elapsed_ms = int((time.perf_counter() - started_all) * 1000)
                can_retry = (
                    self.retry_policy.is_retryable(exc)
                    and attempt <= self.retry_policy.max_retries
                    and elapsed_ms < self.retry_policy.total_budget_ms
                )
                if not can_retry:
                    raise

                self._record(
                    event_type=EventType.RETRY,
                    status=Status.RETRYING,
                    tool_name=tool_name,
                    args_summary=args,
                    error_type=exc.error_type,
                    error_message=exc.message,
                    step=step,
                    attempt=attempt,
                )
                self._sleep(self.retry_policy.delay_ms(attempt) / 1000.0)

    def _record(self, **kwargs: Any) -> None:
        event = self.tracer.emit(**kwargs)
        if self.trace_store is not None:
            self.trace_store.append(event)
