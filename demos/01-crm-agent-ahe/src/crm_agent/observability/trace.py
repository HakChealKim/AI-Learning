"""In-memory trace collector for a single agent run."""

from __future__ import annotations

from typing import Any

from crm_agent.schemas import ErrorType, EventType, Status, TraceEvent, utc_now_iso


SENSITIVE_KEYS = {"token", "password", "secret", "api_key", "authorization"}


def summarize_args(args: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return a redacted argument summary suitable for traces."""
    if args is None:
        return None
    summary: dict[str, Any] = {}
    for key, value in args.items():
        if key.lower() in SENSITIVE_KEYS:
            summary[key] = "***"
        elif isinstance(value, str) and len(value) > 120:
            summary[key] = value[:117] + "..."
        else:
            summary[key] = value
    return summary


class TraceCollector:
    def __init__(
        self,
        *,
        trace_id: str,
        task_id: str,
        session_id: str,
    ) -> None:
        self.trace_id = trace_id
        self.task_id = task_id
        self.session_id = session_id
        self.events: list[TraceEvent] = []
        self._step = 0

    def next_step(self) -> int:
        self._step += 1
        return self._step

    def emit(
        self,
        *,
        event_type: EventType,
        status: Status,
        tool_name: str | None = None,
        args_summary: dict[str, Any] | None = None,
        error_type: ErrorType | None = None,
        error_message: str | None = None,
        latency_ms: int = 0,
        attempt: int = 1,
        evidence_id: str | None = None,
        step: int | None = None,
    ) -> TraceEvent:
        event = TraceEvent(
            trace_id=self.trace_id,
            task_id=self.task_id,
            session_id=self.session_id,
            step=step if step is not None else self.next_step(),
            event_type=event_type,
            tool_name=tool_name,
            args_summary=summarize_args(args_summary),
            status=status,
            error_type=error_type,
            error_message=error_message,
            latency_ms=latency_ms,
            attempt=attempt,
            evidence_id=evidence_id,
            timestamp=utc_now_iso(),
        )
        self.events.append(event)
        return event
