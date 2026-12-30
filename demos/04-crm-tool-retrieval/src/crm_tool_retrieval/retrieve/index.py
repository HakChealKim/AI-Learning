"""Build and persist the tool retrieval index."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from crm_tool_retrieval.paths import INDEX_DIR
from crm_tool_retrieval.registry.catalog import build_default_registry
from crm_tool_retrieval.retrieve.bm25 import BM25Retriever
from crm_tool_retrieval.retrieve.documents import build_bm25_document, build_embedding_text
from crm_tool_retrieval.retrieve.embedding import EmbeddingRetriever, default_embedding_provider
from crm_tool_retrieval.retrieve.tokenize import tokenize


def build_index() -> dict[str, Any]:
    registry = build_default_registry()
    tools = registry.list_tools()
    provider = default_embedding_provider()
    bm25 = BM25Retriever(tools)
    embedding = EmbeddingRetriever(tools, provider=provider)
    payload = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "tool_count": len(tools),
        "embedding_provider": provider.name,
        "embedding_is_standin": provider.is_standin,
        "tools": [
            {
                "tool_name": tool.tool_name,
                "bm25_document": build_bm25_document(tool),
                "bm25_tokens": tokenize(build_bm25_document(tool), extra_terms=tool.search_aliases),
                "embedding_text": build_embedding_text(tool),
            }
            for tool in tools
        ],
        "note": (
            "Embedding vectors come from hashing-standin-v1, a local stand-in, "
            "not a trained embedding model."
            if provider.is_standin
            else f"Embedding provider: {provider.name}"
        ),
    }
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    out = INDEX_DIR / "tool_index.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    # Keep retriever objects referenced so linters see they were constructed.
    payload["bm25_avgdl"] = round(bm25.avgdl, 4)
    payload["embedding_dim"] = len(embedding.vectors[0]) if embedding.vectors else 0
    payload["path"] = str(out)
    return payload
