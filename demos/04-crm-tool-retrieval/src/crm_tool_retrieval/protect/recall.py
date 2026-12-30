"""Recall protection: mandatory injection, capability mapping, deps, permissions."""

from __future__ import annotations

from crm_tool_retrieval.models import InjectionRecord, PermissionDrop, QueryPlan, ToolRecord
from crm_tool_retrieval.registry.catalog import ToolRegistry

INTENT_MANDATORY = {
    "CUSTOMER_QUERY": ["customer.search"],
    "CUSTOMER_DETAIL": ["customer.get_detail"],
    "CONTACT_QUERY": ["contact.list"],
    "ORDER_QUERY": ["order.list"],
    "ORDER_STATS": ["order.stats"],
    "SALES_FOLLOWUP": ["followup.list"],
    "OPPORTUNITY_ANALYSIS": ["opportunity.list", "opportunity.analyze"],
    "CUSTOMER_COMPREHENSIVE": ["analysis.customer", "customer.get_detail"],
    "RISK_ANALYSIS": ["analysis.risk", "customer.get_detail"],
    "MULTI_TOOL": ["customer.get_detail"],
}

CAPABILITY_MAP = {
    "customer_query": ["customer.search"],
    "customer_detail": ["customer.get_detail"],
    "customer_profile": ["customer.get_profile"],
    "contact_query": ["contact.list"],
    "contact_detail": ["contact.get"],
    "order_query": ["order.list"],
    "order_detail": ["order.get"],
    "order_stats": ["order.stats"],
    "sales_followup": ["followup.list"],
    "opportunity_query": ["opportunity.list"],
    "opportunity_analysis": ["opportunity.analyze"],
    "customer_comprehensive": ["analysis.customer"],
    "risk_analysis": ["analysis.risk"],
}


class RecallProtector:
    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

    def apply(
        self,
        candidates: list[str],
        plan: QueryPlan,
        permissions: list[str],
    ) -> tuple[list[str], list[InjectionRecord], list[PermissionDrop]]:
        current = list(dict.fromkeys(candidates))
        injections: list[InjectionRecord] = []

        for tool_name in INTENT_MANDATORY.get(plan.intent, []):
            if tool_name not in self.registry:
                continue
            if tool_name not in current:
                current.append(tool_name)
                injections.append(
                    InjectionRecord(
                        tool_name=tool_name,
                        reason=f"mandatory injection for intent {plan.intent}",
                        kind="mandatory",
                    )
                )

        for cap in plan.capabilities:
            for tool_name in CAPABILITY_MAP.get(cap, []):
                if tool_name not in self.registry:
                    continue
                if tool_name not in current:
                    current.append(tool_name)
                    injections.append(
                        InjectionRecord(
                            tool_name=tool_name,
                            reason=f"capability mapping: {cap} -> {tool_name}",
                            kind="capability",
                        )
                    )

        # Entity-driven extras that retrieval often misses.
        if plan.entities.get("contact_id") and "contact.get" not in current:
            current.append("contact.get")
            injections.append(
                InjectionRecord(
                    tool_name="contact.get",
                    reason="entity contact_id requires contact.get",
                    kind="mandatory",
                )
            )
        if plan.entities.get("order_id") and "order.get" not in current:
            current.append("order.get")
            injections.append(
                InjectionRecord(
                    tool_name="order.get",
                    reason="entity order_id requires order.get",
                    kind="mandatory",
                )
            )

        expanded, dep_injections = self._expand_dependencies(current)
        injections.extend(dep_injections)
        kept, drops = self._filter_permissions(expanded, permissions)
        return kept, injections, drops

    def _expand_dependencies(
        self, candidates: list[str]
    ) -> tuple[list[str], list[InjectionRecord]]:
        current = list(candidates)
        injections: list[InjectionRecord] = []
        changed = True
        while changed:
            changed = False
            for name in list(current):
                if name not in self.registry:
                    continue
                tool: ToolRecord = self.registry.get(name)
                for dep in tool.dependencies:
                    if dep in self.registry and dep not in current:
                        current.append(dep)
                        injections.append(
                            InjectionRecord(
                                tool_name=dep,
                                reason=f"dependency expansion: {name} depends on {dep}",
                                kind="dependency",
                            )
                        )
                        changed = True
        return current, injections

    def _filter_permissions(
        self, candidates: list[str], permissions: list[str]
    ) -> tuple[list[str], list[PermissionDrop]]:
        granted = set(permissions)
        kept: list[str] = []
        drops: list[PermissionDrop] = []
        for name in candidates:
            if name not in self.registry:
                continue
            tool = self.registry.get(name)
            missing = [p for p in tool.permissions if p not in granted]
            if missing:
                drops.append(
                    PermissionDrop(
                        tool_name=name,
                        reason="permission filtering is independent of retrieval scores",
                        missing_permissions=missing,
                    )
                )
                continue
            kept.append(name)
        return kept, drops
