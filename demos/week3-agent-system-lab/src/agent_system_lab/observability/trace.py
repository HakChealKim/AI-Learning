"""Phase 1 Agent Trace: event log plus Day4-aligned JSONL rows."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from agent_system_lab import POLICY_VERSION
from agent_system_lab.models import TraceEvent, utc_now_iso

SENSITIVE_KEYS = {
    "token",
    "password",
    "secret",
    "api_key",
    "authorization",
    "access_key",
}


def redact_args(args: dict[str, Any] | None) -> dict[str, Any] | None:
    if args is None:
        return None
    out: dict[str, Any] = {}
    for key, value in args.items():
        if key.lower() in SENSITIVE_KEYS:
            out[key] = "***"
        elif isinstance(value, dict):
            out[key] = redact_args(value)
        else:
            out[key] = value
    return out


class TraceRecorder:
    def __init__(self) -> None:
        self.trace_id = ""
        self.session_id = ""
        self.tenant_id = ""
        self.task_id = ""
        self.policy_version = POLICY_VERSION
        self.events: list[TraceEvent] = []
        self.rows: list[dict[str, Any]] = []
        self._step = 0
        self.status = "running"
        self.termination_reason: str | None = None

    def start(
        self, *, session_id: str, tenant_id: str, task_id: str, policy_version: str
    ) -> str:
        self.trace_id = f"TRACE-{uuid.uuid4().hex[:8].upper()}"
        self.session_id = session_id
        self.tenant_id = tenant_id
        self.task_id = task_id
        self.policy_version = policy_version
        self.events = []
        self.rows = []
        self._step = 0
        self.status = "running"
        self.termination_reason = None
        return self.trace_id

    def emit(
        self,
        *,
        event_type: str,
        status: str,
        turn_index: int,
        tool_name: str | None = None,
        args_summary: dict[str, Any] | None = None,
        error_type: str | None = None,
        error_message: str | None = None,
        latency_ms: int = 0,
        attempt: int = 1,
        evidence_id: str | None = None,
    ) -> TraceEvent:
        self._step += 1
        event = TraceEvent(
            trace_id=self.trace_id,
            session_id=self.session_id,
            tenant_id=self.tenant_id,
            task_id=self.task_id,
            step=self._step,
            turn_index=turn_index,
            event_type=event_type,
            tool_name=tool_name,
            args_summary=redact_args(args_summary),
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

    def add_row(
        self,
        *,
        turn_index: int,
        state: str,
        action: str,
        tool_name: str | None,
        arguments: dict[str, Any] | None,
        observation: Any,
        termination_reason: str | None,
    ) -> None:
        self.rows.append(
            {
                "trace_id": self.trace_id,
                "task_id": self.task_id,
                "turn_index": turn_index,
                "policy_version": self.policy_version,
                "state": state,
                "action": action,
                "tool_name": tool_name,
                "arguments": redact_args(arguments),
                "observation": observation,
                "reward": 0.0,
                "termination_reason": termination_reason,
                "reward_source": "disabled_phase1",
            }
        )

    def finish(self, *, status: str, termination_reason: str) -> None:
        self.status = status
        self.termination_reason = termination_reason

    def export_jsonl(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for row in self.rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return path

    def export_events(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for event in self.events:
                handle.write(event.model_dump_json() + "\n")
        return path
