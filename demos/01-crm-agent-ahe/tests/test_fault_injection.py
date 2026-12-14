import json

from crm_agent.agent import main, tool_observation
from crm_agent.config import resolve_fault_scenarios
from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.middleware.retry import RetryPolicy
from crm_agent.observability.trace import TraceCollector
from crm_agent.schemas import ErrorType, EventType, ToolError
from crm_agent.tools.order import get_order_list_tool
from crm_agent.tools.runtime import ToolRuntime


def test_timeout_only_on_first_attempt():
    injector = FaultInjector(
        [
            {
                "id": "order_timeout_once",
                "tool_name": "order.list",
                "error_type": "timeout",
                "fail_first_n_attempts": 1,
            }
        ]
    )
    try:
        injector.maybe_raise("order.list", {})
        assert False, "expected timeout"
    except ToolError as exc:
        assert exc.error_type == ErrorType.TIMEOUT

    # second attempt should pass
    injector.maybe_raise("order.list", {})


def test_validation_corruption_mutates_date():
    injector = FaultInjector(
        [
            {
                "id": "order_invalid_date",
                "tool_name": "order.list",
                "error_type": "validation_error",
                "invalid_field": "start_date",
            }
        ]
    )
    args = {
        "customer_id": "CUST-001",
        "start_date": "2026-09-01",
        "end_date": "2026-12-01",
    }
    corrupted = injector.corrupt_args_if_needed("order.list", args)
    assert corrupted["start_date"] == "not-a-date"


def _observe_order(pack_name: str) -> tuple[dict, TraceCollector]:
    tracer = TraceCollector(
        trace_id="TRACE-TEST", task_id="LLM", session_id="SESSION-TEST"
    )
    runtime = ToolRuntime(
        tracer=tracer,
        fault_injector=FaultInjector(resolve_fault_scenarios(pack_name)),
        retry_policy=RetryPolicy.from_config(),
        trace_store=None,
        sleep=lambda _seconds: None,
    )
    tool = get_order_list_tool(runtime)
    raw = tool_observation(
        {tool.name: tool},
        {
            "name": tool.name,
            "args": {
                "customer_id": "CUST-001",
                "start_date": "2026-09-01",
                "end_date": "2026-12-01",
            },
        },
    )
    return json.loads(raw), tracer


def test_timeout_pack_retries_then_returns_orders():
    payload, tracer = _observe_order("order_timeout_once")
    assert payload["total"] == 2
    assert any(
        event.event_type == EventType.TOOL_RESULT
        and event.error_type == ErrorType.TIMEOUT
        for event in tracer.events
    )
    assert any(event.event_type == EventType.RETRY for event in tracer.events)
    assert any(
        event.event_type == EventType.TOOL_RESULT and event.status.value == "success"
        for event in tracer.events
    )


def test_permission_pack_does_not_retry():
    payload, tracer = _observe_order("order_permission_denied")
    assert payload["error_type"] == "permission_error"
    assert payload["retryable"] is False
    assert all(event.event_type != EventType.RETRY for event in tracer.events)


def test_prompt_forwards_fault_pack(monkeypatch, capsys):
    seen: dict[str, str | None] = {}

    def fake(prompt: str, *, fault_pack: str | None = None) -> str:
        seen["prompt"] = prompt
        seen["fault_pack"] = fault_pack
        return "ok"

    monkeypatch.setattr("crm_agent.agent.run_llm_interactive", fake)
    main(["--prompt", "hi", "--fault-pack", "order_timeout_once"])
    assert seen == {"prompt": "hi", "fault_pack": "order_timeout_once"}
    assert capsys.readouterr().out.strip() == "ok"
