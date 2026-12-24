"""Fixed RAG / SEO tasks. Does not replace the CRM 32-task gold set."""

from __future__ import annotations

from dataclasses import dataclass


DATASET_VERSION = "2026-12-24.ragseo.v1"


@dataclass(frozen=True)
class RagSeoTask:
    task_id: str
    query: str
    expect_intent: str
    expect_tools: tuple[str, ...]
    expect_error: str | None = None
    expect_record_prefix: str | None = None
    expect_empty: bool = False
    expect_query_failed: bool = False


RAGSEO_DATASET: tuple[RagSeoTask, ...] = (
    RagSeoTask(
        task_id="R001",
        query="请检索文档：退货政策",
        expect_intent="RAG_SEARCH",
        expect_tools=("rag.search",),
        expect_record_prefix="DOC-",
    ),
    RagSeoTask(
        task_id="R002",
        query="请检索文档：量子纠缠烹饪",
        expect_intent="RAG_SEARCH",
        expect_tools=("rag.search",),
        expect_empty=True,
    ),
    RagSeoTask(
        task_id="R003",
        query="请做一次 RAG 文档搜索",
        expect_intent="RAG_SEARCH",
        expect_tools=(),
        expect_error="INVALID_ARGUMENT",
        expect_query_failed=True,
    ),
    RagSeoTask(
        task_id="S001",
        query="请分析网站内容 PAGE-001",
        expect_intent="SEO_ANALYSIS",
        expect_tools=("seo.analyze_page",),
        expect_record_prefix="PAGE-",
    ),
    RagSeoTask(
        task_id="S002",
        query="请分析网站内容 PAGE-999",
        expect_intent="SEO_ANALYSIS",
        expect_tools=("seo.analyze_page",),
        expect_error="NOT_FOUND",
        expect_query_failed=True,
    ),
    RagSeoTask(
        task_id="S003",
        query="请做 SEO 关键词研究：退货政策",
        expect_intent="SEO_ANALYSIS",
        expect_tools=("seo.keyword_research",),
        expect_record_prefix="KW-",
    ),
)
