"""Build Day5-shaped reports for mock RAG / SEO tool results."""

from __future__ import annotations

from agent_system_lab.models import (
    AnalysisReport,
    EvidenceItem,
    IntentLabel,
    IntentResult,
    ToolResult,
)

RAG_UNCERTAINTY = "检索为本地关键词重叠 stand-in，不是向量库，也不是真实搜索引擎。"
SEO_UNCERTAINTY = "本地 mock 页面与关键词表没有真实排名、流量、外链或搜索量，不得编造。"


def build_ragseo_report(
    *,
    intent: IntentResult,
    results: list[ToolResult],
) -> AnalysisReport:
    by_tool = {item.tool: item for item in results}
    evidence: list[EvidenceItem] = []
    uncertainties: list[str] = []
    next_actions: list[str] = []
    parts: list[str] = []
    empty_result = False

    search = by_tool.get("rag.search")
    page = by_tool.get("seo.analyze_page")
    keywords = by_tool.get("seo.keyword_research")

    if search and search.success:
        items = []
        if isinstance(search.data, dict):
            items = [item for item in search.data.get("items") or [] if isinstance(item, dict)]
        doc_ids = [str(item["doc_id"]) for item in items if item.get("doc_id")]
        query_text = ""
        if isinstance(search.data, dict):
            query_text = str(search.data.get("query_text") or intent.entities.get("query_text") or "")
        if search.record_count == 0:
            empty_result = True
            evidence.append(
                EvidenceItem(
                    claim=f"检索「{query_text}」没有命中文档。这是空结果，不是查询失败。",
                    source_tool="rag.search",
                    record_ids=[],
                )
            )
            parts.append("本地文档库无命中。")
        else:
            titles = "、".join(str(item.get("title") or item.get("doc_id")) for item in items)
            evidence.append(
                EvidenceItem(
                    claim=f"检索「{query_text}」命中 {search.record_count} 篇文档：{titles}。",
                    source_tool="rag.search",
                    record_ids=doc_ids,
                )
            )
            parts.append(f"检索命中 {search.record_count} 篇文档。")
        uncertainties.append(RAG_UNCERTAINTY)

    if page and page.success and isinstance(page.data, dict):
        page_id = str(page.data.get("page_id") or intent.entities.get("page_id") or "")
        title = str(page.data.get("title") or "")
        word_count = page.data.get("word_count")
        evidence.append(
            EvidenceItem(
                claim=f"页面 {page_id} 标题为 {title}，字数 {word_count}。",
                source_tool="seo.analyze_page",
                record_ids=[page_id] if page_id else [],
            )
        )
        parts.append(f"已读取页面 {page_id}。")
        if intent.entities.get("used_default_page"):
            uncertainties.append("用户未给出 page_id，页面分析落到默认 PAGE-001。")
        uncertainties.append(SEO_UNCERTAINTY)

    if keywords and keywords.success:
        items = []
        if isinstance(keywords.data, dict):
            items = [item for item in keywords.data.get("items") or [] if isinstance(item, dict)]
        kw_ids = [str(item["keyword_id"]) for item in items if item.get("keyword_id")]
        keyword = str(intent.entities.get("keyword") or intent.entities.get("keyword_id") or "")
        if keywords.record_count == 0:
            empty_result = True
            evidence.append(
                EvidenceItem(
                    claim=f"关键词「{keyword}」在本地表中没有记录。这是空结果，不是查询失败。",
                    source_tool="seo.keyword_research",
                    record_ids=[],
                )
            )
            parts.append("本地关键词表无匹配。")
        else:
            related = []
            for item in items:
                related.extend(str(word) for word in item.get("related") or [])
            related_text = "、".join(related) if related else "无"
            evidence.append(
                EvidenceItem(
                    claim=(
                        f"关键词「{items[0].get('keyword')}」对应 {', '.join(kw_ids)}，"
                        f"相关词：{related_text}。"
                    ),
                    source_tool="seo.keyword_research",
                    record_ids=kw_ids,
                )
            )
            parts.append(f"查到 {keywords.record_count} 条关键词记录。")
        uncertainties.append("本地关键词表没有真实搜索量，search_volume 为空。")
        if SEO_UNCERTAINTY not in uncertainties:
            uncertainties.append(SEO_UNCERTAINTY)

    if intent.intent == IntentLabel.RAG_SEARCH:
        next_actions.append("如需核对原文，用 DOC-* 回查本地文档库。")
    else:
        next_actions.append("如需核对原文，用 PAGE-* / KW-* 回查本地快照与关键词表。")

    if not parts:
        parts.append("未形成 RAG / SEO 结论。")

    return AnalysisReport(
        conclusion=" ".join(parts),
        evidence=evidence,
        uncertainties=uncertainties,
        next_actions=next_actions,
        confidence=1.0,
        empty_result=empty_result,
        query_failed=False,
    )
