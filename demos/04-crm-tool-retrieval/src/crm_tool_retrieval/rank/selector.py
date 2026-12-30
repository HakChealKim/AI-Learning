"""Select applicable tools and suggest a combination. Does not execute tools."""

from __future__ import annotations

from crm_tool_retrieval.models import QueryPlan, ScoredTool, ToolRecord
from crm_tool_retrieval.registry.catalog import ToolRegistry

INTENT_SELECT = {
    "CUSTOMER_QUERY": ["customer.search"],
    "CUSTOMER_DETAIL": ["customer.get_detail"],
    "CONTACT_QUERY": ["contact.list"],
    "ORDER_QUERY": ["order.list"],
    "ORDER_STATS": ["order.stats"],
    "SALES_FOLLOWUP": ["followup.list"],
    "OPPORTUNITY_ANALYSIS": ["opportunity.list", "opportunity.analyze"],
    "CUSTOMER_COMPREHENSIVE": [
        "customer.get_detail",
        "contact.list",
        "order.stats",
        "followup.list",
        "opportunity.list",
        "analysis.customer",
    ],
    "RISK_ANALYSIS": ["customer.get_detail", "analysis.risk"],
    "MULTI_TOOL": [],
}


class ToolSelector:
    def select(
        self,
        ranked: list[ScoredTool],
        plan: QueryPlan,
        registry: ToolRegistry,
        *,
        top_n: int = 6,
    ) -> tuple[list[str], list[str], dict[str, list[str]]]:
        preferred = list(INTENT_SELECT.get(plan.intent, []))
        if plan.intent == "MULTI_TOOL" or not preferred:
            preferred = self._from_capabilities(plan)
        if plan.entities.get("contact_id"):
            preferred.append("contact.get")
        if plan.entities.get("order_id"):
            preferred.append("order.get")

        ranked_names = [item.tool_name for item in ranked]
        ranked_set = set(ranked_names)
        selected: list[str] = []
        gaps: dict[str, list[str]] = {}
        # Prefer intent/capability tools. Do not pad with unrelated ranked hits:
        # extra tools inflate selection and can pull labeled-irrelevant tools.
        pool = preferred if preferred else ranked_names[:top_n]
        for name in pool:
            if name in selected or name not in registry:
                continue
            if name not in ranked_set:
                continue
            tool: ToolRecord = registry.get(name)
            missing = [p for p in tool.required_params if p not in plan.entities]
            if missing:
                gaps[name] = missing
            if not tool.read_only and plan.intent != "SALES_FOLLOWUP":
                continue
            selected.append(name)
        combination = list(selected)
        return selected, combination, gaps

    def _from_capabilities(self, plan: QueryPlan) -> list[str]:
        mapping = {
            "customer_query": "customer.search",
            "customer_detail": "customer.get_detail",
            "contact_query": "contact.list",
            "order_query": "order.list",
            "order_stats": "order.stats",
            "sales_followup": "followup.list",
            "opportunity_query": "opportunity.list",
            "opportunity_analysis": "opportunity.analyze",
            "customer_comprehensive": "analysis.customer",
            "risk_analysis": "analysis.risk",
        }
        names: list[str] = []
        for cap in plan.capabilities:
            tool = mapping.get(cap)
            if tool and tool not in names:
                names.append(tool)
        return names or ["customer.get_detail"]
