"""opportunity.list simulated MCP tool."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import StructuredTool

from crm_agent.schemas import (
    ErrorType,
    OpportunityListInput,
    OpportunityListOutput,
    ToolError,
)
from crm_agent.tools.data import CUSTOMERS, filter_opportunities
from crm_agent.tools.runtime import ToolRuntime


def execute_opportunity_list(
    payload: OpportunityListInput,
) -> OpportunityListOutput:
    if payload.customer_id not in CUSTOMERS:
        raise ToolError(
            ErrorType.NOT_FOUND,
            f"Customer '{payload.customer_id}' not found",
            retryable=False,
        )
    return filter_opportunities(payload.customer_id, payload.status)


def get_opportunity_list_tool(runtime: ToolRuntime) -> StructuredTool:
    def _run(customer_id: str, status: str = "open") -> dict[str, Any]:
        result, _evidence = runtime.invoke(
            tool_name="opportunity.list",
            args={"customer_id": customer_id, "status": status},
            input_model=OpportunityListInput,
            execute=execute_opportunity_list,
        )
        return result.model_dump()

    return StructuredTool.from_function(
        func=_run,
        name="opportunity_list",
        description="List CRM opportunities for a customer filtered by status.",
        args_schema=OpportunityListInput,
    )
