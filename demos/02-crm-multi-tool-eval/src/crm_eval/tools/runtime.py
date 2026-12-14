from __future__ import annotations

import time
import uuid
from collections import defaultdict
from typing import Any, Callable, Type

from pydantic import BaseModel, ValidationError

from crm_eval.observability.trace import TraceCollector
from crm_eval.schemas import ErrorType, EventType, Status, ToolError


class FaultInjector:
    def __init__(self, scenarios: list[dict[str, Any]] | None = None) -> None:
        self.scenarios = scenarios or []
        self._attempts: dict[str, int] = defaultdict(int)

    def corrupt_args(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        mutated = dict(args)
        for sc in self.scenarios:
            if sc.get("tool_name") != tool_name:
                continue
            if sc.get("error_type") != "validation_error":
                continue
            field = sc.get("invalid_field", "start_date")
            mutated[field] = sc.get("invalid_value", "not-a-date")
        return mutated

    def maybe_raise(self, tool_name: str) -> None:
        self._attempts[tool_name] += 1
        attempt = self._attempts[tool_name]
        for sc in self.scenarios:
            if sc.get("tool_name") != tool_name:
                continue
            et = sc.get("error_type")
            if et == "validation_error":
                continue
            fail_n = int(sc.get("fail_first_n_attempts", 1))
            if attempt > fail_n:
                continue
            if et == "timeout":
                raise ToolError(ErrorType.TIMEOUT, "Tool execution timed out")
            if et == "permission_error":
                raise ToolError(
                    ErrorType.PERMISSION_ERROR,
                    "Permission denied",
                    retryable=False,
                )
            if et == "connection_error":
                raise ToolError(ErrorType.CONNECTION_ERROR, "Connection error")
            raise ToolError(ErrorType.UNKNOWN, f"Injected {et}", retryable=False)


class ToolRuntime:
    def __init__(
        self,
        *,
        tracer: TraceCollector,
        fault_injector: FaultInjector | None = None,
        max_retries: int = 2,
        retryable: tuple[str, ...] = ("timeout", "connection_error"),
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self.tracer = tracer
        self.fault = fault_injector or FaultInjector([])
        self.max_retries = max_retries
        self.retryable = set(retryable)
        self._sleep = sleep or (lambda _s: None)

    def invoke(
        self,
        *,
        tool_name: str,
        args: dict[str, Any],
        input_model: Type[BaseModel],
        execute: Callable[[BaseModel], Any],
    ) -> tuple[Any, str | None]:
        step = self.tracer.next_step()
        self.tracer.emit(
            event_type=EventType.TOOL_CALL,
            status=Status.SUCCESS,
            tool_name=tool_name,
            args_summary=args,
            step=step,
        )
        attempt = 0
        while True:
            attempt += 1
            t0 = time.perf_counter()
            working = self.fault.corrupt_args(tool_name, args)
            try:
                try:
                    payload = input_model.model_validate(working)
                except ValidationError as exc:
                    raise ToolError(
                        ErrorType.VALIDATION_ERROR,
                        str(exc.errors()[0].get("msg", "validation failed")),
                        retryable=False,
                    ) from exc
                self.tracer.emit(
                    event_type=EventType.VALIDATION,
                    status=Status.SUCCESS,
                    tool_name=tool_name,
                    args_summary=working,
                    step=step,
                    attempt=attempt,
                )
                self.fault.maybe_raise(tool_name)
                result = execute(payload)
                evidence = f"EVD-{uuid.uuid4().hex[:8]}"
                self.tracer.emit(
                    event_type=EventType.TOOL_RESULT,
                    status=Status.SUCCESS,
                    tool_name=tool_name,
                    args_summary=working,
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                    step=step,
                    attempt=attempt,
                    evidence_id=evidence,
                )
                return result, evidence
            except ToolError as exc:
                self.tracer.emit(
                    event_type=(
                        EventType.VALIDATION
                        if exc.error_type == ErrorType.VALIDATION_ERROR
                        else EventType.TOOL_RESULT
                    ),
                    status=Status.FAILED,
                    tool_name=tool_name,
                    args_summary=working,
                    error_type=exc.error_type,
                    error_message=exc.message,
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                    step=step,
                    attempt=attempt,
                )
                can_retry = (
                    exc.error_type.value in self.retryable
                    and exc.retryable
                    and attempt <= self.max_retries
                )
                if not can_retry:
                    raise
                self.tracer.emit(
                    event_type=EventType.RETRY,
                    status=Status.RETRYING,
                    tool_name=tool_name,
                    error_type=exc.error_type,
                    error_message=exc.message,
                    step=step,
                    attempt=attempt,
                )
                self._sleep(0.01)
