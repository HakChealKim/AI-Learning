"""Replaceable reranker. Default is deterministic rules, not an LLM."""

from __future__ import annotations

from typing import Protocol

from crm_tool_retrieval.models import QueryPlan, ScoredTool, ToolRecord
from crm_tool_retrieval.registry.catalog import ToolRegistry


class Reranker(Protocol):
    name: str

    def rerank(
        self,
        candidates: list[str],
        plan: QueryPlan,
        registry: ToolRegistry,
        prior_scores: dict[str, float] | None = None,
    ) -> list[ScoredTool]:
        ...


class RuleScoreReranker:
    name = "rule-score-v1"

    def rerank(
        self,
        candidates: list[str],
        plan: QueryPlan,
        registry: ToolRegistry,
        prior_scores: dict[str, float] | None = None,
    ) -> list[ScoredTool]:
        prior_scores = prior_scores or {}
        scored: list[tuple[str, float, dict]] = []
        query = f"{plan.original_query} {plan.rewritten_query}".lower()
        for name in candidates:
            if name not in registry:
                continue
            tool: ToolRecord = registry.get(name)
            score = 0.0
            reasons: list[str] = []
            if plan.intent in tool.intent_types:
                score += 3.0
                reasons.append("intent_match")
            overlap = [c for c in tool.capabilities if c in plan.capabilities]
            if overlap:
                score += 1.5 * len(overlap)
                reasons.append("capability_overlap")
            alias_hits = [a for a in tool.search_aliases if a.lower() in query or a in plan.original_query]
            if alias_hits:
                score += 1.0
                reasons.append("alias_hit")
            if tool.read_only:
                score += 0.2
            else:
                score -= 0.5
                reasons.append("write_penalty")
            missing = [p for p in tool.required_params if p not in plan.entities]
            if missing:
                score -= 0.4 * len(missing)
                reasons.append("missing_params")
            else:
                score += 0.5
                reasons.append("params_ready")
            score += 0.1 * float(prior_scores.get(name, 0.0))
            scored.append((name, score, {"reasons": reasons, "missing_params": missing}))
        scored.sort(key=lambda item: (-item[1], item[0]))
        ranked: list[ScoredTool] = []
        for rank, (name, score, extras) in enumerate(scored, start=1):
            ranked.append(
                ScoredTool(
                    tool_name=name,
                    score=round(score, 6),
                    rank=rank,
                    source=self.name,
                    extras=extras,
                )
            )
        return ranked
