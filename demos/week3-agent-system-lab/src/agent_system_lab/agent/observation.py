"""Compress tool results into Observations while keeping evidence pointers."""

from __future__ import annotations

import uuid
from typing import Any, Protocol

from agent_system_lab.models import Observation, RawToolResult, ToolResult, utc_now_iso

PROFILE_FIELDS = ("customer_id", "customer_name", "industry", "country", "status")
ORDER_ITEM_FIELDS = ("order_id", "amount", "currency", "status", "created_at")
OPP_ITEM_FIELDS = (
    "opportunity_id",
    "name",
    "amount",
    "currency",
    "stage",
    "status",
)


def new_raw_result_id() -> str:
    return f"EVD-{uuid.uuid4().hex[:8]}"


def ensure_raw_result_id(result: ToolResult) -> str:
    if result.evidence_id:
        return result.evidence_id
    result.evidence_id = new_raw_result_id()
    return result.evidence_id


def extract_record_ids(tool_name: str, data: Any) -> list[str]:
    if not isinstance(data, dict):
        return []
    if tool_name == "customer.get_profile":
        customer_id = data.get("customer_id")
        return [str(customer_id)] if customer_id else []
    if tool_name == "order.list":
        return [
            str(item["order_id"])
            for item in data.get("items", [])
            if isinstance(item, dict) and item.get("order_id")
        ]
    if tool_name == "opportunity.list":
        return [
            str(item["opportunity_id"])
            for item in data.get("items", [])
            if isinstance(item, dict) and item.get("opportunity_id")
        ]
    if tool_name == "rag.search":
        return [
            str(item["doc_id"])
            for item in data.get("items", [])
            if isinstance(item, dict) and item.get("doc_id")
        ]
    if tool_name == "seo.analyze_page":
        page_id = data.get("page_id")
        return [str(page_id)] if page_id else []
    if tool_name == "seo.keyword_research":
        return [
            str(item["keyword_id"])
            for item in data.get("items", [])
            if isinstance(item, dict) and item.get("keyword_id")
        ]
    return []


def _pick(data: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: data[key] for key in keys if key in data}


def compress_fields(tool_name: str, data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    if tool_name == "customer.get_profile":
        return _pick(data, PROFILE_FIELDS)
    if tool_name == "order.list":
        items = [
            _pick(item, ORDER_ITEM_FIELDS)
            for item in data.get("items", [])
            if isinstance(item, dict)
        ]
        fields: dict[str, Any] = {"items": items}
        if "total" in data:
            fields["total"] = data["total"]
        return fields
    if tool_name == "opportunity.list":
        items = [
            _pick(item, OPP_ITEM_FIELDS)
            for item in data.get("items", [])
            if isinstance(item, dict)
        ]
        fields = {"items": items}
        if "total" in data:
            fields["total"] = data["total"]
        return fields
    if tool_name == "rag.search":
        items = [
            _pick(item, ("doc_id", "title", "snippet", "score"))
            for item in data.get("items", [])
            if isinstance(item, dict)
        ]
        fields = {"items": items}
        if "total" in data:
            fields["total"] = data["total"]
        if "query_text" in data:
            fields["query_text"] = data["query_text"]
        return fields
    if tool_name == "seo.analyze_page":
        return _pick(
            data,
            ("page_id", "url", "title", "meta_description", "headings", "word_count"),
        )
    if tool_name == "seo.keyword_research":
        items = [
            _pick(item, ("keyword_id", "keyword", "related", "covered_by_page_ids"))
            for item in data.get("items", [])
            if isinstance(item, dict)
        ]
        fields = {"items": items, "search_volume": data.get("search_volume")}
        if "total" in data:
            fields["total"] = data["total"]
        return fields
    return {}


def summarize(result: ToolResult, record_ids: list[str], fields: dict[str, Any]) -> str:
    if not result.success:
        code = result.error.code.value if result.error else "UNKNOWN"
        message = result.error.message if result.error else "tool failed"
        return f"{result.tool} 失败：{code} {message}"
    if result.tool == "customer.get_profile":
        name = fields.get("customer_name", "")
        status = fields.get("status", "")
        customer_id = fields.get("customer_id", "")
        return f"{name}（{customer_id}）状态为 {status}。"
    if result.tool == "order.list":
        if result.record_count == 0:
            return "日期窗内没有订单。这是空结果，不是查询失败。"
        total = 0.0
        for item in fields.get("items", []):
            total += float(item.get("amount") or 0)
        ids = ", ".join(record_ids)
        return f"查到 {result.record_count} 笔订单，金额合计 {total:.0f}。record_ids={ids}"
    if result.tool == "opportunity.list":
        if result.record_count == 0:
            return "没有符合过滤条件的商机。这是空结果，不是查询失败。"
        ids = ", ".join(record_ids)
        return f"查到 {result.record_count} 条商机。record_ids={ids}"
    if result.tool == "rag.search":
        if result.record_count == 0:
            return "本地文档库没有命中。这是空结果，不是查询失败。"
        ids = ", ".join(record_ids)
        return f"检索命中 {result.record_count} 篇文档。record_ids={ids}"
    if result.tool == "seo.analyze_page":
        return f"读取页面 {fields.get('page_id', '')}，标题 {fields.get('title', '')}。"
    if result.tool == "seo.keyword_research":
        if result.record_count == 0:
            return "本地关键词表没有匹配。这是空结果，不是查询失败。"
        ids = ", ".join(record_ids)
        return f"查到 {result.record_count} 条关键词。record_ids={ids}"
    if result.empty_result or result.record_count == 0:
        return f"{result.tool} 返回空结果，不是查询失败。"
    return f"{result.tool} 成功，record_count={result.record_count}。"


class ObservationProcessor(Protocol):
    def process(self, raw: ToolResult) -> Observation: ...


class RuleObservationProcessor:
    def process(self, raw: ToolResult) -> Observation:
        raw_result_id = ensure_raw_result_id(raw)
        if not raw.success:
            return Observation(
                tool=raw.tool,
                success=False,
                empty_result=False,
                record_count=0,
                record_ids=[],
                summary=summarize(raw, [], {}),
                fields={},
                raw_result_id=raw_result_id,
                error_code=None if raw.error is None else raw.error.code.value,
                error_message=None if raw.error is None else raw.error.message,
            )
        record_ids = extract_record_ids(raw.tool, raw.data)
        fields = compress_fields(raw.tool, raw.data)
        empty = bool(raw.empty_result or raw.record_count == 0)
        return Observation(
            tool=raw.tool,
            success=True,
            empty_result=empty,
            record_count=raw.record_count,
            record_ids=record_ids,
            summary=summarize(raw, record_ids, fields),
            fields=fields,
            raw_result_id=raw_result_id,
        )


def to_raw_record(
    result: ToolResult, *, trace_id: str, tenant_id: str
) -> RawToolResult:
    result_id = ensure_raw_result_id(result)
    return RawToolResult(
        result_id=result_id,
        trace_id=trace_id,
        tenant_id=tenant_id,
        tool_name=result.tool,
        success=result.success,
        record_count=result.record_count,
        source=result.source,
        data=result.data,
        error=None if result.error is None else result.error.model_dump(mode="json"),
        created_at=utc_now_iso(),
    )
