"""Persist verification reports. Lookups must include tenant_id."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import VerificationResult


class VerificationStore(Protocol):
    def put(self, record: VerificationResult) -> VerificationResult: ...
    def get(
        self, *, verification_id: str, tenant_id: str
    ) -> VerificationResult | None: ...


class InMemoryVerificationStore:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], VerificationResult] = {}

    def put(self, record: VerificationResult) -> VerificationResult:
        stored = record.model_copy(deep=True)
        self._rows[(record.verification_id, record.tenant_id)] = stored
        return stored.model_copy(deep=True)

    def get(
        self, *, verification_id: str, tenant_id: str
    ) -> VerificationResult | None:
        row = self._rows.get((verification_id, tenant_id))
        return None if row is None else row.model_copy(deep=True)


VERIFICATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS verification_reports (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    trace_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    evidence_coverage REAL NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (verification_id, tenant_id)
);
"""


class SqliteVerificationStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(VERIFICATION_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def put(self, record: VerificationResult) -> VerificationResult:
        stored = record.model_copy(deep=True)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verification_reports (
                    verification_id, tenant_id, trace_id, passed,
                    evidence_coverage, payload, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stored.verification_id,
                    stored.tenant_id,
                    stored.trace_id,
                    1 if stored.passed else 0,
                    stored.evidence_coverage,
                    stored.model_dump_json(),
                    stored.created_at,
                ),
            )
        return stored

    def get(
        self, *, verification_id: str, tenant_id: str
    ) -> VerificationResult | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload FROM verification_reports
                 WHERE verification_id=? AND tenant_id=?
                """,
                (verification_id, tenant_id),
            ).fetchone()
        if row is None:
            return None
        return VerificationResult.model_validate(json.loads(row["payload"]))
