"""Okapi BM25 retriever over tool documents."""

from __future__ import annotations

import math
from collections import Counter

from crm_tool_retrieval.config import load_retrieval_config
from crm_tool_retrieval.models import ScoredTool, ToolRecord
from crm_tool_retrieval.retrieve.documents import build_bm25_document
from crm_tool_retrieval.retrieve.tokenize import tokenize


class BM25Retriever:
    def __init__(
        self,
        tools: list[ToolRecord],
        *,
        k1: float | None = None,
        b: float | None = None,
    ) -> None:
        cfg = load_retrieval_config()
        self.k1 = float(k1 if k1 is not None else cfg.get("bm25_k1", 1.5))
        self.b = float(b if b is not None else cfg.get("bm25_b", 0.75))
        self.tool_names = [t.tool_name for t in tools]
        self.docs = [tokenize(build_bm25_document(t), extra_terms=t.search_aliases) for t in tools]
        self.doc_len = [len(d) or 1 for d in self.docs]
        self.avgdl = sum(self.doc_len) / max(len(self.doc_len), 1)
        self.df: Counter[str] = Counter()
        self.tf: list[Counter[str]] = []
        for doc in self.docs:
            counts = Counter(doc)
            self.tf.append(counts)
            self.df.update(counts.keys())
        self.n = len(self.docs)

    def _idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log((self.n - df + 0.5) / (df + 0.5) + 1.0)

    def search(self, query: str, top_k: int = 5) -> list[ScoredTool]:
        q_tokens = tokenize(query)
        scores: list[tuple[str, float]] = []
        for idx, name in enumerate(self.tool_names):
            score = 0.0
            dl = self.doc_len[idx]
            tf = self.tf[idx]
            for term in q_tokens:
                freq = tf.get(term, 0)
                if not freq:
                    continue
                denom = freq + self.k1 * (1.0 - self.b + self.b * dl / self.avgdl)
                score += self._idf(term) * (freq * (self.k1 + 1.0) / denom)
            scores.append((name, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        ranked: list[ScoredTool] = []
        for rank, (name, score) in enumerate(scores[:top_k], start=1):
            ranked.append(ScoredTool(tool_name=name, score=round(score, 6), rank=rank, source="bm25"))
        return ranked
