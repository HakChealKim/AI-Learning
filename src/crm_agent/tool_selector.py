"""Bind planned tool names to executable callables via ToolRuntime."""

from __future__ import annotations

from typing import Any, Callable

from crm_agent.schemas import (
    CustomerProfileInput,
    OpportunityListInput,
    OrderListInput,
)
from crm_agent.tools.customer import execute_get_profile
from crm_agent.tools.opportunity import execute_opportunity_list
from crm_agent.tools.order import execute_order_list
from crm_agent.tools.runtime import ToolRuntime


Executor = Callable[[dict[str, Any]], tuple[Any, str | None]]


def build_executors(runtime: ToolRuntime) -> dict[str, Executor]:
    def customer_get_profile(args: dict[str, Any]) -> tuple[Any, str | None]:
        return runtime.invoke(
            tool_name="customer.get_profile",
            args=args,
            input_model=CustomerProfileInput,
            execute=execute_get_profile,
        )

    def order_list(args: dict[str, Any]) -> tuple[Any, str | None]:
        return runtime.invoke(
            tool_name="order.list",
            args=args,
            input_model=OrderListInput,
            execute=execute_order_list,
        )

    def opportunity_list(args: dict[str, Any]) -> tuple[Any, str | None]:
        return runtime.invoke(
            tool_name="opportunity.list",
            args=args,
            input_model=OpportunityListInput,
            execute=execute_opportunity_list,
        )

    return {
        "customer.get_profile": customer_get_profile,
        "order.list": order_list,
        "opportunity.list": opportunity_list,
    }
