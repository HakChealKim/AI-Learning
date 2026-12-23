"""Persist uncompressed tool results. Context only keeps result_id pointers."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import RawToolResult


class RawResultStore(Protocol):
    def put(self, record: RawToolResult) -> RawToolResult: ...
    def get(self, *, result_id: str, tenant_id: str) -> RawToolResult | None: ...


class InMemoryRawResultStore:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], RawToolResult] = {}

    def put(self, record: RawToolResult) -> RawToolResult:
        stored = record.model_copy(deep=True)
        self._rows[(record.result_id, record.tenant_id)] = stored
        return stored.model_copy(deep=True)

    def get(self, *, result_id: str, tenant_id: str) -> RawToolResult | None:
        row = self._rows.get((result_id, tenant_id))
        return None if row is None else row.model_copy(deep=True)


RAW_SCHEMA = """
CREATE TABLE IF NOT EXISTS tool_raw_results (
    result_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    trace_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    success INTEGER NOT NULL,
    record_count INTEGER NOT NULL,
    source TEXT NOT NULL,
    data TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (result_id, tenant_id)
);
"""


class SqliteRawResultStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(RAW_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def put(self, record: RawToolResult) -> RawToolResult:
        stored = record.model_copy(deep=True)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO tool_raw_results (
                    result_id, tenant_id, trace_id, tool_name, success,
                    record_count, source, data, error, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stored.result_id,
                    stored.tenant_id,
                    stored.trace_id,
                    stored.tool_name,
                    1 if stored.success else 0,
                    stored.record_count,
                    stored.source,
                    None
                    if stored.data is None
                    else json.dumps(stored.data, ensure_ascii=False),
                    None
                    if stored.error is None
                    else json.dumps(stored.error, ensure_ascii=False),
                    stored.created_at,
                ),
            )
        return stored

    def get(self, *, result_id: str, tenant_id: str) -> RawToolResult | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT result_id, tenant_id, trace_id, tool_name, success,
                       record_count, source, data, error, created_at
                  FROM tool_raw_results
                 WHERE result_id=? AND tenant_id=?
                """,
                (result_id, tenant_id),
            ).fetchone()
        if row is None:
            return None
        return RawToolResult(
            result_id=row["result_id"],
            tenant_id=row["tenant_id"],
            trace_id=row["trace_id"],
            tool_name=row["tool_name"],
            success=bool(row["success"]),
            record_count=row["record_count"],
            source=row["source"],
            data=None if row["data"] is None else json.loads(row["data"]),
            error=None if row["error"] is None else json.loads(row["error"]),
            created_at=row["created_at"],
        )
