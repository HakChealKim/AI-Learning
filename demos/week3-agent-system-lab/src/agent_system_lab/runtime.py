from __future__ import annotations

from pathlib import Path

from agent_system_lab import POLICY_VERSION
from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.plan_runner import PlanRunner
from agent_system_lab.agent.plan_store import InMemoryPlanPersistence, PlanPersistence
from agent_system_lab.agent.planner import RuleTaskPlanner
from agent_system_lab.agent.planning_tree import PlanningTree
from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.intent.recognizer import RuleIntentRecognizer
from agent_system_lab.mcp.adapter import MockCrmAdapter
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.models import (
    IntentLabel,
    IntentResult,
    ToolErrorCode,
    ToolErrorPayload,
    UserTurnRequest,
    UserTurnResponse,
)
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
        plans: PlanPersistence | None = None,
    ) -> None:
        self.sessions = sessions
        self.plans = plans or InMemoryPlanPersistence()
        self.intent = RuleIntentRecognizer()
        self.registry = default_registry()
        self.selector = RuleToolSelector()
        self.planner = RuleTaskPlanner(self.selector)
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
        return self._execute_turn(
            session=session,
            intent=intent,
            req=req,
            plan=None,
        )

    def resume_plan(
        self,
        *,
        plan_id: str,
        tenant_id: str,
        user_id: str,
        task_id: str = "CRM-RESUME",
        fault_pack: str | None = None,
    ) -> UserTurnResponse:
        plan = self.plans.get(plan_id=plan_id, tenant_id=tenant_id)
        if plan is None:
            raise KeyError(f"plan not found: {plan_id}")
        session = self.sessions.restore(session_id=plan.session_id, tenant_id=tenant_id)
        intent = IntentResult(
            intent=IntentLabel(plan.intent),
            entities=dict(plan.entities),
            required_data=[],
            requires_tools=True,
        )
        req = UserTurnRequest(
            session_id=session.session_id,
            user_id=user_id,
            tenant_id=tenant_id,
            query="resume plan",
            task_id=task_id,
            fault_pack=fault_pack,
        )
        tree = PlanningTree(plan, self.plans)
        tree.resume(plan_id)
        return self._execute_turn(
            session=session,
            intent=intent,
            req=req,
            plan=tree.plan,
        )

    def _execute_turn(self, *, session, intent, req: UserTurnRequest, plan) -> UserTurnResponse:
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

        report = None
        tool_results = []
        error = None
        reason = "completed"
        finished_plan = plan

        if intent.intent in {IntentLabel.RAG_SEARCH, IntentLabel.SEO_ANALYSIS}:
            error = ToolErrorPayload(
                code=ToolErrorCode.NOT_IMPLEMENTED,
                message=f"{intent.intent.value} is reserved for a later phase",
                retryable=False,
            )
            reason = "not_implemented"
        elif intent.requires_tools and not intent.entities.get("customer_id"):
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="customer_id is required for CRM tool intents",
                retryable=False,
            )
            reason = "missing_customer_id"
        else:
            if finished_plan is None:
                finished_plan = self.planner.plan(intent, session)
                trace.emit(
                    event_type="PLAN",
                    status="success",
                    turn_index=turn_index,
                    args_summary={"plan_id": finished_plan.plan_id, "action": "created"},
                )
            else:
                trace.emit(
                    event_type="RESUME",
                    status="success",
                    turn_index=turn_index,
                    args_summary={"plan_id": finished_plan.plan_id},
                )
            adapter = MockCrmAdapter(fault_pack=req.fault_pack)
            executor = ToolExecutor(self.registry, adapter)
            tree = PlanningTree(finished_plan, self.plans)
            runner = PlanRunner(executor, self.selector, tree)
            report, tool_results, error, reason, finished_plan = runner.run(
                intent=intent,
                tenant_id=session.tenant_id,
                trace=trace,
                turn_index=turn_index,
            )

        status = "failed" if error else "success"
        if reason == "paused":
            status = "running"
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
                "plan_id": None if finished_plan is None else finished_plan.plan_id,
            },
            report=report,
            plan=None if finished_plan is None else finished_plan.model_dump(mode="json"),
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
            plan=finished_plan,
        )
        response_extra = {
            "events": [event.model_dump(mode="json") for event in trace.events],
            "rows": trace.rows,
        }
        object.__setattr__(response, "_trace_events", response_extra["events"])
        object.__setattr__(response, "_trace_rows", response_extra["rows"])
        return response
