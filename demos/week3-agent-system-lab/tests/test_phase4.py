from __future__ import annotations

from pathlib import Path

from agent_system_lab.agent.planner import RuleTaskPlanner
from agent_system_lab.agent.recovery import RuleFailureRecovery
from agent_system_lab.agent.verifier import (
    RuleSelfVerifier,
    apply_conflict_disclosure,
)
from agent_system_lab.models import (
    AnalysisReport,
    EvidenceItem,
    IntentResult,
    Plan,
    SessionRecord,
    TaskStatus,
    ToolErrorCode,
    ToolResult,
    UserTurnRequest,
)
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import SqliteSessionPersistence
from agent_system_lab.storage.raw_results import SqliteRawResultStore
from agent_system_lab.storage.verification import SqliteVerificationStore
from agent_system_lab.agent.plan_store import SqlitePlanPersistence
from agent_system_lab.memory.store import SqliteMemoryStore


COMPREHENSIVE = "请综合分析客户 CUST-001 的档案、订单和商机"


def _sqlite_runtime(tmp_path: Path) -> AgentRuntime:
    db = tmp_path / "phase4.sqlite"
    return AgentRuntime(
        SessionManager(SqliteSessionPersistence(db)),
        persist_trace=True,
        traces_dir=tmp_path / "traces",
        plans=SqlitePlanPersistence(db),
        raw_results=SqliteRawResultStore(db),
        memory=SqliteMemoryStore(db),
        verifications=SqliteVerificationStore(db),
    )


def _success_turn(runtime: AgentRuntime):
    return runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query=COMPREHENSIVE,
            task_id="E017",
        )
    )


def test_cust001_verifier_passes_with_order_and_opp_ids(
    memory_runtime: AgentRuntime,
) -> None:
    response = _success_turn(memory_runtime)
    assert response.error is None
    assert response.verification is not None
    assert response.verification.passed is True
    assert response.verification.skipped is False
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert any(rid.startswith("ORD-") for rid in record_ids)
    assert any(rid.startswith("OPP-") for rid in record_ids)
    events = {event["event_type"] for event in getattr(response, "_trace_events")}
    assert "VERIFY" in events


def test_missing_order_record_ids_fail_verifier(memory_runtime: AgentRuntime) -> None:
    response = _success_turn(memory_runtime)
    assert response.report is not None
    report = response.report.model_copy(deep=True)
    for item in report.evidence:
        if item.source_tool == "order.list":
            item.record_ids = []
    result = RuleSelfVerifier().verify(
        report,
        response.tool_results,
        trace_id=response.trace_id,
        tenant_id="t1",
    )
    assert result.passed is False
    assert any("missing_record_ids" in claim for claim in result.unsupported_claims)


def test_order_claim_without_calling_order_list(memory_runtime: AgentRuntime) -> None:
    response = _success_turn(memory_runtime)
    report = AnalysisReport(
        conclusion="CUST-001 在查询窗内有 2 笔订单。",
        evidence=[
            EvidenceItem(
                claim="CUST-001 在查询窗内有 2 笔订单，金额合计 16500。",
                source_tool="order.list",
                record_ids=["ORD-1001", "ORD-1002"],
            )
        ],
        confidence=1.0,
    )
    profile_only = [
        item for item in response.tool_results if item.tool == "customer.get_profile"
    ]
    result = RuleSelfVerifier().verify(
        report,
        profile_only,
        trace_id="TRACE-UNIT",
        tenant_id="t1",
    )
    assert result.passed is False
    assert any("source_tool_not_called" in claim for claim in result.unsupported_claims)


def test_unknown_record_id_fails_verifier(memory_runtime: AgentRuntime) -> None:
    response = _success_turn(memory_runtime)
    report = response.report.model_copy(deep=True)
    for item in report.evidence:
        if item.source_tool == "order.list":
            item.record_ids = ["ORD-DOES-NOT-EXIST"]
    result = RuleSelfVerifier().verify(
        report,
        response.tool_results,
        trace_id=response.trace_id,
        tenant_id="t1",
    )
    assert result.passed is False
    assert any("record_id_not_in_observation" in claim for claim in result.unsupported_claims)


def test_empty_orders_are_not_query_failed(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查询客户 CUST-001 的订单 2026-09-01 到 2026-09-02",
        )
    )
    assert response.error is None
    assert response.report is not None
    assert response.report.empty_result is True
    assert response.report.query_failed is False
    assert response.verification is not None
    assert response.verification.passed is True
    assert response.verification.empty_vs_failure == "empty_result"
    assert response.recovery is not None
    assert response.recovery.kind == "disclose_empty"


