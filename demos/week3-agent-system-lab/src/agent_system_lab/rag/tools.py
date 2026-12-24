"""Deterministic keyword-overlap search. This is a rule stand-in, not a vector DB."""

from __future__ import annotations

from typing import Any

from agent_system_lab.models import ToolErrorCode, ToolErrorPayload, ToolResult, utc_now_iso
from agent_system_lab.rag.corpus import documents

SOURCE = "rag-mock-v1"


def _tokens(text: str) -> list[str]:
    cleaned = "".join(char.lower() if char.isalnum() or "\u4e00" <= char <= "\u9fff" else " " for char in text)
    parts = [part for part in cleaned.split() if part]
    grams: list[str] = []
    for part in parts:
        grams.append(part)
        if any("\u4e00" <= char <= "\u9fff" for char in part) and len(part) >= 2:
            grams.extend(part[index : index + 2] for index in range(len(part) - 1))
    return grams


def search_documents(query_text: str, top_k: int = 3) -> ToolResult:
    query = (query_text or "").strip()
    if not query:
        return ToolResult(
            success=False,
            tool="rag.search",
            source=SOURCE,
            timestamp=utc_now_iso(),
            error=ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="query_text is required for rag.search",
                retryable=False,
                field="query_text",
            ),
        )
    query_tokens = set(_tokens(query))
    scored: list[tuple[int, dict[str, Any]]] = []
    for doc in documents():
        haystack = f"{doc['title']} {doc['body']}"
        hay_tokens = set(_tokens(haystack))
        score = len(query_tokens & hay_tokens)
        if query in haystack:
            score += 2
        if score > 0:
            scored.append(
                (
                    score,
                    {
                        "doc_id": doc["doc_id"],
                        "title": doc["title"],
                        "snippet": doc["body"][:80],
                        "score": score,
                    },
                )
            )
    scored.sort(key=lambda item: (-item[0], item[1]["doc_id"]))
    limit = max(1, int(top_k or 3))
    items = [item[1] for item in scored[:limit]]
    return ToolResult(
        success=True,
        tool="rag.search",
        data={"query_text": query, "items": items, "total": len(items)},
        source=SOURCE,
        timestamp=utc_now_iso(),
        record_count=len(items),
        empty_result=len(items) == 0,
    )
