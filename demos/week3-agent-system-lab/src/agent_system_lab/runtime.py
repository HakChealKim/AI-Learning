from __future__ import annotations

import uuid
from collections.abc import Callable
from pathlib import Path

from agent_system_lab import POLICY_VERSION
from agent_system_lab.agent.context import RuleContextManager
from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.observation import RuleObservationProcessor, to_raw_record
from agent_system_lab.agent.orchestrator import CrmDemoOrchestrator
from agent_system_lab.agent.plan_runner import PlanRunner
from agent_system_lab.agent.plan_store import InMemoryPlanPersistence, PlanPersistence
from agent_system_lab.agent.planner import RuleTaskPlanner
from agent_system_lab.agent.planning_tree import PlanningTree
from agent_system_lab.agent.recovery import FailureRecovery, RuleFailureRecovery
from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.agent.verifier import (
    RuleSelfVerifier,
    SelfVerifier,
    apply_conflict_disclosure,
    raw_results_from_store,
    skipped_verification,
)
from agent_system_lab.intent.recognizer import RuleIntentRecognizer
from agent_system_lab.mcp.adapter import CompositeAdapter
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.memory.store import (
    InMemoryMemoryStore,
    MemoryStore,
    memory_reference_for,
    new_memory_id,
)
from agent_system_lab.models import (
    AnalysisReport,
    ContextBundle,
    IntentLabel,
    IntentResult,
    MemoryItem,
    Observation,
    PlanNode,
    RecoveryAction,
    TaskContext,
    TaskStatus,
    TokenBudget,
    ToolErrorCode,
    ToolErrorPayload,
    ToolResult,
    UserTurnRequest,
    UserTurnResponse,
    VerificationResult,
)
from agent_system_lab.observability.trace import TraceRecorder
from agent_system_lab.paths import TRACES_DIR
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.storage.raw_results import InMemoryRawResultStore, RawResultStore
from agent_system_lab.storage.verification import (
    InMemoryVerificationStore,
    VerificationStore,
)

ReportMutator = Callable[[AnalysisReport, list[ToolResult]], AnalysisReport]


