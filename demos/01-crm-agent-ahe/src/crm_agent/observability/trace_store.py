"""Persist and query TraceEvents as JSONL files."""

from __future__ import annotations

import json
from pathlib import Path

from crm_agent.config import ARTIFACTS_DIR
from crm_agent.schemas import TraceEvent


class TraceStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or (ARTIFACTS_DIR / "traces")
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, trace_id: str) -> Path:
        return self.root / f"{trace_id}.jsonl"

    def append(self, event: TraceEvent) -> None:
        path = self.path_for(event.trace_id)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(event.model_dump_json() + "\n")

    def write_all(self, events: list[TraceEvent]) -> Path:
        if not events:
            raise ValueError("No events to write")
        path = self.path_for(events[0].trace_id)
        with path.open("w", encoding="utf-8") as handle:
            for event in events:
                handle.write(event.model_dump_json() + "\n")
        return path

    def load(self, trace_id: str) -> list[TraceEvent]:
        path = self.path_for(trace_id)
        if not path.exists():
            return []
        events: list[TraceEvent] = []
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                events.append(TraceEvent.model_validate(json.loads(line)))
        return events

    def query(
        self,
        *,
        trace_id: str | None = None,
        task_id: str | None = None,
        session_id: str | None = None,
    ) -> list[TraceEvent]:
        files = (
            [self.path_for(trace_id)]
            if trace_id
            else sorted(self.root.glob("*.jsonl"))
        )
        matched: list[TraceEvent] = []
        for path in files:
            if not path.exists():
                continue
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    event = TraceEvent.model_validate(json.loads(line))
                    if task_id and event.task_id != task_id:
                        continue
                    if session_id and event.session_id != session_id:
                        continue
                    matched.append(event)
        return matched
