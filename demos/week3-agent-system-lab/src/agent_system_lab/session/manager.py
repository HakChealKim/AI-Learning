from __future__ import annotations

import uuid

from agent_system_lab.models import (
    AnalysisReport,
    IntentResult,
    SessionMessage,
    SessionRecord,
    utc_now_iso,
)
from agent_system_lab.session.persistence import SessionPersistence


class SessionManager:
    def __init__(self, store: SessionPersistence) -> None:
        self.store = store

    def get_or_create(
        self, *, session_id: str | None, user_id: str, tenant_id: str
    ) -> SessionRecord:
        if session_id:
            existing = self.store.get(session_id=session_id, tenant_id=tenant_id)
            if existing is not None:
                return existing
        record = SessionRecord(
            session_id=session_id or f"SES-{uuid.uuid4().hex[:10].upper()}",
            user_id=user_id,
            tenant_id=tenant_id,
        )
        return self.store.create(record)

    def restore(self, *, session_id: str, tenant_id: str) -> SessionRecord:
        record = self.store.get(session_id=session_id, tenant_id=tenant_id)
        if record is None:
            raise KeyError(f"session not found: {session_id}")
        return record

    def append_turn_message(
        self,
        session: SessionRecord,
        *,
        role: str,
        content: str,
        intent: IntentResult | None = None,
        trace_id: str | None = None,
    ) -> SessionRecord:
        message = SessionMessage(
            message_id=f"MSG-{uuid.uuid4().hex[:10].upper()}",
            turn_index=len(session.conversation_history) + 1,
            role=role,  # type: ignore[arg-type]
            content=content,
            intent_snapshot=intent,
            trace_id=trace_id,
        )
        return self.store.append_message(
            session_id=session.session_id,
            tenant_id=session.tenant_id,
            message=message,
        )

    def update_after_turn(
        self,
        session: SessionRecord,
        *,
        intent: IntentResult,
        task: dict,
        report: AnalysisReport | None,
        plan: dict | None = None,
    ) -> SessionRecord:
        session.last_intent = intent
        session.current_task = task
        session.current_plan = plan
        if report is not None:
            session.session_summary = report.conclusion
        session.updated_at = utc_now_iso()
        return self.store.save(session, expected_version=session.version)