class AgentRuntime:
    def __init__(
        self,
        sessions: SessionManager,
        *,
        persist_trace: bool = True,
        traces_dir: Path | None = None,
        plans: PlanPersistence | None = None,
        raw_results: RawResultStore | None = None,
        memory: MemoryStore | None = None,
        budget: TokenBudget | None = None,
        verifications: VerificationStore | None = None,
        verifier: SelfVerifier | None = None,
        recovery: FailureRecovery | None = None,
        report_mutator: ReportMutator | None = None,
        max_replans: int = 1,
        enable_planning: bool = True,
        enable_verifier_gate: bool = True,
        enable_recovery: bool = True,
    ) -> None:
        self.sessions = sessions
        self.plans = plans or InMemoryPlanPersistence()
        self.raw_results = raw_results or InMemoryRawResultStore()
        self.memory = memory or InMemoryMemoryStore()
        self.verifications = verifications or InMemoryVerificationStore()
        self.budget = budget or TokenBudget()
        self.intent = RuleIntentRecognizer()
        self.registry = default_registry()
        self.selector = RuleToolSelector()
        self.planner = RuleTaskPlanner(self.selector)
        self.processor = RuleObservationProcessor()
        self.context_manager = RuleContextManager(self.memory)
        self.verifier = verifier or RuleSelfVerifier()
        self.recovery = recovery or RuleFailureRecovery()
        self.report_mutator = report_mutator
        self.max_replans = max_replans
        self.enable_planning = enable_planning
        self.enable_verifier_gate = enable_verifier_gate
        self.enable_recovery = enable_recovery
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

    def build_context(
        self,
        *,
        session_id: str,
        tenant_id: str,
        intent: IntentResult | None = None,
        observations: list[Observation] | None = None,
        plan_id: str | None = None,
    ) -> ContextBundle:
        session = self.sessions.restore(session_id=session_id, tenant_id=tenant_id)
        resolved_intent = intent or session.last_intent
        task = TaskContext(
            intent="" if resolved_intent is None else resolved_intent.intent.value,
            entities={} if resolved_intent is None else dict(resolved_intent.entities),
            plan_id=plan_id
            if plan_id is not None
            else None
            if session.current_plan is None
            else session.current_plan.get("plan_id"),
            observations=list(observations or []),
        )
        return self.context_manager.build(session, task, self.budget)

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
        tool_results: list[ToolResult] = []
        observations: list[Observation] = []
        error = None
        reason = "completed"
        finished_plan = plan
        verification: VerificationResult | None = None
        recovery_action: RecoveryAction | None = None
        tree: PlanningTree | None = None
        runner: PlanRunner | None = None

        ragseo = intent.intent in {IntentLabel.RAG_SEARCH, IntentLabel.SEO_ANALYSIS}
        crm_needs_customer = intent.requires_tools and not ragseo
        if crm_needs_customer and not intent.entities.get("customer_id"):
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="customer_id is required for CRM tool intents",
                retryable=False,
            )
            reason = "missing_customer_id"
        elif intent.intent == IntentLabel.RAG_SEARCH and not intent.entities.get("query_text"):
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="query_text is required for RAG_SEARCH",
                retryable=False,
                field="query_text",
            )
            reason = "missing_query_text"
        elif (
            intent.intent == IntentLabel.SEO_ANALYSIS
            and intent.entities.get("seo_mode") == "keyword"
            and not intent.entities.get("keyword")
            and not intent.entities.get("keyword_id")
        ):
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="keyword is required for SEO keyword research",
                retryable=False,
                field="keyword",
            )
            reason = "missing_keyword"
        else:
            adapter = CompositeAdapter(fault_pack=req.fault_pack)
            executor = ToolExecutor(self.registry, adapter)
            if self.enable_planning or ragseo:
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
                tree = PlanningTree(finished_plan, self.plans)
                runner = PlanRunner(
                    executor,
                    self.selector,
                    tree,
                    raw_results=self.raw_results,
                    processor=self.processor,
                )
                report, tool_results, error, reason, finished_plan = runner.run(
                    intent=intent,
                    tenant_id=session.tenant_id,
                    trace=trace,
                    turn_index=turn_index,
                )
                observations = list(runner.observations)
            else:
                finished_plan = None
                orchestrator = CrmDemoOrchestrator(executor, self.selector)
                report, tool_results, error, reason = orchestrator.run(
                    intent=intent,
                    tenant_id=session.tenant_id,
                    trace=trace,
                    turn_index=turn_index,
                )
                observations = []
                for result in tool_results:
                    record = to_raw_record(
                        result, trace_id=trace_id, tenant_id=session.tenant_id
                    )
                    self.raw_results.put(record)
                    observation = self.processor.process(result)
                    observations.append(observation)
                    trace.emit(
                        event_type="OBSERVE",
                        status="success" if result.success else "failed",
                        turn_index=turn_index,
                        tool_name=result.tool,
                        args_summary={
                            "raw_result_id": observation.raw_result_id,
                            "record_ids": observation.record_ids,
                            "empty_result": observation.empty_result,
                        },
                        evidence_id=observation.raw_result_id,
                        error_type=observation.error_code,
                        error_message=observation.error_message,
                    )

        context = self._assemble_context(
            session=session,
            intent=intent,
            finished_plan=finished_plan,
            observations=observations,
            trace=trace,
            turn_index=turn_index,
        )

        if report is None or not self.enable_verifier_gate:
            verification = skipped_verification(
                trace_id=trace_id, tenant_id=session.tenant_id
            )
            if report is not None and not self.enable_verifier_gate:
                verification.notes = ["verifier_gate_disabled"]
            self.verifications.put(verification)
            trace.emit(
                event_type="VERIFY",
                status="skipped",
                turn_index=turn_index,
                args_summary={
                    "verification_id": verification.verification_id,
                    "skipped": True,
                    "gate_enabled": self.enable_verifier_gate,
                },
            )
        else:
            replan_count = 0
            while True:
                if self.report_mutator is not None:
                    report = self.report_mutator(report, tool_results)
                if not report.query_failed:
                    report = apply_conflict_disclosure(report, tool_results)
                raw_results = raw_results_from_store(
                    self.raw_results,
                    tool_results,
                    tenant_id=session.tenant_id,
                )
                verification = self.verifier.verify(
                    report,
                    raw_results,
                    trace_id=trace_id,
                    tenant_id=session.tenant_id,
                    error_code=None if error is None else error.code.value,
                )
                self.verifications.put(verification)
                trace.emit(
                    event_type="VERIFY",
                    status="success" if verification.passed else "failed",
                    turn_index=turn_index,
                    args_summary={
                        "verification_id": verification.verification_id,
                        "passed": verification.passed,
                        "evidence_coverage": verification.evidence_coverage,
                        "unsupported_claims": verification.unsupported_claims,
                    },
                )
                if verification.passed and error is None:
                    if report.empty_result:
                        recovery_action = RecoveryAction(
                            kind="disclose_empty",
                            reason="empty result is not a query failure",
                            retryable=False,
                        )
                    elif verification.conflicts:
                        recovery_action = RecoveryAction(
                            kind="disclose_conflict",
                            reason="conflict disclosed and confidence lowered",
                            retryable=False,
                        )
                    else:
                        recovery_action = None
                    if recovery_action is not None:
                        trace.emit(
                            event_type="RECOVER",
                            status="success",
                            turn_index=turn_index,
                            args_summary={
                                "kind": recovery_action.kind,
                                "reason": recovery_action.reason,
                                "replan_count": replan_count,
                            },
                        )
                    break

                if not self.enable_recovery:
                    if not verification.passed:
                        error = ToolErrorPayload(
                            code=ToolErrorCode.VERIFICATION_FAILED,
                            message="report failed self-verification; recovery disabled",
                            retryable=False,
                        )
                        reason = "verification_failed"
                    break

                if error is not None:
                    recover_code = error.code
                elif not verification.passed:
                    recover_code = ToolErrorCode.VERIFICATION_FAILED
                else:
                    recover_code = None
                recovery_action = self.recovery.decide(
                    error_code=recover_code,
                    verification=verification,
                    tool_results=tool_results,
                    intent=intent,
                    replan_count=replan_count,
                    max_replans=self.max_replans,
                )
                trace.emit(
                    event_type="RECOVER",
                    status="success",
                    turn_index=turn_index,
                    args_summary={
                        "kind": recovery_action.kind,
                        "reason": recovery_action.reason,
                        "replan_count": replan_count,
                    },
                    error_type=None if error is None else error.code.value,
                    error_message=recovery_action.reason,
                )
                if (
                    recovery_action.kind == "replan"
                    and replan_count < self.max_replans
                    and tree is not None
                    and runner is not None
                ):
                    replan_count += 1
                    self._replan_missing_tools(tree, intent, tool_results)
                    report, tool_results, error, reason, finished_plan = runner.run(
                        intent=intent,
                        tenant_id=session.tenant_id,
                        trace=trace,
                        turn_index=turn_index,
                    )
                    observations = list(runner.observations)
                    context = self._assemble_context(
                        session=session,
                        intent=intent,
                        finished_plan=finished_plan,
                        observations=observations,
                        trace=trace,
                        turn_index=turn_index,
                    )
                    if report is None:
                        break
                    continue

                if not verification.passed:
                    error = ToolErrorPayload(
                        code=ToolErrorCode.VERIFICATION_FAILED,
                        message="report failed self-verification; unverified conclusion is not returned as success",
                        retryable=False,
                    )
                    reason = "verification_failed"
                break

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

        memory_reference = memory_reference_for(
            tenant_id=session.tenant_id, user_id=session.user_id
        )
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
            memory_reference=memory_reference,
        )
        self._write_memory(
            session=session,
            intent=intent,
            report=report,
            tool_results=tool_results,
            observations=observations,
            trace_id=trace_id,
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
            observations=observations,
            context=context,
            memory_reference=memory_reference,
            verification=verification,
            recovery=recovery_action,
        )
        response_extra = {
            "events": [event.model_dump(mode="json") for event in trace.events],
            "rows": trace.rows,
        }
        object.__setattr__(response, "_trace_events", response_extra["events"])
        object.__setattr__(response, "_trace_rows", response_extra["rows"])
        return response

    def _write_memory(
        self,
        *,
        session,
        intent: IntentResult,
        report: AnalysisReport | None,
        tool_results: list[ToolResult],
        observations: list[Observation],
        trace_id: str,
    ) -> None:
        customer_id = intent.entities.get("customer_id")
        if customer_id:
            self.memory.put(
                MemoryItem(
                    memory_id=new_memory_id(),
                    tenant_id=session.tenant_id,
                    user_id=session.user_id,
                    kind="customer_focus",
                    content={"customer_id": customer_id},
                    source_trace_id=trace_id,
                )
            )
        if report is not None and not report.query_failed:
            record_ids = [
                record_id
                for item in report.evidence
                for record_id in item.record_ids
            ]
            self.memory.put(
                MemoryItem(
                    memory_id=new_memory_id(),
                    tenant_id=session.tenant_id,
                    user_id=session.user_id,
                    kind="last_report",
                    content={
                        "conclusion": report.conclusion,
                        "record_ids": record_ids,
                        "intent": intent.intent.value,
                    },
                    source_trace_id=trace_id,
                )
            )
        profile = next(
            (
                item
                for item in tool_results
                if item.tool == "customer.get_profile" and item.success
            ),
            None,
        )
        if (
            profile is not None
            and isinstance(profile.data, dict)
            and profile.data.get("status") == "inactive"
        ):
            self.memory.put(
                MemoryItem(
                    memory_id=new_memory_id(),
                    tenant_id=session.tenant_id,
                    user_id=session.user_id,
                    kind="inactive_stop",
                    content={
                        "customer_id": profile.data.get("customer_id") or customer_id,
                        "status": "inactive",
                    },
                    source_trace_id=trace_id,
                )
            )
        del observations

    def _assemble_context(
        self,
        *,
        session,
        intent: IntentResult,
        finished_plan,
        observations: list[Observation],
        trace: TraceRecorder,
        turn_index: int,
    ) -> ContextBundle:
        context = self.context_manager.build(
            session,
            TaskContext(
                intent=intent.intent.value,
                entities=dict(intent.entities),
                plan_id=None if finished_plan is None else finished_plan.plan_id,
                observations=observations,
            ),
            self.budget,
        )
        trace.emit(
            event_type="CONTEXT",
            status="truncated" if context.over_budget else "success",
            turn_index=turn_index,
            args_summary={
                "estimated_tokens": context.estimated_tokens,
                "compressed": context.compressed,
                "over_budget": context.over_budget,
                "raw_result_ids": context.raw_result_ids,
                "record_ids": context.record_ids,
            },
        )
        return context

    def _replan_missing_tools(
        self,
        tree: PlanningTree,
        intent: IntentResult,
        tool_results: list[ToolResult],
    ) -> None:
        inactive = any(
            item.tool == "customer.get_profile"
            and item.success
            and isinstance(item.data, dict)
            and item.data.get("status") == "inactive"
            for item in tool_results
        )
        if inactive:
            return
        called = {item.tool for item in tool_results if item.success}
        planned = dict(self.selector.planned_calls(intent))
        profile_node = next(
            (
                node
                for node in tree.plan.nodes
                if node.tool_name == "customer.get_profile"
                and node.status == TaskStatus.COMPLETED
            ),
            None,
        )
        children: list[PlanNode] = []
        for tool_name, arguments in planned.items():
            if tool_name in called:
                continue
            existing = [
                node
                for node in tree.plan.nodes
                if node.tool_name == tool_name
            ]
            failed = next(
                (node for node in existing if node.status == TaskStatus.FAILED),
                None,
            )
            if failed is not None:
                tree.replan(failed.plan_id, "verification failed; retry missing tool")
                continue
            if any(node.status == TaskStatus.PENDING for node in existing):
                continue
            dependencies = []
            if profile_node is not None and tool_name != "customer.get_profile":
                dependencies.append(profile_node.plan_id)
            children.append(
                PlanNode(
                    plan_id=f"PLN-{uuid.uuid4().hex[:10].upper()}",
                    parent_plan_id=tree.plan.plan_id,
                    intent=intent.intent.value,
                    description=f"replan: {tool_name}",
                    status=TaskStatus.PENDING,
                    dependencies=dependencies,
                    tool_name=tool_name,
                    arguments=dict(arguments),
                    node_kind="task",
                )
            )
        if children:
            tree.branch(tree.plan.plan_id, children)
