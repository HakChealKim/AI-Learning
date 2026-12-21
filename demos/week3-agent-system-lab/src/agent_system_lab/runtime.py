from __future__ import annotations

from pathlib import Path

from agent_system_lab import POLICY_VERSION
from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.orchestrator import CrmDemoOrchestrator
from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.intent.recognizer import RuleIntentRecognizer
from agent_system_lab.mcp.adapter import MockCrmAdapter
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.models import UserTurnRequest, UserTurnResponse
from agent_system_lab.observability.trace import TraceRecorder
from agent_system_lab.paths import TRACES_DIR
from agent_system_lab.session.manager import SessionManager


class AgentRuntime:
    def __init__(
        self,
        sessions: SessionManager,
        *,
        persist_trace: bool = True,
        traces_dir: Path | None = None,
    ) -> None:
        self.sessions = sessions
        self.intent = RuleIntentRecognizer()
        self.registry = default_registry()
        self.selector = RuleToolSelector()
        self.persist_trace = persist_trace
        self.traces_dir = traces_dir or TRACES_DIR

    def handle(self, req: UserTurnRequest) -> UserTurnResponse:
        session = self.sessions.get_or_create(
            session_id=req.session_id,
            user_id=req.user_id,
            tenant_id=req.tenant_id,
        )
        session = self.sessions.append_turn_message(
            session, role="user", content=req.query
        )
        intent = self.intent.recognize(query=req.query, session=session)
        trace = TraceRecorder()
        trace_id = trace.start(
            session_id=session.session_id,
            tenant_id=session.tenant_id,
            task_id=req.task_id,
            policy_version=POLICY_VERSION,
        )
        turn_index = len(session.conversation_history)
        trace.emit(
            event_type="SESSION_LOAD",
            status="success",
            turn_index=turn_index,
        )
        trace.emit(
            event_type="INTENT",
            status="success",
            turn_index=turn_index,
            args_summary=intent.model_dump(mode="json"),
        )

        adapter = MockCrmAdapter(fault_pack=req.fault_pack)
        executor = ToolExecutor(self.registry, adapter)
        orchestrator = CrmDemoOrchestrator(executor, self.selector)
        report, tool_results, error, reason = orchestrator.run(
            intent=intent,
            tenant_id=session.tenant_id,
            trace=trace,
            turn_index=turn_index,
        )
        status = "failed" if error else "success"
        if report is not None:
            trace.emit(
                event_type="FINAL_ANSWER",
                status=status,
                turn_index=turn_index,
                args_summary={"conclusion": report.conclusion},
            )
            trace.add_row(
                turn_index=turn_index,
                state=f"intent={intent.intent.value}",
                action="final_answer",
                tool_name=None,
                arguments=None,
                observation=report.model_dump(mode="json"),
                termination_reason=reason,
            )
        elif error is not None:
            trace.add_row(
                turn_index=turn_index,
                state=f"intent={intent.intent.value}",
                action="error",
                tool_name=None,
                arguments=None,
                observation=error.model_dump(mode="json"),
                termination_reason=reason,
            )
        trace.emit(
            event_type="TASK_END",
            status=status,
            turn_index=turn_index,
            error_type=None if error is None else error.code.value,
            error_message=None if error is None else error.message,
        )
        trace.finish(status=status, termination_reason=reason)

        if self.persist_trace:
            trace.export_jsonl(self.traces_dir / f"{trace_id}.jsonl")
            trace.export_events(self.traces_dir / f"{trace_id}.events.jsonl")

        session = self.sessions.update_after_turn(
            session,
            intent=intent,
            task={
                "intent": intent.intent.value,
                "customer_id": intent.entities.get("customer_id"),
                "trace_id": trace_id,
            },
            report=report,
        )
        assistant = (
            report.conclusion
            if report is not None
            else (error.message if error is not None else "")
        )
        self.sessions.append_turn_message(
            session,
            role="assistant",
            content=assistant,
            intent=intent,
            trace_id=trace_id,
        )
        response = UserTurnResponse(
            session_id=session.session_id,
            trace_id=trace_id,
            intent=intent,
            report=report,
            tool_results=tool_results,
            error=error,
            policy_version=POLICY_VERSION,
            termination_reason=reason,
        )
        response_extra = {
            "events": [event.model_dump(mode="json") for event in trace.events],
            "rows": trace.rows,
        }
        # attach via model extra is not defined; CLI reads traces from disk / return object
        object.__setattr__(response, "_trace_events", response_extra["events"])
        object.__setattr__(response, "_trace_rows", response_extra["rows"])
        return response
