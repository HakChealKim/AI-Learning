from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.schemas import ErrorType, ToolError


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
