from __future__ import annotations

from pathlib import Path

from agent_system_lab.agent.context import RuleContextManager, dedupe_observations
from agent_system_lab.agent.observation import RuleObservationProcessor
from agent_system_lab.memory.store import InMemoryMemoryStore, SqliteMemoryStore
from agent_system_lab.models import (
    Observation,
    SessionRecord,
    TaskContext,
    TokenBudget,
    ToolErrorCode,
    ToolErrorPayload,
    ToolResult,
    UserTurnRequest,
)
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import SqliteSessionPersistence
from agent_system_lab.storage.raw_results import SqliteRawResultStore
from agent_system_lab.agent.plan_store import SqlitePlanPersistence


def _sqlite_runtime(tmp_path: Path, *, budget: TokenBudget | None = None) -> AgentRuntime:
    db = tmp_path / "phase3.sqlite"
    return AgentRuntime(
        SessionManager(SqliteSessionPersistence(db)),
        persist_trace=True,
        traces_dir=tmp_path / "traces",
        plans=SqlitePlanPersistence(db),
        raw_results=SqliteRawResultStore(db),
        memory=SqliteMemoryStore(db),
        budget=budget,
    )


def test_profile_observation_keeps_ids_and_drops_noise() -> None:
    processor = RuleObservationProcessor()
    observation = processor.process(
        ToolResult(
            success=True,
            tool="customer.get_profile",
            data={
                "customer_id": "CUST-001",
                "customer_name": "Example Company",
                "industry": "Manufacturing",
                "country": "Japan",
                "status": "active",
                "internal_debug": "noise-should-drop",
            },
            record_count=1,
            evidence_id="EVD-PROFILE",
        )
    )
    dumped = observation.model_dump()
    assert observation.record_ids == ["CUST-001"]
    assert observation.fields["status"] == "active"
    assert "internal_debug" not in observation.fields
    assert "noise-should-drop" not in str(dumped)
    assert observation.raw_result_id == "EVD-PROFILE"


def test_order_observation_keeps_all_order_ids() -> None:
    processor = RuleObservationProcessor()
    observation = processor.process(
        ToolResult(
            success=True,
            tool="order.list",
            data={
                "items": [
                    {
                        "order_id": "ORD-1001",
                        "amount": 12000,
                        "currency": "USD",
                        "status": "completed",
                        "created_at": "2026-10-15",
                        "warehouse_note": "drop-me",
                    },
                    {
                        "order_id": "ORD-1002",
                        "amount": 4500,
                        "currency": "USD",
                        "status": "completed",
                        "created_at": "2026-11-02",
                    },
                ],
                "total": 2,
            },
            record_count=2,
            evidence_id="EVD-ORDERS",
        )
    )
    assert observation.record_ids == ["ORD-1001", "ORD-1002"]
    assert observation.fields["items"][0]["amount"] == 12000
    assert "warehouse_note" not in observation.fields["items"][0]


def test_empty_orders_are_not_query_failure() -> None:
    observation = RuleObservationProcessor().process(
        ToolResult(
            success=True,
            tool="order.list",
            data={"items": [], "total": 0},
            record_count=0,
            empty_result=True,
            evidence_id="EVD-EMPTY",
        )
    )
    assert observation.empty_result is True
    assert observation.success is True
    assert observation.record_ids == []
    assert "不是查询失败" in observation.summary


def test_failed_tool_observation_has_no_invented_ids() -> None:
    observation = RuleObservationProcessor().process(
        ToolResult(
            success=False,
            tool="order.list",
            error=ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="start_date must not be later than end_date",
            ),
        )
    )
    assert observation.success is False
    assert observation.record_ids == []
    assert observation.fields == {}
    assert observation.error_code == "INVALID_ARGUMENT"
    assert observation.raw_result_id.startswith("EVD-")


def test_raw_result_lookup_is_tenant_scoped(tmp_path: Path) -> None:
    runtime = _sqlite_runtime(tmp_path)
    response = runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    raw_id = response.observations[0].raw_result_id
    found = runtime.raw_results.get(result_id=raw_id, tenant_id="t1")
    assert found is not None
    assert found.data["customer_id"] == "CUST-001"
    assert runtime.raw_results.get(result_id=raw_id, tenant_id="t2") is None


def test_duplicate_observations_are_filtered() -> None:
    first = Observation(
        tool="order.list",
        success=True,
        record_ids=["ORD-1001"],
        summary="first",
        raw_result_id="EVD-1",
    )
    second = Observation(
        tool="order.list",
        success=True,
        record_ids=["ORD-1001"],
        summary="second",
        raw_result_id="EVD-2",
    )
    kept = dedupe_observations([first, second])
    assert len(kept) == 1
    assert kept[0].raw_result_id == "EVD-2"

    manager = RuleContextManager(InMemoryMemoryStore())
    session = SessionRecord(session_id="SES-D", user_id="u1", tenant_id="t1")
    bundle = manager.build(
        session,
        TaskContext(
            intent="CUSTOMER_PURCHASE",
            observations=[first, second],
        ),
        TokenBudget(),
    )
    assert bundle.raw_result_ids == ["EVD-2"]
    assert bundle.record_ids == ["ORD-1001"]


