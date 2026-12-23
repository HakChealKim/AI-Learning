"""Plan persistence. SQLite is the Phase 2 stand-in; memory is for tests."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import Plan, utc_now_iso
from agent_system_lab.session.persistence import SessionConflictError


class PlanPersistence(Protocol):
    def save(self, plan: Plan, *, expected_version: int | None = None) -> Plan: ...
    def get(self, *, plan_id: str, tenant_id: str) -> Plan | None: ...


class InMemoryPlanPersistence:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], Plan] = {}

    def save(self, plan: Plan, *, expected_version: int | None = None) -> Plan:
        key = (plan.plan_id, plan.tenant_id)
        current = self._rows.get(key)
        if current is None:
            if expected_version not in (None, 0):
                raise SessionConflictError(f"plan missing: {plan.plan_id}")
            stored = plan.model_copy(deep=True)
            stored.version = 1
            stored.updated_at = utc_now_iso()
            self._rows[key] = stored
            return stored.model_copy(deep=True)
        if expected_version is not None and current.version != expected_version:
            raise SessionConflictError(
                f"plan version conflict: expected {expected_version}, got {current.version}"
            )
        stored = plan.model_copy(deep=True)
        stored.version = current.version + 1
        stored.updated_at = utc_now_iso()
        self._rows[key] = stored
        return stored.model_copy(deep=True)

    def get(self, *, plan_id: str, tenant_id: str) -> Plan | None:
        row = self._rows.get((plan_id, tenant_id))
        return None if row is None else row.model_copy(deep=True)


PLAN_SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    plan_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    version INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (plan_id, tenant_id)
);
"""


class SqlitePlanPersistence:
    """Phase 2 stand-in for the plans table in docs/03-database-design.md."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(PLAN_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, plan: Plan, *, expected_version: int | None = None) -> Plan:
        current = self.get(plan_id=plan.plan_id, tenant_id=plan.tenant_id)
        stored = plan.model_copy(deep=True)
        stored.updated_at = utc_now_iso()
        if current is None:
            if expected_version not in (None, 0):
                raise SessionConflictError(f"plan missing: {plan.plan_id}")
            stored.version = 1
            payload = stored.model_dump(mode="json")
            try:
                with self._connect() as conn:
                    conn.execute(
                        """
                        INSERT INTO plans (
                            plan_id, tenant_id, session_id, status, payload, version, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            stored.plan_id,
                            stored.tenant_id,
                            stored.session_id,
                            stored.status.value,
                            json.dumps(payload, ensure_ascii=False),
                            stored.version,
                            stored.updated_at,
                        ),
                    )
            except sqlite3.IntegrityError as exc:
                raise SessionConflictError(str(exc)) from exc
            return stored
        if expected_version is not None and current.version != expected_version:
            raise SessionConflictError(
                f"plan version conflict: expected {expected_version}, got {current.version}"
            )
        stored.version = current.version + 1
        payload = stored.model_dump(mode="json")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE plans
                   SET session_id=?, status=?, payload=?, version=?, updated_at=?
                 WHERE plan_id=? AND tenant_id=? AND version=?
                """,
                (
                    stored.session_id,
                    stored.status.value,
                    json.dumps(payload, ensure_ascii=False),
                    stored.version,
                    stored.updated_at,
                    stored.plan_id,
                    stored.tenant_id,
                    current.version,
                ),
            )
            if cur.rowcount != 1:
                raise SessionConflictError(
                    f"plan version conflict or missing plan: {plan.plan_id}"
                )
        return stored

    def get(self, *, plan_id: str, tenant_id: str) -> Plan | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM plans WHERE plan_id=? AND tenant_id=?",
                (plan_id, tenant_id),
            ).fetchone()
        if row is None:
            return None
        return Plan.model_validate(json.loads(row["payload"]))
