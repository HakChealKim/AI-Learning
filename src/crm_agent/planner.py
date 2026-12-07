"""Deterministic planner: task intent → ordered tool calls."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PlannedCall:
    tool_name: str
    args: dict[str, Any]
    required: bool = True


@dataclass(frozen=True)
class Plan:
    task_id: str
    intent: str
    calls: list[PlannedCall]


DEFAULT_ORDER_WINDOW = {
    "start_date": "2026-09-01",
    "end_date": "2026-12-01",
}


def build_plan(
    *,
    task_id: str,
    intent: str,
    customer_id: str,
    order_start: str | None = None,
    order_end: str | None = None,
    opportunity_status: str = "open",
) -> Plan:
    """Map a high-level intent to a fixed tool sequence."""
    start = order_start or DEFAULT_ORDER_WINDOW["start_date"]
    end = order_end or DEFAULT_ORDER_WINDOW["end_date"]

    profile = PlannedCall(
        tool_name="customer.get_profile",
        args={"customer_id": customer_id},
    )
    orders = PlannedCall(
        tool_name="order.list",
        args={
            "customer_id": customer_id,
            "start_date": start,
            "end_date": end,
        },
    )
    opportunities = PlannedCall(
        tool_name="opportunity.list",
        args={"customer_id": customer_id, "status": opportunity_status},
    )

    intent_key = intent.strip().lower()
    if intent_key in {"profile", "customer_profile"}:
        calls = [profile]
    elif intent_key in {"orders", "order_list"}:
        calls = [orders]
    elif intent_key in {"opportunities", "opportunity_list"}:
        calls = [opportunities]
    elif intent_key in {"summary", "composite", "analyze"}:
        # Orders optional for degraded completion on transient failures
        # after retries exhaust; still required for clean success.
        calls = [
            profile,
            PlannedCall(
                tool_name=orders.tool_name,
                args=orders.args,
                required=False,
            ),
            opportunities,
        ]
    else:
        raise ValueError(f"Unsupported intent: {intent}")

    return Plan(task_id=task_id, intent=intent_key, calls=calls)