def test_query_failed_report_with_evidence_fails_verifier() -> None:
    report = AnalysisReport(
        conclusion="查询失败但仍给出订单结论。",
        evidence=[
            EvidenceItem(
                claim="CUST-001 在查询窗内有 2 笔订单，金额合计 16500。",
                source_tool="order.list",
                record_ids=["ORD-1001"],
            )
        ],
        query_failed=True,
        confidence=0.0,
    )
    result = RuleSelfVerifier().verify(
        report,
        [],
        trace_id="TRACE-FAIL",
        tenant_id="t1",
        error_code="PERMISSION_DENIED",
    )
    assert result.passed is False
    assert "claims_present_after_query_failure" in result.unsupported_claims


def test_conflict_requires_disclosure_and_lower_confidence() -> None:
    orders = ToolResult(
        success=True,
        tool="order.list",
        data={
            "items": [
                {"order_id": "ORD-9001", "amount": 80000},
            ],
            "total": 1,
        },
        record_count=1,
    )
    opps = ToolResult(
        success=True,
        tool="opportunity.list",
        data={
            "items": [
                {
                    "opportunity_id": "OPP-9001",
                    "amount": 50000,
                    "status": "open",
                }
            ],
            "total": 1,
        },
        record_count=1,
    )
    undisclosed = AnalysisReport(
        conclusion="订单与商机都已查到。",
        evidence=[
            EvidenceItem(
                claim="CUST-001 在查询窗内有 1 笔订单，金额合计 80000。",
                source_tool="order.list",
                record_ids=["ORD-9001"],
            ),
            EvidenceItem(
                claim="CUST-001 有 1 条匹配商机。",
                source_tool="opportunity.list",
                record_ids=["OPP-9001"],
            ),
        ],
        uncertainties=["冲突：order.list 订单总额 80000 高于 opportunity.list 开放商机金额 50000"],
        confidence=1.0,
    )
    failed = RuleSelfVerifier().verify(
        undisclosed,
        [orders, opps],
        trace_id="TRACE-CONFLICT",
        tenant_id="t1",
    )
    assert failed.passed is False
    assert "conflict_not_downgraded" in failed.notes

    disclosed = apply_conflict_disclosure(
        undisclosed.model_copy(update={"uncertainties": [], "confidence": 1.0}),
        [orders, opps],
    )
    assert disclosed.confidence <= 0.4
    assert any(note.startswith("冲突") for note in disclosed.uncertainties)
    passed = RuleSelfVerifier().verify(
        disclosed,
        [orders, opps],
        trace_id="TRACE-CONFLICT",
        tenant_id="t1",
    )
    assert passed.passed is True
    assert passed.conflicts


def test_timeout_once_retries_in_executor_without_recovery_storm(
    memory_runtime: AgentRuntime,
) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查询客户 CUST-001 的订单",
            fault_pack="order_timeout_once",
        )
    )
    assert response.error is None
    assert response.verification is not None
    assert response.verification.passed is True
    order = next(item for item in response.tool_results if item.tool == "order.list")
    assert order.success is True
    assert order.attempts > 1
    events = getattr(response, "_trace_events")
    retries = [event for event in events if event["event_type"] == "RETRY"]
    recovers = [event for event in events if event["event_type"] == "RECOVER"]
    assert retries
    assert recovers == []
    assert response.recovery is None


def test_permission_denied_terminates_without_order_evidence(
    memory_runtime: AgentRuntime,
) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查询客户 CUST-001 的订单",
            fault_pack="order_permission",
        )
    )
    assert response.error is not None
    assert response.error.code == ToolErrorCode.PERMISSION_DENIED
    assert response.recovery is not None
    assert response.recovery.kind == "terminate"
    assert response.report is not None
    assert response.report.query_failed is True
    assert all(item.source_tool != "order.list" for item in response.report.evidence)
    events = {event["event_type"] for event in getattr(response, "_trace_events")}
    assert "VERIFY" in events
    assert "RECOVER" in events


def test_bad_date_terminates_without_rewriting_window(
    memory_runtime: AgentRuntime,
) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01",
            task_id="E031",
        )
    )
    assert response.error is not None
    assert response.error.code == ToolErrorCode.INVALID_ARGUMENT
    assert response.recovery is not None
    assert response.recovery.kind == "terminate"
    order = next(node for node in response.plan.nodes if node.tool_name == "order.list")
    assert order.arguments["start_date"] == "2026-12-01"
    assert order.arguments["end_date"] == "2026-09-01"


def test_inactive_customer_verifier_does_not_require_orders(
    memory_runtime: AgentRuntime,
) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-003 的档案、订单和商机",
        )
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["customer.get_profile"]
    statuses = {
        node.tool_name: node.status
        for node in response.plan.nodes
        if node.tool_name
    }
    assert statuses["order.list"] == TaskStatus.SKIPPED
    assert response.verification is not None
    assert response.verification.passed is True


