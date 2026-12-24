"""MCP tool registry. CRM tools stay on crm-mock-v1; RAG/SEO use local mock servers."""

from __future__ import annotations

from crm_eval.schemas import (
    CustomerProfile,
    OpportunityListOutput,
    OrderListOutput,
    tool_json_schemas,
)

from agent_system_lab.models import RetryPolicy, ToolSpec

SERVER_ID = "crm-mock-v1"
RAG_SERVER_ID = "rag-mock-v1"
SEO_SERVER_ID = "seo-mock-v1"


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
        del tenant_id  # mock tools are global_mock; session isolation is separate.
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


def _rag_specs() -> list[ToolSpec]:
    return [
        ToolSpec(
            tool_name="rag.search",
            server_id=RAG_SERVER_ID,
            description="Search the local mock document corpus by keyword overlap",
            permission="rag.read",
            input_schema={
                "type": "object",
                "properties": {
                    "query_text": {"type": "string"},
                    "top_k": {"type": "integer", "minimum": 1},
                },
                "required": ["query_text"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "query_text": {"type": "string"},
                    "items": {"type": "array"},
                    "total": {"type": "integer"},
                },
            },
        )
    ]


def _seo_specs() -> list[ToolSpec]:
    return [
        ToolSpec(
            tool_name="seo.analyze_page",
            server_id=SEO_SERVER_ID,
            description="Read a local mock page snapshot",
            permission="seo.read",
            input_schema={
                "type": "object",
                "properties": {"page_id": {"type": "string"}},
                "required": ["page_id"],
            },
            output_schema={"type": "object"},
        ),
        ToolSpec(
            tool_name="seo.keyword_research",
            server_id=SEO_SERVER_ID,
            description="Look up a local mock keyword row; search volume is unavailable",
            permission="seo.read",
            input_schema={
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "keyword_id": {"type": "string"},
                    "page_id": {"type": "string"},
                },
            },
            output_schema={"type": "object"},
        ),
    ]


def default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register_server(SERVER_ID, _crm_specs())
    registry.register_server(RAG_SERVER_ID, _rag_specs())
    registry.register_server(SEO_SERVER_ID, _seo_specs())
    return registry
