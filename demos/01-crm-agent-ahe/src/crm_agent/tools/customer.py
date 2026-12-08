"""customer.get_profile simulated MCP tool."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import StructuredTool

from crm_agent.schemas import CustomerProfile, CustomerProfileInput, ErrorType, ToolError
from crm_agent.tools.data import CUSTOMERS
from crm_agent.tools.runtime import ToolRuntime


def execute_get_profile(payload: CustomerProfileInput) -> CustomerProfile:
    profile = CUSTOMERS.get(payload.customer_id)
    if profile is None:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return profile


def get_customer_profile_tool(runtime: ToolRuntime) -> StructuredTool:
    def _run(customer_id: str) -> dict[str, Any]:
        result, _evidence = runtime.invoke(
            tool_name="customer.get_profile",
            args={"customer_id": customer_id},
            input_model=CustomerProfileInput,
            execute=execute_get_profile,
        )
        return result.model_dump()

    return StructuredTool.from_function(
        func=_run,
        name="customer_get_profile",
        description="Get CRM customer basic profile by customer_id.",
        args_schema=CustomerProfileInput,
    )
