"""SessionPersistence implementations. PostgreSQL is designed, not wired in Phase 1."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from agent_system_lab.models import SessionMessage, SessionRecord, utc_now_iso


class SessionConflictError(RuntimeError):
    pass


class SessionPersistence(Protocol):
    def create(self, record: SessionRecord) -> SessionRecord: ...
    def get(self, *, session_id: str, tenant_id: str) -> SessionRecord | None: ...
    def save(self, record: SessionRecord, *, expected_version: int) -> SessionRecord: ...
    def append_message(
        self, *, session_id: str, tenant_id: str, message: SessionMessage
    ) -> SessionRecord: ...


class InMemorySessionPersistence:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], SessionRecord] = {}

    def create(self, record: SessionRecord) -> SessionRecord:
        key = (record.session_id, record.tenant_id)
        if key in self._rows:
            raise SessionConflictError(f"session already exists: {record.session_id}")
        stored = record.model_copy(deep=True)
        self._rows[key] = stored
        return stored.model_copy(deep=True)

    def get(self, *, session_id: str, tenant_id: str) -> SessionRecord | None:
        row = self._rows.get((session_id, tenant_id))
        return None if row is None else row.model_copy(deep=True)

    def save(self, record: SessionRecord, *, expected_version: int) -> SessionRecord:
        key = (record.session_id, record.tenant_id)
        current = self._rows.get(key)
        if current is None:
            raise KeyError(record.session_id)
        if current.version != expected_version:
            raise SessionConflictError(
                f"version conflict: expected {expected_version}, got {current.version}"
            )
        stored = record.model_copy(deep=True)
        stored.version = expected_version + 1
        stored.updated_at = utc_now_iso()
        self._rows[key] = stored
        return stored.model_copy(deep=True)

    def append_message(
        self, *, session_id: str, tenant_id: str, message: SessionMessage
    ) -> SessionRecord:
        current = self.get(session_id=session_id, tenant_id=tenant_id)
        if current is None:
            raise KeyError(session_id)
        current.conversation_history.append(message)
        return self.save(current, expected_version=current.version)


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL,
    version INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (session_id, tenant_id)
);
CREATE TABLE IF NOT EXISTS session_messages (
    message_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    intent_snapshot TEXT,
    trace_id TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (session_id, tenant_id, turn_index)
);
"""


class SqliteSessionPersistence:
    """Phase 1 stand-in for the PostgreSQL schema in docs/03-database-design.md."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def create(self, record: SessionRecord) -> SessionRecord:
        payload = record.model_dump(mode="json")
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO sessions (
                        session_id, tenant_id, user_id, status, payload,
                        version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.session_id,
                        record.tenant_id,
                        record.user_id,
                        record.status,
                        json.dumps(payload, ensure_ascii=False),
                        record.version,
                        record.created_at,
                        record.updated_at,
                    ),
                )
                self._write_messages(conn, record)
        except sqlite3.IntegrityError as exc:
            raise SessionConflictError(str(exc)) from exc
        return record.model_copy(deep=True)

    def get(self, *, session_id: str, tenant_id: str) -> SessionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM sessions WHERE session_id=? AND tenant_id=?",
                (session_id, tenant_id),
            ).fetchone()
        if row is None:
            return None
        return SessionRecord.model_validate(json.loads(row["payload"]))

    def save(self, record: SessionRecord, *, expected_version: int) -> SessionRecord:
        stored = record.model_copy(deep=True)
        stored.version = expected_version + 1
        stored.updated_at = utc_now_iso()
        payload = stored.model_dump(mode="json")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE sessions
                   SET user_id=?, status=?, payload=?, version=?, updated_at=?
                 WHERE session_id=? AND tenant_id=? AND version=?
                """,
                (
                    stored.user_id,
                    stored.status,
                    json.dumps(payload, ensure_ascii=False),
                    stored.version,
                    stored.updated_at,
                    stored.session_id,
                    stored.tenant_id,
                    expected_version,
                ),
            )
            if cur.rowcount != 1:
                raise SessionConflictError(
                    f"version conflict or missing session: {record.session_id}"
                )
            conn.execute(
                "DELETE FROM session_messages WHERE session_id=? AND tenant_id=?",
                (stored.session_id, stored.tenant_id),
            )
            self._write_messages(conn, stored)
        return stored

    def append_message(
        self, *, session_id: str, tenant_id: str, message: SessionMessage
    ) -> SessionRecord:
        current = self.get(session_id=session_id, tenant_id=tenant_id)
        if current is None:
            raise KeyError(session_id)
        current.conversation_history.append(message)
        return self.save(current, expected_version=current.version)

    def _write_messages(self, conn: sqlite3.Connection, record: SessionRecord) -> None:
        for message in record.conversation_history:
            conn.execute(
                """
                INSERT INTO session_messages (
                    message_id, session_id, tenant_id, turn_index, role, content,
                    intent_snapshot, trace_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.message_id,
                    record.session_id,
                    record.tenant_id,
                    message.turn_index,
                    message.role,
                    message.content,
                    None
                    if message.intent_snapshot is None
                    else message.intent_snapshot.model_dump_json(),
                    message.trace_id,
                    message.created_at,
                ),
            )


class PostgresSessionPersistence:
    """Reserved for the confirmed PostgreSQL target. Not used in Phase 1."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def create(self, record: SessionRecord) -> SessionRecord:
        raise NotImplementedError("PostgreSQL persistence is designed but not wired in Phase 1")

    def get(self, *, session_id: str, tenant_id: str) -> SessionRecord | None:
        raise NotImplementedError("PostgreSQL persistence is designed but not wired in Phase 1")

    def save(self, record: SessionRecord, *, expected_version: int) -> SessionRecord:
        raise NotImplementedError("PostgreSQL persistence is designed but not wired in Phase 1")

    def append_message(
        self, *, session_id: str, tenant_id: str, message: SessionMessage
    ) -> SessionRecord:
        raise NotImplementedError("PostgreSQL persistence is designed but not wired in Phase 1")
