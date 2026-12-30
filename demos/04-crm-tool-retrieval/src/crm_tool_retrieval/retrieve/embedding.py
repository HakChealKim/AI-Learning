"""Embedding retriever. Provider is replaceable. Default is a labeled stand-in."""

from __future__ import annotations

import hashlib
import math
from typing import Protocol

from crm_tool_retrieval.config import load_retrieval_config
from crm_tool_retrieval.models import ScoredTool, ToolRecord
from crm_tool_retrieval.retrieve.documents import build_embedding_text
from crm_tool_retrieval.retrieve.tokenize import tokenize


class EmbeddingProvider(Protocol):
    name: str
    is_standin: bool

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class HashingStandinEmbedding:
    """Local hashing stand-in. Not a trained embedding model."""

    name = "hashing-standin-v1"
    is_standin = True

    def __init__(self, dim: int | None = None) -> None:
        cfg = load_retrieval_config()
        self.dim = int(dim if dim is not None else cfg.get("embedding_dim", 128))

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in tokenize(text):
            digest = hashlib.md5(token.encode("utf-8")).hexdigest()
            idx = int(digest[:8], 16) % self.dim
            sign = 1.0 if int(digest[8:10], 16) % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


class EmbeddingRetriever:
    def __init__(
        self,
        tools: list[ToolRecord],
        provider: EmbeddingProvider | None = None,
    ) -> None:
        self.provider = provider or HashingStandinEmbedding()
        self.tools = tools
        self.tool_names = [t.tool_name for t in tools]
        self.texts = [build_embedding_text(t) for t in tools]
        self.vectors = self.provider.embed(self.texts)

    def search(self, query: str, top_k: int = 5) -> list[ScoredTool]:
        q_vec = self.provider.embed([query])[0]
        scored = [
            (name, cosine(q_vec, vec))
            for name, vec in zip(self.tool_names, self.vectors, strict=True)
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        ranked: list[ScoredTool] = []
        source = f"embedding:{self.provider.name}"
        for rank, (name, score) in enumerate(scored[:top_k], start=1):
            ranked.append(
                ScoredTool(
                    tool_name=name,
                    score=round(float(score), 6),
                    rank=rank,
                    source=source,
                    extras={
                        "embedding_provider": self.provider.name,
                        "embedding_is_standin": self.provider.is_standin,
                    },
                )
            )
        return ranked


def default_embedding_provider() -> EmbeddingProvider:
    cfg = load_retrieval_config()
    name = str(cfg.get("embedding_provider") or "hashing-standin-v1")
    if name != "hashing-standin-v1":
        # Unknown providers fall back to the labeled stand-in. A real API adapter
        # can be injected later through EmbeddingProvider.
        return HashingStandinEmbedding()
    return HashingStandinEmbedding()
