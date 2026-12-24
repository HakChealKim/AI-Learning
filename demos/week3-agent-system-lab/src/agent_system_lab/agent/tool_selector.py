"""Rule selector for CRM, RAG, and SEO tools."""

from __future__ import annotations

from agent_system_lab.models import IntentLabel, IntentResult, ToolSpec

DEFAULT_START = "2026-09-01"
DEFAULT_END = "2026-12-01"
DEFAULT_PAGE_ID = "PAGE-001"


class RuleToolSelector:
    def planned_calls(self, intent: IntentResult) -> list[tuple[str, dict]]:
        label = intent.intent
        if label == IntentLabel.RAG_SEARCH:
            query_text = intent.entities.get("query_text")
            if not query_text:
                return []
            return [
                (
                    "rag.search",
                    {
                        "query_text": query_text,
                        "top_k": int(intent.entities.get("top_k") or 3),
                    },
                )
            ]
        if label == IntentLabel.SEO_ANALYSIS:
            calls: list[tuple[str, dict]] = []
            mode = intent.entities.get("seo_mode") or "page"
            page_id = intent.entities.get("page_id")
            if mode == "page" or page_id:
                calls.append(
                    ("seo.analyze_page", {"page_id": page_id or DEFAULT_PAGE_ID})
                )
            if mode == "keyword":
                args: dict = {}
                if intent.entities.get("keyword"):
                    args["keyword"] = intent.entities["keyword"]
                if intent.entities.get("keyword_id"):
                    args["keyword_id"] = intent.entities["keyword_id"]
                if page_id:
                    args["page_id"] = page_id
                calls.append(("seo.keyword_research", args))
            return calls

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
