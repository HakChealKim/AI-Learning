from __future__ import annotations

from typing import Any, Callable

from langchain_core.tools import StructuredTool

from crm_eval.schemas import (
    CustomerProfileInput,
    ErrorType,
    OpportunityListInput,
    OrderListInput,
    ToolError,
)
from crm_eval.tools import data
from crm_eval.tools.runtime import ToolRuntime


def _exec_profile(payload: CustomerProfileInput):
    profile = data.CUSTOMERS.get(payload.customer_id)
    if profile is None:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return profile


def _exec_orders(payload: OrderListInput):
    if payload.customer_id not in data.CUSTOMERS:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return data.filter_orders(
        payload.customer_id, payload.start_date, payload.end_date
    )


def _exec_opps(payload: OpportunityListInput):
    if payload.customer_id not in data.CUSTOMERS:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return data.filter_opportunities(payload.customer_id, payload.status)


TOOL_EXECUTORS: dict[str, tuple[type, Callable]] = {
    "customer.get_profile": (CustomerProfileInput, _exec_profile),
    "order.list": (OrderListInput, _exec_orders),
    "opportunity.list": (OpportunityListInput, _exec_opps),
}


def invoke_tool(
    runtime: ToolRuntime, tool_name: str, args: dict[str, Any]
) -> tuple[Any, str | None]:
    if tool_name not in TOOL_EXECUTORS:
        raise ToolError(ErrorType.UNKNOWN, f"Unknown tool {tool_name}", retryable=False)
    model, execute = TOOL_EXECUTORS[tool_name]
    return runtime.invoke(
        tool_name=tool_name, args=args, input_model=model, execute=execute
    )


def langchain_tools(runtime: ToolRuntime) -> list[StructuredTool]:
    def profile(customer_id: str) -> dict[str, Any]:
        result, _ = invoke_tool(
            runtime, "customer.get_profile", {"customer_id": customer_id}
        )
        return result.model_dump()

    def orders(customer_id: str, start_date: str, end_date: str) -> dict[str, Any]:
        result, _ = invoke_tool(
            runtime,
            "order.list",
            {
                "customer_id": customer_id,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
        return result.model_dump()

    def opps(customer_id: str, status: str = "open") -> dict[str, Any]:
        result, _ = invoke_tool(
            runtime,
            "opportunity.list",
            {"customer_id": customer_id, "status": status},
        )
        return result.model_dump()

    return [
        StructuredTool.from_function(
            profile,
            name="customer_get_profile",
            description="Get CRM customer profile",
            args_schema=CustomerProfileInput,
        ),
        StructuredTool.from_function(
            orders,
            name="order_list",
            description="List CRM orders",
            args_schema=OrderListInput,
        ),
        StructuredTool.from_function(
            opps,
            name="opportunity_list",
            description="List CRM opportunities",
            args_schema=OpportunityListInput,
        ),
    ]
