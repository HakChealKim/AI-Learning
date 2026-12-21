"""MCP tool registry. Phase 1 registers one mock server reused from demo02."""

from __future__ import annotations

from crm_eval.schemas import (
    CustomerProfile,
    OpportunityListOutput,
    OrderListOutput,
    tool_json_schemas,
)

from agent_system_lab.models import RetryPolicy, ToolSpec

SERVER_ID = "crm-mock-v1"


class UnknownToolError(KeyError):
    pass


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[tuple[str, str], ToolSpec] = {}

    def register_server(self, server_id: str, tools: list[ToolSpec]) -> None:
        for spec in tools:
            stored = spec.model_copy(update={"server_id": server_id})
            self._tools[(server_id, stored.tool_name)] = stored

    def list_tools(self, *, tenant_id: str) -> list[ToolSpec]:
        del tenant_id  # Phase 1 mock tools are global_mock; session isolation is separate.
        return [spec.model_copy() for spec in self._tools.values() if spec.enabled]

    def get(self, *, tool_name: str, tenant_id: str) -> ToolSpec:
        del tenant_id
        for spec in self._tools.values():
            if spec.tool_name == tool_name and spec.enabled:
                return spec.model_copy()
        raise UnknownToolError(tool_name)


def _crm_specs() -> list[ToolSpec]:
    schemas = tool_json_schemas()
    outputs = {
        "customer.get_profile": CustomerProfile.model_json_schema(),
        "order.list": OrderListOutput.model_json_schema(),
        "opportunity.list": OpportunityListOutput.model_json_schema(),
    }
    retry = RetryPolicy()
    specs: list[ToolSpec] = []
    for name, meta in schemas.items():
        specs.append(
            ToolSpec(
                tool_name=name,
                server_id=SERVER_ID,
                description=str(meta["description"]),
                input_schema=meta["parameters"],
                output_schema=outputs[name],
                retry_policy=retry,
            )
        )
    return specs


def default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register_server(SERVER_ID, _crm_specs())
    return registry
