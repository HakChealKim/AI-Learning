from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolRecord(BaseModel):
    tool_name: str
    description: str
    domain: str
    capabilities: list[str]
    intent_types: list[str]
    search_aliases: list[str]
    required_params: list[str]
    dependencies: list[str] = Field(default_factory=list)
    permissions: list[str]
    read_only: bool = True


class QueryPlan(BaseModel):
    original_query: str
    intent: str
    entities: dict[str, Any]
    capabilities: list[str]
    rewritten_query: str
    queries: list[dict[str, str]]
    inherited_from_context: bool = False
    generator: str = "rule-based-v1"


class ScoredTool(BaseModel):
    tool_name: str
    score: float
    rank: int
    source: str
    extras: dict[str, Any] = Field(default_factory=dict)


class InjectionRecord(BaseModel):
    tool_name: str
    reason: str
    kind: Literal["mandatory", "capability", "dependency"]


class PermissionDrop(BaseModel):
    tool_name: str
    reason: str
    missing_permissions: list[str]


class StageTrace(BaseModel):
    query_plan: QueryPlan
    embedding_provider: str
    embedding_is_standin: bool
    reranker: str
    bm25: list[ScoredTool] = Field(default_factory=list)
    embedding: list[ScoredTool] = Field(default_factory=list)
    rrf: list[ScoredTool] = Field(default_factory=list)
    candidates_before_protection: list[str] = Field(default_factory=list)
    injections: list[InjectionRecord] = Field(default_factory=list)
    permission_drops: list[PermissionDrop] = Field(default_factory=list)
    candidates_after_protection: list[str] = Field(default_factory=list)
    rerank: list[ScoredTool] = Field(default_factory=list)
    selected: list[str] = Field(default_factory=list)
    combination: list[str] = Field(default_factory=list)
    required_param_gaps: dict[str, list[str]] = Field(default_factory=dict)
    variant: str = "D"
    latency_ms: float = 0.0
    estimated_tokens: int = 0


class RetrievalResult(BaseModel):
    trace: StageTrace
    candidate_tools: list[str]
    selected_tools: list[str]
    candidate_count: int
    required_coverage_ready: bool = False
