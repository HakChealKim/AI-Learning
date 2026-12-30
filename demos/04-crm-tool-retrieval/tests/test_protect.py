from crm_tool_retrieval.protect.recall import RecallProtector
from crm_tool_retrieval.query.generator import QueryGenerator
from crm_tool_retrieval.registry.catalog import build_default_registry


def test_mandatory_injection_records_reason():
    registry = build_default_registry()
    plan = QueryGenerator().generate("统计 CUST-001 的订单金额")
    kept, injections, _ = RecallProtector(registry).apply(["customer.search"], plan, [
        "crm.customer.read",
        "crm.contact.read",
        "crm.order.read",
        "crm.followup.read",
        "crm.opportunity.read",
        "crm.analysis.read",
    ])
    assert "order.stats" in kept
    reasons = [i.reason for i in injections if i.tool_name == "order.stats"]
    assert reasons
    assert "mandatory injection" in reasons[0] or "capability mapping" in reasons[0]


def test_permission_filter_independent_of_scores():
    registry = build_default_registry()
    plan = QueryGenerator().generate("重建索引")
    kept, _, drops = RecallProtector(registry).apply(
        ["admin.reindex", "customer.search"],
        plan,
        ["crm.customer.read"],
    )
    assert "admin.reindex" not in kept
    assert any(d.tool_name == "admin.reindex" for d in drops)
    assert "customer.search" in kept


def test_injection_does_not_mean_selected_execution():
    # Protection only changes the candidate set.
    registry = build_default_registry()
    plan = QueryGenerator().generate("请综合分析客户 CUST-001")
    kept, injections, _ = RecallProtector(registry).apply([], plan, [
        "crm.customer.read",
        "crm.contact.read",
        "crm.order.read",
        "crm.followup.read",
        "crm.opportunity.read",
        "crm.analysis.read",
    ])
    assert "analysis.customer" in kept
    assert any(i.kind == "mandatory" for i in injections)
