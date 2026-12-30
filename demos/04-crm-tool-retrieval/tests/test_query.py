from crm_tool_retrieval.query.generator import QueryGenerator


def test_query_plan_json_fields():
    plan = QueryGenerator().generate("查询 CUST-001 的订单")
    payload = plan.model_dump()
    assert payload["intent"] == "ORDER_QUERY"
    assert payload["entities"]["customer_id"] == "CUST-001"
    assert payload["rewritten_query"]
    kinds = {q["kind"] for q in payload["queries"]}
    assert kinds == {"original", "rewritten", "capability", "entity"}
    assert payload["generator"] == "rule-based-v1"


def test_multiturn_inherits_customer_id():
    plan = QueryGenerator().generate(
        "那订单呢？",
        history=[{"role": "user", "content": "查看 CUST-001 的客户详情"}],
    )
    assert plan.entities["customer_id"] == "CUST-001"
    assert plan.inherited_from_context is True
    assert plan.intent == "ORDER_QUERY"


def test_rewrite_adds_canonical_terms():
    plan = QueryGenerator().generate("CUST-002 采购总额是多少")
    assert "order.stats" in plan.rewritten_query or "订单统计" in plan.rewritten_query
