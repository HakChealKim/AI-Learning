"""Structured final answer required by Day5 / §4.4."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class EvidenceItem:
    claim: str
    source_tool: str
    record_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisReport:
    conclusion: str
    evidence: list[EvidenceItem] = field(default_factory=list)
    uncertainties: list[str] = field(default_factory=list)
    next_actions: list[str] = field(default_factory=list)
    confidence: float = 1.0
    empty_result: bool = False
    query_failed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "conclusion": self.conclusion,
            "evidence": [e.as_dict() for e in self.evidence],
            "uncertainties": list(self.uncertainties),
            "next_actions": list(self.next_actions),
            "confidence": self.confidence,
            "empty_result": self.empty_result,
            "query_failed": self.query_failed,
        }
