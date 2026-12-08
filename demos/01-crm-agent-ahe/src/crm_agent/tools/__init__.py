"""Simulated CRM MCP tools exposed as LangChain StructuredTools."""

from crm_agent.tools.customer import get_customer_profile_tool
from crm_agent.tools.opportunity import get_opportunity_list_tool
from crm_agent.tools.order import get_order_list_tool
from crm_agent.tools.runtime import ToolRuntime

__all__ = [
    "ToolRuntime",
    "get_customer_profile_tool",
    "get_order_list_tool",
    "get_opportunity_list_tool",
]
