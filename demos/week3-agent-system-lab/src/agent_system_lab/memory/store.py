"""Structured long-term memory. Shared by tenant_id + user_id."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import MemoryItem, utc_now_iso


def memory_reference_for(*, tenant_id: str, user_id: str) -> str:
    return f"MEM-{tenant_id}-{user_id}"


def new_memory_id() -> str:
    return f"MEMITEM-{uuid.uuid4().hex[:10].upper()}"


class MemoryStore(Protocol):
    def put(self, item: MemoryItem) -> MemoryItem: ...
    def list(
        self, *, tenant_id: str, user_id: str, limit: int = 5
    ) -> list[MemoryItem]: ...


class InMemoryMemoryStore:
    def __init__(self) -> None:
        self._rows: list[MemoryItem] = []

    def put(self, item: MemoryItem) -> MemoryItem:
        stored = item.model_copy(deep=True)
        self._rows.append(stored)
        return stored.model_copy(deep=True)

    def list(
        self, *, tenant_id: str, user_id: str, limit: int = 5
    ) -> list[MemoryItem]:
        matched = [
            item.model_copy(deep=True)
            for item in self._rows
            if item.tenant_id == tenant_id and item.user_id == user_id
        ]
        matched.sort(key=lambda item: item.created_at, reverse=True)
        return matched[:limit]


MEMORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS memory_items (
    memory_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    source_trace_id TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_tenant_user
    ON memory_items (tenant_id, user_id, created_at DESC);
"""


class SqliteMemoryStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(MEMORY_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def put(self, item: MemoryItem) -> MemoryItem:
        stored = item.model_copy(deep=True)
        if not stored.created_at:
            stored.created_at = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO memory_items (
                    memory_id, tenant_id, user_id, kind, content,
                    source_trace_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stored.memory_id,
                    stored.tenant_id,
                    stored.user_id,
                    stored.kind,
                    json.dumps(stored.content, ensure_ascii=False),
                    stored.source_trace_id,
                    stored.created_at,
                ),
            )
        return stored

    def list(
        self, *, tenant_id: str, user_id: str, limit: int = 5
    ) -> list[MemoryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT memory_id, tenant_id, user_id, kind, content,
                       source_trace_id, created_at
                  FROM memory_items
                 WHERE tenant_id=? AND user_id=?
                 ORDER BY created_at DESC
                 LIMIT ?
                """,
                (tenant_id, user_id, limit),
            ).fetchall()
        return [
            MemoryItem(
                memory_id=row["memory_id"],
                tenant_id=row["tenant_id"],
                user_id=row["user_id"],
                kind=row["kind"],
                content=json.loads(row["content"]),
                source_trace_id=row["source_trace_id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