def test_verification_store_is_tenant_isolated(tmp_path: Path) -> None:
    runtime = _sqlite_runtime(tmp_path)
    response = runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="tenant-a",
            query=COMPREHENSIVE,
        )
    )
    assert response.verification is not None
    store = SqliteVerificationStore(tmp_path / "phase4.sqlite")
    assert (
        store.get(
            verification_id=response.verification.verification_id,
            tenant_id="tenant-a",
        )
        is not None
    )
    assert (
        store.get(
            verification_id=response.verification.verification_id,
            tenant_id="tenant-b",
        )
        is None
    )


def test_rag_skips_crm_verification(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请做一次 RAG 文档搜索",
        )
    )
    assert response.error is not None
    assert response.error.code == ToolErrorCode.NOT_IMPLEMENTED
    assert response.verification is not None
    assert response.verification.skipped is True
    events = getattr(response, "_trace_events")
    verify = [event for event in events if event["event_type"] == "VERIFY"]
    assert verify
    assert verify[0]["status"] == "skipped"


class _AlwaysFailVerifier(RuleSelfVerifier):
    def verify(self, report, raw_results, *, trace_id, tenant_id, error_code=None):
        result = super().verify(
            report,
            raw_results,
            trace_id=trace_id,
            tenant_id=tenant_id,
            error_code=error_code,
        )
        return result.model_copy(
            update={"passed": False, "unsupported_claims": ["forced_failure"]}
        )


class _ReplanOnVerifyFail(RuleFailureRecovery):
    def decide(
        self,
        *,
        error_code,
        verification,
        tool_results,
        intent,
        replan_count,
        max_replans=1,
    ):
        if verification is not None and not verification.passed:
            from agent_system_lab.models import RecoveryAction

            if replan_count < max_replans:
                return RecoveryAction(
                    kind="replan",
                    reason="forced verification failure",
                    retryable=True,
                )
            return RecoveryAction(
                kind="terminate",
                reason="replan limit reached",
                retryable=False,
            )
        return super().decide(
            error_code=error_code,
            verification=verification,
            tool_results=tool_results,
            intent=intent,
            replan_count=replan_count,
            max_replans=max_replans,
        )


def test_replan_limit_is_one_per_turn(memory_runtime: AgentRuntime) -> None:
    memory_runtime.verifier = _AlwaysFailVerifier()
    memory_runtime.recovery = _ReplanOnVerifyFail()
    response = _success_turn(memory_runtime)
    events = getattr(response, "_trace_events")
    verifies = [event for event in events if event["event_type"] == "VERIFY"]
    replans = [
        event
        for event in events
        if event["event_type"] == "RECOVER" and event["args_summary"]["kind"] == "replan"
    ]
    assert len(verifies) == 2
    assert len(replans) == 1
    assert response.error is not None
    assert response.error.code == ToolErrorCode.VERIFICATION_FAILED
    assert response.recovery is not None
    assert response.recovery.kind == "terminate"


class _OmitOrdersPlanner(RuleTaskPlanner):
    def plan(self, intent: IntentResult, session: SessionRecord) -> Plan:
        plan = super().plan(intent, session)
        plan.nodes = [node for node in plan.nodes if node.tool_name != "order.list"]
        return plan


def _inject_order_claim_if_missing(report: AnalysisReport, results: list[ToolResult]):
    if any(item.tool == "order.list" and item.success for item in results):
        return report
    mutated = report.model_copy(deep=True)
    mutated.conclusion = mutated.conclusion + " 有 2 笔订单。"
    return mutated


def test_verification_failure_replans_missing_order_tool(
    memory_runtime: AgentRuntime,
) -> None:
    memory_runtime.planner = _OmitOrdersPlanner(memory_runtime.selector)
    memory_runtime.report_mutator = _inject_order_claim_if_missing
    response = _success_turn(memory_runtime)
    assert response.error is None
    assert any(item.tool == "order.list" for item in response.tool_results)
    assert response.verification is not None
    assert response.verification.passed is True
    events = getattr(response, "_trace_events")
    assert any(
        event["event_type"] == "RECOVER" and event["args_summary"]["kind"] == "replan"
        for event in events
    )


def test_rate_limit_terminates() -> None:
    action = RuleFailureRecovery().decide(
        error_code=ToolErrorCode.RATE_LIMIT,
        verification=None,
        tool_results=[],
        intent=IntentResult(intent="CUSTOMER_PURCHASE"),
        replan_count=0,
    )
    assert action.kind == "terminate"
    assert action.retryable is False
