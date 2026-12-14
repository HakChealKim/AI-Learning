from crm_eval.agent.loop import run_agent
from crm_eval.schemas import Status


def test_dynamic_inactive_stops_after_profile():
    result = run_agent(
        task_id="T-INACT",
        intent="dynamic_active_pipeline",
        customer_id="CUST-003",
        persist_trace=False,
    )
    assert result.outcome == Status.SUCCESS
    assert [c.tool_name for c in result.selected_calls] == ["customer.get_profile"]
    assert result.state.stop_reason == "inactive_customer_short_circuit"


def test_high_value_gate_blocks_low_orders():
    result = run_agent(
        task_id="T-HV",
        intent="dynamic_high_value",
        customer_id="CUST-002",
        min_order_total_for_opps=10000,
        persist_trace=False,
    )
    assert result.outcome == Status.SUCCESS
    assert "opportunity.list" not in [c.tool_name for c in result.selected_calls]
    assert result.state.stop_reason == "order_total_below_threshold"


def test_max_steps_respected():
    result = run_agent(
        task_id="T-MAX",
        intent="summary",
        customer_id="CUST-001",
        max_steps=1,
        persist_trace=False,
    )
    assert result.steps_used == 1
    assert result.state.stop_reason == "max_steps_reached"
