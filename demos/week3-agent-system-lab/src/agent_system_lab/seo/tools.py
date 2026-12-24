"""Read-only mock SEO tools. No live crawl and no real ranking data."""

from __future__ import annotations

from agent_system_lab.models import ToolErrorCode, ToolErrorPayload, ToolResult, utc_now_iso
from agent_system_lab.rag.corpus import keyword_by_id, keyword_by_text, page_by_id

SOURCE = "seo-mock-v1"


def analyze_page(page_id: str) -> ToolResult:
    page_id = (page_id or "").strip().upper()
    if not page_id:
        return ToolResult(
            success=False,
            tool="seo.analyze_page",
            source=SOURCE,
            timestamp=utc_now_iso(),
            error=ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="page_id is required for seo.analyze_page",
                retryable=False,
                field="page_id",
            ),
        )
    page = page_by_id(page_id)
    if page is None:
        return ToolResult(
            success=False,
            tool="seo.analyze_page",
            source=SOURCE,
            timestamp=utc_now_iso(),
            error=ToolErrorPayload(
                code=ToolErrorCode.NOT_FOUND,
                message=f"page not found: {page_id}",
                retryable=False,
                field="page_id",
            ),
        )
    return ToolResult(
        success=True,
        tool="seo.analyze_page",
        data=page,
        source=SOURCE,
        timestamp=utc_now_iso(),
        record_count=1,
        empty_result=False,
    )


def keyword_research(keyword: str | None = None, keyword_id: str | None = None) -> ToolResult:
    row = None
    if keyword_id:
        row = keyword_by_id(keyword_id.strip().upper())
        if row is None:
            return ToolResult(
                success=False,
                tool="seo.keyword_research",
                source=SOURCE,
                timestamp=utc_now_iso(),
                error=ToolErrorPayload(
                    code=ToolErrorCode.NOT_FOUND,
                    message=f"keyword not found: {keyword_id}",
                    retryable=False,
                    field="keyword_id",
                ),
            )
    elif keyword:
        row = keyword_by_text(keyword)
    else:
        return ToolResult(
            success=False,
            tool="seo.keyword_research",
            source=SOURCE,
            timestamp=utc_now_iso(),
            error=ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="keyword or keyword_id is required for seo.keyword_research",
                retryable=False,
                field="keyword",
            ),
        )
    items = [] if row is None else [row]
    return ToolResult(
        success=True,
        tool="seo.keyword_research",
        data={"items": items, "total": len(items), "search_volume": None},
        source=SOURCE,
        timestamp=utc_now_iso(),
        record_count=len(items),
        empty_result=len(items) == 0,
    )
