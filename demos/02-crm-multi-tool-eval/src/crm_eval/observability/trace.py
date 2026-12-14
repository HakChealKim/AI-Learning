from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from crm_eval.config import ARTIFACTS_DIR
from crm_eval.schemas import ErrorType, EventType, Status, TraceEvent, utc_now_iso

SENSITIVE = {"token", "password", "secret", "api_key", "authorization"}


def redact(args: dict[str, Any] | None) -> dict[str, Any] | None:
    if args is None:
        return None
    out: dict[str, Any] = {}
    for k, v in args.items():
        out[k] = "***" if k.lower() in SENSITIVE else v
    return out


class TraceCollector:
    def __init__(self, *, trace_id: str, task_id: str) -> None:
        self.trace_id = trace_id
        self.task_id = task_id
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
            step=step if step is not None else self.next_step(),
            event_type=event_type,
            tool_name=tool_name,
            args_summary=redact(args_summary),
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


class TraceStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or (ARTIFACTS_DIR / "traces")
        self.root.mkdir(parents=True, exist_ok=True)

    def write_all(self, events: list[TraceEvent]) -> Path:
        path = self.root / f"{events[0].trace_id}.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for event in events:
                handle.write(event.model_dump_json() + "\n")
        return path

    def load(self, trace_id: str) -> list[TraceEvent]:
        path = self.root / f"{trace_id}.jsonl"
        if not path.exists():
            return []
        out: list[TraceEvent] = []
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    out.append(TraceEvent.model_validate(json.loads(line)))
        return out
