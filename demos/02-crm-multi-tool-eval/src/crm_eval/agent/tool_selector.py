"""Tool selection: reactive policy decides next call from observations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from crm_eval.schemas import ToolCallSpec


@dataclass
class AgentState:
    customer_id: str
    intent: str
    order_start: str = "2026-09-01"
    order_end: str = "2026-12-01"
    opportunity_status: str = "open"
    min_order_total_for_opps: float | None = None
    profile: dict[str, Any] | None = None
    orders: dict[str, Any] | None = None
    opportunities: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    done: bool = False
    stop_reason: str | None = None


class ToolSelector:
    """Interface for choosing the next MCP tool call."""

    def next_call(self, state: AgentState) -> ToolCallSpec | None:
        raise NotImplementedError


class ReactivePolicy(ToolSelector):
    """
    Multi-turn policy that branches on tool results (AgentBench-style control).

    Examples of dynamic decisions:
    - inactive customer → stop without orders
    - after orders, only fetch opportunities if total amount >= threshold
    - on permission/not_found → stop with error recorded
    """

    def next_call(self, state: AgentState) -> ToolCallSpec | None:
        if state.done:
            return None

        intent = state.intent

        if intent == "profile":
            if state.profile is None and "customer.get_profile" not in state.errors:
                return ToolCallSpec(
                    tool_name="customer.get_profile",
                    args={"customer_id": state.customer_id},
                )
            state.done = True
            return None

        if intent == "orders":
            if state.orders is None and "order.list" not in state.errors:
                return ToolCallSpec(
                    tool_name="order.list",
                    args={
                        "customer_id": state.customer_id,
                        "start_date": state.order_start,
                        "end_date": state.order_end,
                    },
                )
            state.done = True
            return None

        if intent == "opportunities":
            if state.opportunities is None and "opportunity.list" not in state.errors:
                return ToolCallSpec(
                    tool_name="opportunity.list",
                    args={
                        "customer_id": state.customer_id,
                        "status": state.opportunity_status,
                    },
                )
            state.done = True
            return None

        # Dual / triple / dynamic composite intents
        if state.profile is None and "customer.get_profile" not in state.errors:
            return ToolCallSpec(
                tool_name="customer.get_profile",
                args={"customer_id": state.customer_id},
            )

        if state.profile and state.profile.get("status") == "inactive":
            if intent in {"summary", "analyze", "dynamic_active_pipeline"}:
                state.done = True
                state.stop_reason = "inactive_customer_short_circuit"
                return None

        need_orders = intent in {
            "profile_orders",
            "orders_opps",
            "summary",
            "analyze",
            "dynamic_active_pipeline",
            "dynamic_high_value",
        }
        if (
            need_orders
            and state.orders is None
            and "order.list" not in state.errors
        ):
            return ToolCallSpec(
                tool_name="order.list",
                args={
                    "customer_id": state.customer_id,
                    "start_date": state.order_start,
                    "end_date": state.order_end,
                },
            )

        need_opps = intent in {
            "profile_opps",
            "orders_opps",
            "summary",
            "analyze",
            "dynamic_active_pipeline",
            "dynamic_high_value",
        }
        if need_opps and state.opportunities is None and "opportunity.list" not in state.errors:
            if intent == "dynamic_high_value":
                total = 0.0
                if state.orders:
                    total = sum(float(i["amount"]) for i in state.orders.get("items", []))
                threshold = state.min_order_total_for_opps or 10000
                if total < threshold:
                    state.done = True
                    state.stop_reason = "order_total_below_threshold"
                    return None
            return ToolCallSpec(
                tool_name="opportunity.list",
                args={
                    "customer_id": state.customer_id,
                    "status": state.opportunity_status,
                },
            )

        state.done = True
        return None