def test_recent_window_does_not_drop_session_history(tmp_path: Path) -> None:
    runtime = _sqlite_runtime(tmp_path)
    session_id = None
    for index in range(4):
        response = runtime.handle(
            UserTurnRequest(
                session_id=session_id,
                user_id="u1",
                tenant_id="t1",
                query=f"查看客户 CUST-001 的画像 round-{index}",
            )
        )
        session_id = response.session_id
    session = runtime.sessions.restore(session_id=session_id, tenant_id="t1")
    assert len(session.conversation_history) == 8
    assert response.context is not None
    recent_user_or_assistant = [
        item for item in response.context.recent if item["role"] in {"user", "assistant"}
    ]
    assert len(recent_user_or_assistant) <= 6
    # Context is built after the user message and before the assistant reply,
    # so the fourth turn sees 7 stored messages and drops the oldest one.
    assert response.context.dropped_recent >= 1
    assert response.context.compressed is True


def test_over_budget_keeps_record_ids(memory_runtime: AgentRuntime) -> None:
    memory_runtime.budget = TokenBudget(max_tokens=40)
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    assert response.context is not None
    assert response.context.compressed is True
    assert "CUST-001" in response.context.record_ids
    assert "ORD-1001" in response.context.record_ids
    assert "OPP-1001" in response.context.record_ids
    assert response.report is not None
    report_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert "ORD-1001" in report_ids


def test_memory_written_and_tenant_isolated(tmp_path: Path) -> None:
    runtime = _sqlite_runtime(tmp_path)
    response = runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    assert response.memory_reference == "MEM-t1-u1"
    session = runtime.sessions.restore(session_id=response.session_id, tenant_id="t1")
    assert session.memory_reference == "MEM-t1-u1"
    items = runtime.memory.list(tenant_id="t1", user_id="u1", limit=5)
    kinds = {item.kind for item in items}
    assert "last_report" in kinds
    assert "customer_focus" in kinds
    assert runtime.memory.list(tenant_id="t2", user_id="u1", limit=5) == []
    assert runtime.memory.list(tenant_id="t1", user_id="u2", limit=5) == []


def test_restart_rebuilds_long_term_context(tmp_path: Path) -> None:
    first = _sqlite_runtime(tmp_path)
    response = first.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    restarted = _sqlite_runtime(tmp_path)
    bundle = restarted.build_context(
        session_id=response.session_id,
        tenant_id="t1",
        observations=response.observations,
        plan_id=None if response.plan is None else response.plan.plan_id,
    )
    assert bundle.long_term
    kinds = {item["kind"] for item in bundle.long_term}
    assert "last_report" in kinds
    raw_id = response.observations[0].raw_result_id
    restored_raw = restarted.raw_results.get(result_id=raw_id, tenant_id="t1")
    assert restored_raw is not None


def test_trace_uses_compressed_observation(memory_runtime: AgentRuntime, tmp_path: Path) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
            task_id="E017",
        )
    )
    events = getattr(response, "_trace_events")
    types = {event["event_type"] for event in events}
    assert {"OBSERVE", "CONTEXT"} <= types
    rows = getattr(response, "_trace_rows")
    tool_rows = [row for row in rows if row["action"] == "tool_call"]
    assert tool_rows
    observation = tool_rows[0]["observation"]
    assert "raw_result_id" in observation
    assert "record_ids" in observation
    assert "data" not in observation
    jsonl = tmp_path / "traces" / f"{response.trace_id}.jsonl"
    text = jsonl.read_text(encoding="utf-8")
    assert "raw_result_id" in text


def test_phase3_demo_report_still_binds_record_ids(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    assert response.error is None
    assert response.report is not None
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert "CUST-001" in record_ids
    assert "ORD-1001" in record_ids
    assert "OPP-1001" in record_ids
    assert [item.tool for item in response.observations] == [
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    ]


def test_inactive_and_bad_date_and_rag_keep_phase2_behavior(
    memory_runtime: AgentRuntime,
) -> None:
    inactive = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-003 的档案、订单和商机",
        )
    )
    assert [item.tool for item in inactive.tool_results] == ["customer.get_profile"]
    assert [item.tool for item in inactive.observations] == ["customer.get_profile"]
    assert inactive.observations[0].fields["status"] == "inactive"
    assert inactive.context is not None

    bad = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01",
        )
    )
    assert bad.error is not None
    assert bad.error.code == ToolErrorCode.INVALID_ARGUMENT
    assert bad.plan is not None
    order = next(node for node in bad.plan.nodes if node.tool_name == "order.list")
    assert order.arguments["start_date"] == "2026-12-01"
    assert order.arguments["end_date"] == "2026-09-01"
    assert bad.observations[-1].error_code == "INVALID_ARGUMENT"

    rag = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请做一次 RAG 文档搜索",
        )
    )
    assert rag.error is not None
    assert rag.error.code == ToolErrorCode.NOT_IMPLEMENTED
    assert rag.observations == []
    assert rag.tool_results == []
    assert rag.context is not None
    assert rag.context.task["observations"] == []
