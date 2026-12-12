import json

from crm_agent.agent import tool_observation
from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.middleware.retry import RetryPolicy
from crm_agent.observability.trace import TraceCollector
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
    return get_order_list_tool(runtime)


def test_missing_customer_becomes_tool_observation():
    tool = _order_tool()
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


def test_unknown_tool_becomes_tool_observation():
    raw = tool_observation({}, {"name": "missing_tool", "args": {}})
    payload = json.loads(raw)
    assert payload["error"] == "unknown tool missing_tool"
