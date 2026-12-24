from __future__ import annotations

from pathlib import Path

from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.mcp.adapter import MockCrmAdapter
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.models import SessionRecord, ToolErrorCode, UserTurnRequest
from agent_system_lab.observability.trace import TraceRecorder
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import (
    InMemorySessionPersistence,
    SessionConflictError,
    SqliteSessionPersistence,
)


def test_session_roundtrip_memory() -> None:
    store = InMemorySessionPersistence()
    manager = SessionManager(store)
    created = manager.get_or_create(
        session_id="SES-1", user_id="u1", tenant_id="t1"
    )
    loaded = store.get(session_id="SES-1", tenant_id="t1")
    assert loaded is not None
    assert loaded.user_id == created.user_id
    assert loaded.tenant_id == "t1"
    assert loaded.current_plan is None


def test_session_wrong_tenant_hidden() -> None:
    store = InMemorySessionPersistence()
    manager = SessionManager(store)
    manager.get_or_create(session_id="SES-1", user_id="u1", tenant_id="t1")
    assert store.get(session_id="SES-1", tenant_id="t2") is None


def test_sqlite_restore_after_new_manager(tmp_path: Path) -> None:
    db = tmp_path / "sessions.sqlite"
    first = SessionManager(SqliteSessionPersistence(db))
    created = first.get_or_create(session_id="SES-R", user_id="u1", tenant_id="t1")
    first.append_turn_message(created, role="user", content="hello")
    second = SessionManager(SqliteSessionPersistence(db))
    restored = second.restore(session_id="SES-R", tenant_id="t1")
    assert restored.user_id == "u1"
    assert restored.conversation_history[0].content == "hello"


def test_session_version_conflict() -> None:
    store = InMemorySessionPersistence()
    record = store.create(
        SessionRecord(session_id="SES-V", user_id="u1", tenant_id="t1")
    )
    stale = record.model_copy(deep=True)
    store.save(record, expected_version=1)
    try:
        store.save(stale, expected_version=1)
        raise AssertionError("expected version conflict")
    except SessionConflictError:
        pass
    current = store.get(session_id="SES-V", tenant_id="t1")
    assert current is not None
    assert current.version == 2


def test_intent_profile_extracts_customer(memory_runtime: AgentRuntime) -> None:
    session = memory_runtime.sessions.get_or_create(
        session_id=None, user_id="u1", tenant_id="t1"
    )
    intent = memory_runtime.intent.recognize(
        query="查看客户 CUST-001 的画像", session=session
    )
    assert intent.intent.value == "CUSTOMER_PROFILE"
    assert intent.entities["customer_id"] == "CUST-001"
    dumped = intent.model_dump()
    for key in ("intent", "entities", "required_data", "requires_tools", "complexity"):
        assert key in dumped


def test_intent_inherits_customer_id(memory_runtime: AgentRuntime) -> None:
    first = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查看客户 CUST-001 的画像",
        )
    )
    second = memory_runtime.handle(
        UserTurnRequest(
            session_id=first.session_id,
            user_id="u1",
            tenant_id="t1",
            query="再看一下订单",
        )
    )
    assert second.intent.entities["customer_id"] == "CUST-001"
    assert second.intent.inherited_from_session is True
    assert second.intent.intent.value == "CUSTOMER_PURCHASE"


def test_intent_corrects_customer_id(memory_runtime: AgentRuntime) -> None:
    first = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="查看客户 CUST-001 的画像",
        )
    )
    second = memory_runtime.handle(
        UserTurnRequest(
            session_id=first.session_id,
            user_id="u1",
            tenant_id="t1",
            query="不是 CUST-001，是 CUST-002，查看画像",
        )
    )
    assert second.intent.corrected is True
    assert second.intent.entities["customer_id"] == "CUST-002"


def test_registry_lists_three_readonly_tools() -> None:
    tools = default_registry().list_tools(tenant_id="t1")
    names = sorted(tool.tool_name for tool in tools)
    assert names == [
        "customer.get_profile",
        "opportunity.list",
        "order.list",
        "rag.search",
        "seo.analyze_page",
        "seo.keyword_research",
    ]
    crm_names = {"customer.get_profile", "opportunity.list", "order.list"}
    for tool in tools:
        assert tool.input_schema
        assert tool.idempotency == "read_only"
        if tool.tool_name in crm_names:
            assert tool.server_id == "crm-mock-v1"
        elif tool.tool_name == "rag.search":
            assert tool.server_id == "rag-mock-v1"
        else:
            assert tool.server_id == "seo-mock-v1"


