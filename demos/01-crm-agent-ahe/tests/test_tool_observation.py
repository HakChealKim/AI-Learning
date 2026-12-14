import json

from crm_agent.agent import tool_observation
from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.middleware.retry import RetryPolicy
from crm_agent.observability.trace import TraceCollector
from crm_agent.schemas import ErrorType, EventType
from crm_agent.tools.order import get_order_list_tool
from crm_agent.tools.runtime import ToolRuntime


def _order_tool():
    tracer = TraceCollector(trace_id="TRACE-TEST", task_id="T", session_id="SESSION-TEST")
    runtime = ToolRuntime(
        tracer=tracer,
        fault_injector=FaultInjector([]),
        retry_policy=RetryPolicy.from_config(),
        trace_store=None,
    )
    return tracer, get_order_list_tool(runtime)


def test_missing_customer_becomes_tool_observation():
    _tracer, tool = _order_tool()
    raw = tool_observation(
        {tool.name: tool},
        {
            "name": tool.name,
            "args": {
                "customer_id": "CUST-999",
                "start_date": "2026-09-01",
                "end_date": "2026-12-01",
            },
        },
    )
    payload = json.loads(raw)
    assert payload["ok"] is False
    assert payload["error_type"] == "not_found"
    assert "CUST-999" in payload["message"]
    assert payload["retryable"] is False


def test_invalid_date_becomes_validation_observation():
    tracer, tool = _order_tool()
    raw = tool_observation(
        {tool.name: tool},
        {
            "name": tool.name,
            "args": {
                "customer_id": "CUST-001",
                "start_date": "not-a-date",
                "end_date": "2026-12-01",
            },
        },
        tracer=tracer,
    )
    payload = json.loads(raw)
    assert payload["ok"] is False
    assert payload["error_type"] == "validation_error"
    assert payload["field"] == "start_date"
    assert payload["retryable"] is False
    assert "not-a-date" in payload["message"]
    validation = [
        event
        for event in tracer.events
        if event.event_type == EventType.VALIDATION
    ]
    assert len(validation) == 1
    assert validation[0].status.value == "failed"
    assert validation[0].error_type == ErrorType.VALIDATION_ERROR
    assert validation[0].tool_name == "order.list"
    assert validation[0].attempt == 1
    assert all(event.event_type != EventType.RETRY for event in tracer.events)


def test_unknown_tool_becomes_tool_observation():
    raw = tool_observation({}, {"name": "missing_tool", "args": {}})
    payload = json.loads(raw)
    assert payload["error"] == "unknown tool missing_tool"
