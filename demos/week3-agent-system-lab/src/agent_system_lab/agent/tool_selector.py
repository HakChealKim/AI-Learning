"""Phase 1 rule selector. This is not a Planning Tree."""

from __future__ import annotations

from agent_system_lab.models import IntentLabel, IntentResult, ToolSpec

DEFAULT_START = "2026-09-01"
DEFAULT_END = "2026-12-01"


class RuleToolSelector:
    def planned_calls(self, intent: IntentResult) -> list[tuple[str, dict]]:
        customer_id = intent.entities.get("customer_id")
        if not customer_id:
            return []
        start = intent.entities.get("start_date") or DEFAULT_START
        end = intent.entities.get("end_date") or DEFAULT_END
        status = intent.entities.get("opportunity_status") or "open"
        profile = ("customer.get_profile", {"customer_id": customer_id})
        orders = (
            "order.list",
            {"customer_id": customer_id, "start_date": start, "end_date": end},
        )
        opps = (
            "opportunity.list",
            {"customer_id": customer_id, "status": status},
        )
        label = intent.intent
        if label in {IntentLabel.RAG_SEARCH, IntentLabel.SEO_ANALYSIS}:
            return []
        if label == IntentLabel.GENERAL_QA:
            return [profile] if intent.requires_tools else []
        if label == IntentLabel.CUSTOMER_PROFILE:
            return [profile]
        if label == IntentLabel.CUSTOMER_PURCHASE:
            return [profile, orders]
        if label == IntentLabel.CUSTOMER_OPPORTUNITY:
            return [profile, opps]
        return [profile, orders, opps]

    def select(
        self,
        *,
        intent: IntentResult,
        spec: ToolSpec | None,
        available: list[ToolSpec],
        state: dict,
    ) -> str | None:
        del spec
        names = {tool.tool_name for tool in available}
        done = set(state.get("completed_tools") or [])
        for tool_name, _args in self.planned_calls(intent):
            if tool_name not in done and tool_name in names:
                return tool_name
        return None
