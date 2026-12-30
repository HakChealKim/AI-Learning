"""Metrics computed only from an actual retrieval run."""

from __future__ import annotations

from typing import Any


def _safe_div(num: float, den: float) -> float | None:
    if den == 0:
        return None
    return num / den


def recall_at_k(required: list[str], ranked: list[str], k: int) -> float | None:
    if not required:
        return None
    top = set(ranked[:k])
    return len(top.intersection(required)) / len(required)


def precision_at_k(required: list[str], optional: list[str], ranked: list[str], k: int) -> float | None:
    if k <= 0:
        return None
    relevant = set(required) | set(optional)
    top = ranked[:k]
    if not top:
        return 0.0
    return len([n for n in top if n in relevant]) / len(top)


def required_coverage(required: list[str], candidates: list[str]) -> float | None:
    if not required:
        return None
    return len(set(candidates).intersection(required)) / len(required)


def selection_accuracy(
    required: list[str],
    irrelevant: list[str],
    selected: list[str],
) -> float:
    selected_set = set(selected)
    if not set(required).issubset(selected_set):
        return 0.0
    if selected_set.intersection(irrelevant):
        return 0.0
    return 1.0


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def avg(key: str) -> float | None:
        vals = [r[key] for r in rows if r.get(key) is not None]
        if not vals:
            return None
        return sum(vals) / len(vals)

    e2e_vals = [r["e2e_success"] for r in rows if r.get("e2e_success") is not None]
    return {
        "n": len(rows),
        "recall_at_k": avg("recall_at_k"),
        "required_tool_coverage": avg("required_tool_coverage"),
        "precision_at_k": avg("precision_at_k"),
        "tool_selection_accuracy": avg("tool_selection_accuracy"),
        "estimated_tokens": avg("estimated_tokens"),
        "retrieval_latency_ms": avg("retrieval_latency_ms"),
        "e2e_task_success": (sum(e2e_vals) / len(e2e_vals)) if e2e_vals else None,
        "avg_candidate_count": avg("candidate_count"),
        "avg_selected_count": avg("selected_count"),
        "unavailable": _unavailable(rows),
    }


def _unavailable(rows: list[dict[str, Any]]) -> dict[str, str]:
    notes: dict[str, str] = {}
    if any(r.get("recall_at_k") is None for r in rows):
        notes["recall_at_k"] = "some questions have empty required_tools"
    if all(r.get("e2e_success") is None for r in rows):
        notes["e2e_task_success"] = "E2E adapter did not run"
    return notes
