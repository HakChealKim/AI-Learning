from crm_tool_retrieval.registry.catalog import build_default_registry

REQUIRED_FIELDS = {
    "tool_name",
    "description",
    "domain",
    "capabilities",
    "intent_types",
    "search_aliases",
    "required_params",
    "dependencies",
    "permissions",
    "read_only",
}


def test_catalog_has_scenario_tools():
    registry = build_default_registry()
    names = set(registry.names())
    for name in [
        "customer.search",
        "customer.get_detail",
        "customer.get_profile",
        "contact.list",
        "order.list",
        "order.stats",
        "followup.list",
        "opportunity.list",
        "opportunity.analyze",
        "analysis.customer",
        "analysis.risk",
    ]:
        assert name in names
    assert len(registry) >= 12


def test_each_tool_has_required_fields():
    registry = build_default_registry()
    for tool in registry.list_tools():
        payload = tool.model_dump()
        assert REQUIRED_FIELDS.issubset(payload)
        assert tool.permissions
        assert isinstance(tool.read_only, bool)
