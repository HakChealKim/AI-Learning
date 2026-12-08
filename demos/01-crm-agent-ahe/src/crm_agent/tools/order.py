"""order.list simulated MCP tool."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import StructuredTool

from crm_agent.schemas import ErrorType, OrderListInput, OrderListOutput, ToolError
from crm_agent.tools.data import CUSTOMERS, filter_orders
from crm_agent.tools.runtime import ToolRuntime


def execute_order_list(payload: OrderListInput) -> OrderListOutput:
    if payload.customer_id not in CUSTOMERS:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return filter_orders(
        payload.customer_id, payload.start_date, payload.end_date
    )


def get_order_list_tool(runtime: ToolRuntime) -> StructuredTool:
    def _run(customer_id: str, start_date: str, end_date: str) -> dict[str, Any]:
        result, _evidence = runtime.invoke(
            tool_name="order.list",
            args={
                "customer_id": customer_id,
                "start_date": start_date,
                "end_date": end_date,
            },
            input_model=OrderListInput,
            execute=execute_order_list,
        )
        return result.model_dump()

    return StructuredTool.from_function(
        func=_run,
        name="order_list",
        description="List CRM orders for a customer in an inclusive date range.",
        args_schema=OrderListInput,
    )
