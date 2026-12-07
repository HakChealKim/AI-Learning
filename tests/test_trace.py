from crm_agent.observability.trace import TraceCollector, summarize_args
from crm_agent.observability.trace_store import TraceStore
from crm_agent.schemas import EventType, Status


def test_summarize_args_redacts_secrets():
    summary = summarize_args({"customer_id": "CUST-001", "api_key": "secret"})
    assert summary["api_key"] == "***"
    assert summary["customer_id"] == "CUST-001"


def test_trace_store_roundtrip(tmp_path):
    collector = TraceCollector(
        trace_id="TRACE-TEST", task_id="T001", session_id="SESSION-1"
    )
    collector.emit(
        event_type=EventType.TOOL_CALL,
        status=Status.SUCCESS,
        tool_name="customer.get_profile",
        args_summary={"customer_id": "CUST-001"},
        attempt=1,
    )
    collector.emit(
        event_type=EventType.TOOL_RESULT,
        status=Status.FAILED,
        tool_name="customer.get_profile",
        attempt=1,
    )
    collector.emit(
        event_type=EventType.TOOL_RESULT,
        status=Status.SUCCESS,
        tool_name="customer.get_profile",
        attempt=2,
        evidence_id="EVD-1",
    )

    store = TraceStore(root=tmp_path)
    store.write_all(collector.events)
    loaded = store.query(task_id="T001")
    assert len(loaded) == 3
    assert loaded[1].status == Status.FAILED
    assert loaded[2].attempt == 2
