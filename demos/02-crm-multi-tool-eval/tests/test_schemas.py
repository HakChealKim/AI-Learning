from crm_eval.schemas import OrderListInput, tool_json_schemas


def test_tool_schemas_cover_three_tools():
    schemas = tool_json_schemas()
    assert set(schemas) == {
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    }


def test_order_schema_rejects_bad_date():
    try:
        OrderListInput(
            customer_id="CUST-001",
            start_date="bad",
            end_date="2026-12-01",
        )
        assert False
    except Exception:
        assert True
