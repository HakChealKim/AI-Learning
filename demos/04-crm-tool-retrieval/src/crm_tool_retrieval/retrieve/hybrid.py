"""BM25 + Embedding + Reciprocal Rank Fusion with candidate deduplication."""

from __future__ import annotations

from collections import defaultdict

from crm_tool_retrieval.config import load_retrieval_config
from crm_tool_retrieval.models import ScoredTool
from crm_tool_retrieval.retrieve.bm25 import BM25Retriever
from crm_tool_retrieval.retrieve.embedding import EmbeddingRetriever


class HybridRetriever:
    def __init__(
        self,
        bm25: BM25Retriever,
        embedding: EmbeddingRetriever,
        *,
        rrf_k: int | None = None,
    ) -> None:
        cfg = load_retrieval_config()
        self.bm25 = bm25
        self.embedding = embedding
        self.rrf_k = int(rrf_k if rrf_k is not None else cfg.get("rrf_k", 60))

    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        bm25_query: str | None = None,
        embedding_query: str | None = None,
    ) -> tuple[list[ScoredTool], list[ScoredTool], list[ScoredTool]]:
        # Fetch a wider pool so RRF has ranks to fuse, then cut to top_k after dedup.
        pool = max(top_k * 3, top_k)
        bm25_hits = self.bm25.search(bm25_query or query, top_k=pool)
        emb_hits = self.embedding.search(embedding_query or query, top_k=pool)
        fused = self.fuse(bm25_hits, emb_hits, top_k=top_k)
        return bm25_hits[:top_k], emb_hits[:top_k], fused

    def fuse(
        self,
        bm25_hits: list[ScoredTool],
        emb_hits: list[ScoredTool],
        top_k: int = 5,
    ) -> list[ScoredTool]:
        scores: dict[str, float] = defaultdict(float)
        ranks: dict[str, dict[str, int]] = defaultdict(dict)
        for hit in bm25_hits:
            scores[hit.tool_name] += 1.0 / (self.rrf_k + hit.rank)
            ranks[hit.tool_name]["bm25"] = hit.rank
        for hit in emb_hits:
            scores[hit.tool_name] += 1.0 / (self.rrf_k + hit.rank)
            ranks[hit.tool_name]["embedding"] = hit.rank
        ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        fused: list[ScoredTool] = []
        seen: set[str] = set()
        for name, score in ordered:
            if name in seen:
                continue
            seen.add(name)
            fused.append(
                ScoredTool(
                    tool_name=name,
                    score=round(score, 6),
                    rank=len(fused) + 1,
                    source="rrf",
                    extras={"component_ranks": ranks[name]},
                )
            )
            if len(fused) >= top_k:
                break
        return fused
