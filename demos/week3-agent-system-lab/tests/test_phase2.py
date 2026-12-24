from __future__ import annotations

from pathlib import Path

from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.plan_runner import PlanRunner
from agent_system_lab.agent.plan_store import SqlitePlanPersistence
from agent_system_lab.agent.planner import RuleTaskPlanner
from agent_system_lab.agent.planning_tree import PlanningTree
from agent_system_lab.agent.state_machine import (
    DirectStatusWriteRejected,
    IllegalPlanTransition,
    transition,
)
from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.mcp.adapter import MockCrmAdapter
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.models import PlanNode, TaskStatus, ToolErrorCode, UserTurnRequest
from agent_system_lab.observability.trace import TraceRecorder
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import SqliteSessionPersistence


def _comprehensive_plan(runtime: AgentRuntime, tenant_id: str = "t1"):
    session = runtime.sessions.get_or_create(
        session_id="SES-PLAN", user_id="u1", tenant_id=tenant_id
    )
    intent = runtime.intent.recognize(
        query="请综合分析客户 CUST-001 的档案、订单和商机",
        session=session,
    )
    return session, intent, runtime.planner.plan(intent, session)


def test_planner_records_dependencies_and_parallelism(memory_runtime: AgentRuntime) -> None:
    _session, _intent, plan = _comprehensive_plan(memory_runtime)
    tasks = [node for node in plan.nodes if node.node_kind == "task"]
    by_tool = {node.tool_name: node for node in tasks}
    assert set(by_tool) == {
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    }
    profile_id = by_tool["customer.get_profile"].plan_id
    assert by_tool["customer.get_profile"].dependencies == []
    assert by_tool["order.list"].dependencies == [profile_id]
    assert by_tool["opportunity.list"].dependencies == [profile_id]
    assert by_tool["order.list"].parallel_group == "after_profile"
    assert by_tool["opportunity.list"].parallel_group == "after_profile"
    assert by_tool["order.list"].dependencies != [by_tool["opportunity.list"].plan_id]


def test_state_machine_rejects_illegal_and_direct_writes(memory_runtime: AgentRuntime) -> None:
    _session, _intent, plan = _comprehensive_plan(memory_runtime)
    node = plan.nodes[1]
    try:
        transition(node, TaskStatus.COMPLETED)
        raise AssertionError("expected illegal transition")
    except IllegalPlanTransition:
        pass
    tree = PlanningTree(plan, memory_runtime.plans)
    try:
        tree.set_status_from_model(node.plan_id, TaskStatus.COMPLETED)
        raise AssertionError("expected direct write rejection")
    except DirectStatusWriteRejected:
        pass
    assert tree.node(node.plan_id).status == TaskStatus.PENDING


def test_tree_branch_prune_complete_and_replan(memory_runtime: AgentRuntime) -> None:
    _session, _intent, plan = _comprehensive_plan(memory_runtime)
    tree = PlanningTree(plan, memory_runtime.plans)
    tree.persist()
    root = plan.plan_id
    child = PlanNode(
        plan_id="PLN-BRANCH01",
        parent_plan_id=root,
        intent=plan.intent,
        description="branched check",
        status=TaskStatus.PENDING,
    )
    tree.branch(root, [child])
    assert tree.node("PLN-BRANCH01").parent_plan_id == root

    tree.prune("PLN-BRANCH01", "not needed")
    assert tree.node("PLN-BRANCH01").status == TaskStatus.SKIPPED
    assert tree.node("PLN-BRANCH01").failure_reason == "not needed"

    task = next(node for node in tree.plan.nodes if node.tool_name == "customer.get_profile")
    tree.start(task.plan_id)
    tree.complete(task.plan_id, {"ok": True})
    assert tree.node(task.plan_id).status == TaskStatus.COMPLETED

    order = next(node for node in tree.plan.nodes if node.tool_name == "order.list")
    tree.start(order.plan_id)
    tree.fail(order.plan_id, "simulated failure")
    replanned = tree.replan(order.plan_id, "retry with same arguments")
    assert tree.node(order.plan_id).status == TaskStatus.FAILED
    replacement = replanned.nodes[-1]
    assert replacement.status == TaskStatus.PENDING
    assert replacement.tool_name == "order.list"
    assert replacement.plan_id != order.plan_id