def test_executor_profile_success() -> None:
    trace = TraceRecorder()
    trace.start(session_id="s", tenant_id="t", task_id="E001", policy_version="test")
    executor = ToolExecutor(default_registry(), MockCrmAdapter())
    result = executor.execute(
        tool_name="customer.get_profile",
        arguments={"customer_id": "CUST-001"},
        tenant_id="t",
        trace=trace,
        turn_index=1,
    )
    assert result.success is True
    assert result.record_count == 1
    assert result.source == "crm-mock-v1"
    assert result.timestamp
    assert result.data["customer_id"] == "CUST-001"


def test_executor_invalid_date_not_retried() -> None:
    trace = TraceRecorder()
    trace.start(session_id="s", tenant_id="t", task_id="E031", policy_version="test")
    executor = ToolExecutor(default_registry(), MockCrmAdapter())
    result = executor.execute(
        tool_name="order.list",
        arguments={
            "customer_id": "CUST-001",
            "start_date": "2026-12-01",
            "end_date": "2026-09-01",
        },
        tenant_id="t",
        trace=trace,
        turn_index=1,
    )
    assert result.success is False
    assert result.error is not None
    assert result.error.code == ToolErrorCode.INVALID_ARGUMENT
    assert result.attempts == 1
    assert not any(event.event_type == "RETRY" for event in trace.events)


def test_executor_timeout_retries_then_succeeds() -> None:
    trace = TraceRecorder()
    trace.start(session_id="s", tenant_id="t", task_id="E032", policy_version="test")
    executor = ToolExecutor(
        default_registry(), MockCrmAdapter(fault_pack="order_timeout_once")
    )
    # profile first so customer exists; timeout pack is on order.list
    executor.execute(
        tool_name="customer.get_profile",
        arguments={"customer_id": "CUST-001"},
        tenant_id="t",
        trace=trace,
        turn_index=1,
    )
    result = executor.execute(
        tool_name="order.list",
        arguments={
            "customer_id": "CUST-001",
            "start_date": "2026-09-01",
            "end_date": "2026-12-01",
        },
        tenant_id="t",
        trace=trace,
        turn_index=1,
    )
    assert result.success is True
    assert result.attempts >= 2
    assert any(event.event_type == "RETRY" for event in trace.events)


def test_executor_permission_denied_no_retry() -> None:
    trace = TraceRecorder()
    trace.start(session_id="s", tenant_id="t", task_id="E029", policy_version="test")
    executor = ToolExecutor(
        default_registry(), MockCrmAdapter(fault_pack="order_permission")
    )
    result = executor.execute(
        tool_name="order.list",
        arguments={
            "customer_id": "CUST-001",
            "start_date": "2026-09-01",
            "end_date": "2026-12-01",
        },
        tenant_id="t",
        trace=trace,
        turn_index=1,
    )
    assert result.success is False
    assert result.error is not None
    assert result.error.code == ToolErrorCode.PERMISSION_DENIED
    assert not any(event.event_type == "RETRY" for event in trace.events)


def test_trace_contains_core_events_and_redacts(memory_runtime: AgentRuntime, tmp_path: Path) -> None:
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
    assert {"INTENT", "TOOL_CALL", "TOOL_RESULT", "TASK_END"} <= types
    jsonl = tmp_path / "traces" / f"{response.trace_id}.jsonl"
    assert jsonl.exists()
    text = jsonl.read_text(encoding="utf-8")
    assert "reward_source" in text
    recorder = TraceRecorder()
    recorder.start(session_id="s", tenant_id="t", task_id="x", policy_version="p")
    recorder.emit(
        event_type="TOOL_CALL",
        status="success",
        turn_index=1,
        args_summary={"api_key": "secret-value", "customer_id": "CUST-001"},
    )
    assert recorder.events[0].args_summary == {
        "api_key": "***",
        "customer_id": "CUST-001",
    }


def test_comprehensive_demo_binds_record_ids(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
            task_id="E017",
        )
    )
    assert response.error is None
    assert response.report is not None
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert "CUST-001" in record_ids
    assert "ORD-1001" in record_ids
    assert "OPP-1001" in record_ids
    joined = " ".join(response.report.uncertainties)
    assert "沟通" in joined
    assert "跟进" in joined


def test_rag_search_not_implemented(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请检索文档：退货政策",
        )
    )
    assert response.intent.intent.value == "RAG_SEARCH"
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["rag.search"]
    assert response.report is not None
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert any(item.startswith("DOC-") for item in record_ids)


def test_inactive_customer_short_circuit(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-003 的档案、订单和商机",
        )
    )
    assert response.error is None
    tools = [item.tool for item in response.tool_results]
    assert tools == ["customer.get_profile"]
    assert response.report is not None
    assert response.report.query_failed is False
    assert "inactive" in response.report.conclusion
