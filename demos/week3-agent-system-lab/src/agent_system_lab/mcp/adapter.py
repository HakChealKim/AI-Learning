"""Read-only adapters over mock CRM, RAG, and SEO tools. Does not copy gold datasets."""

from __future__ import annotations

from typing import Any

from crm_eval.config import resolve_fault_pack
from crm_eval.observability.trace import TraceCollector
from crm_eval.schemas import ErrorType, ToolError
from crm_eval.tools import invoke_tool
from crm_eval.tools.runtime import FaultInjector, ToolRuntime

from agent_system_lab.models import ToolErrorCode, ToolErrorPayload, ToolResult, utc_now_iso
from agent_system_lab.rag.tools import search_documents
from agent_system_lab.seo.tools import analyze_page, keyword_research

ERROR_MAP = {
    ErrorType.VALIDATION_ERROR: ToolErrorCode.INVALID_ARGUMENT,
    ErrorType.TIMEOUT: ToolErrorCode.TOOL_TIMEOUT,
    ErrorType.CONNECTION_ERROR: ToolErrorCode.TOOL_UNAVAILABLE,
    ErrorType.PERMISSION_ERROR: ToolErrorCode.PERMISSION_DENIED,
    ErrorType.NOT_FOUND: ToolErrorCode.NOT_FOUND,
    ErrorType.UNKNOWN: ToolErrorCode.TOOL_UNAVAILABLE,
}

CRM_TOOLS = {"customer.get_profile", "order.list", "opportunity.list"}
RAG_TOOLS = {"rag.search"}
SEO_TOOLS = {"seo.analyze_page", "seo.keyword_research"}


def _record_count(tool_name: str, data: Any) -> int:
    if data is None:
        return 0
    if tool_name == "customer.get_profile":
        return 1
    if isinstance(data, dict):
        if "total" in data:
            return int(data["total"])
        if "items" in data:
            return len(data["items"])
    return 1


class MockCrmAdapter:
    source = "crm-mock-v1"

    def __init__(self, *, fault_pack: str | None = None) -> None:
        self.fault_pack = fault_pack
        self.last_runtime_events: list[Any] = []

    def invoke(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_ms: int,
        max_retries: int,
        retryable_errors: list[ToolErrorCode],
    ) -> ToolResult:
        del timeout_ms  # mock runtime uses injected timeout faults, not wall clock
        tracer = TraceCollector(trace_id="ADAPTER", task_id="ADAPTER")
        retryable = []
        if ToolErrorCode.TOOL_TIMEOUT in retryable_errors:
            retryable.append("timeout")
        if ToolErrorCode.TOOL_UNAVAILABLE in retryable_errors:
            retryable.append("connection_error")
        runtime = ToolRuntime(
            tracer=tracer,
            fault_injector=FaultInjector(resolve_fault_pack(self.fault_pack)),
            max_retries=max_retries,
            retryable=tuple(retryable) or ("timeout", "connection_error"),
        )
        try:
            payload, evidence_id = invoke_tool(runtime, tool_name, arguments)
            data = payload.model_dump() if hasattr(payload, "model_dump") else payload
            count = _record_count(tool_name, data)
            self.last_runtime_events = list(tracer.events)
            attempts = max((event.attempt for event in tracer.events), default=1)
            return ToolResult(
                success=True,
                tool=tool_name,
                data=data,
                source=self.source,
                timestamp=utc_now_iso(),
                record_count=count,
                evidence_id=evidence_id,
                empty_result=count == 0,
                attempts=attempts,
            )
        except ToolError as exc:
            self.last_runtime_events = list(tracer.events)
            attempts = max((event.attempt for event in tracer.events), default=1)
            code = ERROR_MAP.get(exc.error_type, ToolErrorCode.TOOL_UNAVAILABLE)
            return ToolResult(
                success=False,
                tool=tool_name,
                data=None,
                source=self.source,
                timestamp=utc_now_iso(),
                record_count=0,
                error=ToolErrorPayload(
                    code=code,
                    message=exc.message,
                    retryable=exc.retryable,
                    field=exc.field,
                ),
                attempts=attempts,
            )


class CompositeAdapter:
    """Route CRM tools to demo02 mock MCP; RAG/SEO tools stay local and offline."""

    def __init__(self, *, fault_pack: str | None = None) -> None:
        self.crm = MockCrmAdapter(fault_pack=fault_pack)
        self.last_runtime_events: list[Any] = []

    def invoke(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_ms: int,
        max_retries: int,
        retryable_errors: list[ToolErrorCode],
    ) -> ToolResult:
        if tool_name in CRM_TOOLS:
            result = self.crm.invoke(
                tool_name=tool_name,
                arguments=arguments,
                timeout_ms=timeout_ms,
                max_retries=max_retries,
                retryable_errors=retryable_errors,
            )
            self.last_runtime_events = list(self.crm.last_runtime_events)
            return result
        self.last_runtime_events = []
        if tool_name == "rag.search":
            return search_documents(
                str(arguments.get("query_text") or ""),
                int(arguments.get("top_k") or 3),
            )
        if tool_name == "seo.analyze_page":
            return analyze_page(str(arguments.get("page_id") or ""))
        if tool_name == "seo.keyword_research":
            keyword = arguments.get("keyword")
            keyword_id = arguments.get("keyword_id")
            return keyword_research(
                None if keyword is None else str(keyword),
                None if keyword_id is None else str(keyword_id),
            )
        return ToolResult(
            success=False,
            tool=tool_name,
            error=ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message=f"Unknown tool {tool_name}",
                retryable=False,
            ),
        )
