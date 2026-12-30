"""End-to-end retrieval pipeline. Records candidates and scores at every stage."""

from __future__ import annotations

import time
from typing import Any

from crm_tool_retrieval.config import default_permissions, load_retrieval_config
from crm_tool_retrieval.models import QueryPlan, RetrievalResult, ScoredTool, StageTrace
from crm_tool_retrieval.protect.recall import RecallProtector
from crm_tool_retrieval.query.generator import QueryGenerator
from crm_tool_retrieval.rank.reranker import RuleScoreReranker
from crm_tool_retrieval.rank.selector import ToolSelector
from crm_tool_retrieval.registry.catalog import ToolRegistry, build_default_registry
from crm_tool_retrieval.retrieve.bm25 import BM25Retriever
from crm_tool_retrieval.retrieve.embedding import EmbeddingRetriever, default_embedding_provider
from crm_tool_retrieval.retrieve.hybrid import HybridRetriever
from crm_tool_retrieval.retrieve.tokenize import tokenize


def estimate_tokens(text: str) -> int:
    # Deterministic stand-in: CJK chars + latin tokens. Not a model tokenizer bill.
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    latin = len(tokenize(text))
    return cjk + latin


class RetrievalEngine:
    def __init__(
        self,
        registry: ToolRegistry | None = None,
        reranker: RuleScoreReranker | None = None,
    ) -> None:
        self.registry = registry or build_default_registry()
        tools = self.registry.list_tools()
        self.query_generator = QueryGenerator()
        self.bm25 = BM25Retriever(tools)
        self.embedding_provider = default_embedding_provider()
        self.embedding = EmbeddingRetriever(tools, provider=self.embedding_provider)
        self.hybrid = HybridRetriever(self.bm25, self.embedding)
        self.protector = RecallProtector(self.registry)
        self.reranker = reranker or RuleScoreReranker()
        self.selector = ToolSelector()
        self.cfg = load_retrieval_config()

    def retrieve(
        self,
        query: str,
        *,
        history: list[dict[str, Any]] | None = None,
        permissions: list[str] | None = None,
        variant: str = "D",
        top_k: int | None = None,
    ) -> RetrievalResult:
        started = time.perf_counter()
        k = int(top_k if top_k is not None else self.cfg.get("top_k", 5))
        perms = list(permissions if permissions is not None else default_permissions())
        plan = self.query_generator.generate(query, history=history)
        variant = variant.upper()

        bm25_hits: list[ScoredTool] = []
        emb_hits: list[ScoredTool] = []
        rrf_hits: list[ScoredTool] = []
        injections = []
        drops = []
        rerank_hits: list[ScoredTool] = []
        selected: list[str] = []
        combination: list[str] = []
        gaps: dict[str, list[str]] = {}

        if variant == "A":
            emb_hits = self.embedding.search(plan.original_query, top_k=k)
            candidates = [h.tool_name for h in emb_hits]
            selected = list(candidates)
            combination = list(candidates)
        elif variant == "B":
            emb_hits = self.embedding.search(plan.rewritten_query, top_k=k)
            candidates = [h.tool_name for h in emb_hits]
            selected = list(candidates)
            combination = list(candidates)
        elif variant == "C":
            bm25_hits, emb_hits, rrf_hits = self.hybrid.search(
                plan.rewritten_query,
                top_k=k,
                bm25_query=plan.rewritten_query,
                embedding_query=plan.rewritten_query,
            )
            candidates = [h.tool_name for h in rrf_hits]
            selected = list(candidates)
            combination = list(candidates)
        else:
            bm25_hits, emb_hits, rrf_hits = self.hybrid.search(
                plan.rewritten_query,
                top_k=k,
                bm25_query=plan.rewritten_query,
                embedding_query=plan.rewritten_query,
            )
            before = [h.tool_name for h in rrf_hits]
            protected, injections, drops = self.protector.apply(before, plan, perms)
            prior = {h.tool_name: h.score for h in rrf_hits}
            rerank_hits = self.reranker.rerank(protected, plan, self.registry, prior_scores=prior)
            selected, combination, gaps = self.selector.select(rerank_hits, plan, self.registry)
            candidates = protected
            # Permission filter also applies to A/B/C candidate reporting for fairness
            # of "could this principal use the tool", recorded below for D only in
            # protection; A/B/C still drop unauthorized tools from selected.
        if variant in {"A", "B", "C"}:
            kept = []
            granted = set(perms)
            for name in candidates:
                tool = self.registry.get(name)
                if all(p in granted for p in tool.permissions):
                    kept.append(name)
            candidates = kept
            selected = [n for n in selected if n in kept]
            combination = list(selected)

        token_blob = plan.original_query + " " + " ".join(
            self.registry.get(n).description for n in candidates if n in self.registry
        )
        latency_ms = (time.perf_counter() - started) * 1000.0
        before_protection = [h.tool_name for h in (rrf_hits or emb_hits)]
        trace = StageTrace(
            query_plan=plan,
            embedding_provider=self.embedding_provider.name,
            embedding_is_standin=self.embedding_provider.is_standin,
            reranker=self.reranker.name,
            bm25=bm25_hits,
            embedding=emb_hits,
            rrf=rrf_hits,
            candidates_before_protection=before_protection,
            injections=injections,
            permission_drops=drops,
            candidates_after_protection=candidates if variant == "D" else candidates,
            rerank=rerank_hits,
            selected=selected,
            combination=combination,
            required_param_gaps=gaps,
            variant=variant,
            latency_ms=round(latency_ms, 4),
            estimated_tokens=estimate_tokens(token_blob),
        )
        return RetrievalResult(
            trace=trace,
            candidate_tools=candidates,
            selected_tools=selected,
            candidate_count=len(candidates),
        )


def retrieve_once(query: str, **kwargs: Any) -> RetrievalResult:
    return RetrievalEngine().retrieve(query, **kwargs)
