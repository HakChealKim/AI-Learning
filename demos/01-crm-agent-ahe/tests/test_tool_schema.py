import pytest

from crm_agent.middleware.validation import validate_tool_args
from crm_agent.schemas import ErrorType, OrderListInput, ToolError


def test_order_list_accepts_iso_dates():
    payload = validate_tool_args(
        OrderListInput,
        {
            "customer_id": "CUST-001",
            "start_date": "2026-09-01",
            "end_date": "2026-12-01",
        },
    )
    assert payload.start_date == "2026-09-01"


def test_order_list_rejects_bad_date_format():
    with pytest.raises(ToolError) as exc:
        validate_tool_args(
            OrderListInput,
            {
                "customer_id": "CUST-001",
                "start_date": "09/01/2026",
                "end_date": "2026-12-01",
            },
        )
    assert exc.value.error_type == ErrorType.VALIDATION_ERROR
    assert exc.value.retryable is False


def test_order_list_rejects_inverted_range():
    with pytest.raises(ToolError) as exc:
        validate_tool_args(
            OrderListInput,
            {
                "customer_id": "CUST-001",
                "start_date": "2026-12-01",
                "end_date": "2026-09-01",
            },
        )
    assert exc.value.error_type == ErrorType.VALIDATION_ERROR
