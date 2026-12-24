"""Persist evaluation runs. Lookups must include tenant_id."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import EvalRun, EvalTaskScore


class EvalStore(Protocol):
    def put(self, run: EvalRun) -> EvalRun: ...
    def get(self, *, run_id: str, tenant_id: str) -> EvalRun | None: ...


class InMemoryEvalStore:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], EvalRun] = {}

    def put(self, run: EvalRun) -> EvalRun:
        stored = run.model_copy(deep=True)
        self._rows[(run.run_id, run.tenant_id)] = stored
        return stored.model_copy(deep=True)

    def get(self, *, run_id: str, tenant_id: str) -> EvalRun | None:
        row = self._rows.get((run_id, tenant_id))
        return None if row is None else row.model_copy(deep=True)


EVAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS eval_runs (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    variant TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (run_id, tenant_id)
);
CREATE TABLE IF NOT EXISTS eval_task_scores (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    variant TEXT NOT NULL,
    passed INTEGER NOT NULL,
    payload TEXT NOT NULL,
    failure_category TEXT,
    trace_id TEXT,
    PRIMARY KEY (run_id, tenant_id, task_id)
);
"""


class SqliteEvalStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(EVAL_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def put(self, run: EvalRun) -> EvalRun:
        stored = run.model_copy(deep=True)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO eval_runs (
                    run_id, tenant_id, dataset_version, variant,
                    policy_version, metrics_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stored.run_id,
                    stored.tenant_id,
                    stored.dataset_version,
                    stored.variant.value,
                    stored.policy_version,
                    stored.metrics.model_dump_json(),
                    stored.created_at,
                ),
            )
            conn.execute(
                "DELETE FROM eval_task_scores WHERE run_id=? AND tenant_id=?",
                (stored.run_id, stored.tenant_id),
            )
            for score in stored.scores:
                conn.execute(
                    """
                    INSERT INTO eval_task_scores (
                        run_id, tenant_id, task_id, variant, passed,
                        payload, failure_category, trace_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        stored.run_id,
                        stored.tenant_id,
                        score.task_id,
                        score.variant.value,
                        1 if score.passed else 0,
                        score.model_dump_json(),
                        score.failure_category,
                        score.trace_id,
                    ),
                )
        return stored

    def get(self, *, run_id: str, tenant_id: str) -> EvalRun | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT dataset_version, variant, policy_version, metrics_json, created_at
                  FROM eval_runs
                 WHERE run_id=? AND tenant_id=?
                """,
                (run_id, tenant_id),
            ).fetchone()
            if row is None:
                return None
            score_rows = conn.execute(
                """
                SELECT payload FROM eval_task_scores
                 WHERE run_id=? AND tenant_id=?
                 ORDER BY task_id
                """,
                (run_id, tenant_id),
            ).fetchall()
        from agent_system_lab.models import AgentVariant, EvalMetrics

        return EvalRun(
            run_id=run_id,
            tenant_id=tenant_id,
            dataset_version=row["dataset_version"],
            variant=AgentVariant(row["variant"]),
            policy_version=row["policy_version"],
            metrics=EvalMetrics.model_validate(json.loads(row["metrics_json"])),
            scores=[
                EvalTaskScore.model_validate(json.loads(item["payload"]))
                for item in score_rows
            ],
            created_at=row["created_at"],
        )