def test_plan_persists_and_resumes_without_repeating_profile(tmp_path: Path) -> None:
    db = tmp_path / "phase2.sqlite"
    sessions = SessionManager(SqliteSessionPersistence(db))
    plans = SqlitePlanPersistence(db)
    runtime = AgentRuntime(
        sessions,
        persist_trace=True,
        traces_dir=tmp_path / "traces",
        plans=plans,
    )
    session, intent, plan = _comprehensive_plan(runtime)
    trace = TraceRecorder()
    trace.start(
        session_id=session.session_id,
        tenant_id=session.tenant_id,
        task_id="E017",
        policy_version="test",
    )
    executor = ToolExecutor(default_registry(), MockCrmAdapter())
    tree = PlanningTree(plan, plans)
    runner = PlanRunner(executor, RuleToolSelector(), tree)
    report, results, error, reason, paused = runner.run(
        intent=intent,
        tenant_id=session.tenant_id,
        trace=trace,
        turn_index=1,
        max_task_calls=1,
    )
    assert reason == "paused"
    assert error is None
    assert report is None
    assert [item.tool for item in results] == ["customer.get_profile"]

    resumed_runtime = AgentRuntime(
        SessionManager(SqliteSessionPersistence(db)),
        persist_trace=True,
        traces_dir=tmp_path / "traces-resume",
        plans=SqlitePlanPersistence(db),
    )
    resumed = resumed_runtime.resume_plan(
        plan_id=paused.plan_id,
        tenant_id="t1",
        user_id="u1",
    )
    assert resumed.error is None
    assert resumed.report is not None
    assert [item.tool for item in resumed.tool_results] == [
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    ]
    record_ids = [
        rid for item in resumed.report.evidence for rid in item.record_ids
    ]
    assert "ORD-1001" in record_ids
    assert "OPP-1001" in record_ids
    stored = SqlitePlanPersistence(db).get(plan_id=paused.plan_id, tenant_id="t1")
    assert stored is not None
    assert stored.status == TaskStatus.COMPLETED
    assert SqlitePlanPersistence(db).get(plan_id=paused.plan_id, tenant_id="other") is None


def test_comprehensive_runtime_stores_plan(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
            task_id="E017",
        )
    )
    assert response.error is None
    assert response.plan is not None
    assert response.plan.status == TaskStatus.COMPLETED
    tools = [item.tool for item in response.tool_results]
    assert tools == [
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    ]
    session = memory_runtime.sessions.restore(
        session_id=response.session_id, tenant_id="t1"
    )
    assert session.current_plan is not None
    assert session.current_plan["plan_id"] == response.plan.plan_id


def test_inactive_plan_prunes_followup_tools(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-003 的档案、订单和商机",
        )
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["customer.get_profile"]
    assert response.plan is not None
    statuses = {
        node.tool_name: node.status
        for node in response.plan.nodes
        if node.tool_name
    }
    assert statuses["customer.get_profile"] == TaskStatus.COMPLETED
    assert statuses["order.list"] == TaskStatus.SKIPPED
    assert statuses["opportunity.list"] == TaskStatus.SKIPPED
    assert response.report is not None
    assert "inactive" in response.report.conclusion


def test_bad_date_plan_fails_without_rewrite(memory_runtime: AgentRuntime) -> None:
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
    assert response.plan is not None
    order = next(node for node in response.plan.nodes if node.tool_name == "order.list")
    assert order.status == TaskStatus.FAILED
    assert order.arguments["start_date"] == "2026-12-01"
    assert order.arguments["end_date"] == "2026-09-01"
    assert response.report is not None
    assert response.report.query_failed is True


def test_rag_still_not_implemented_and_creates_no_plan(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请检索文档：退货政策",
        )
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["rag.search"]
    assert response.plan is not None
    assert any(node.tool_name == "rag.search" for node in response.plan.nodes)
