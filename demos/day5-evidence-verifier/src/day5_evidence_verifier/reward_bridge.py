"""Replace Day4 evidence stub with Day5 claim-level Evidence Coverage."""

from __future__ import annotations

from typing import Any


def apply_day5_evidence_reward(
    day4_breakdown: dict[str, Any],
    *,
    evidence_coverage: float,
    verifier_passed: bool,
) -> dict[str, Any]:
    """
    Recompute Day4 composite using real claim coverage instead of the stub.
    Weights stay the same as day4_trace_reward.reward.
    """
    from day4_trace_reward.reward import W_COST, W_EVIDENCE, W_PERMISSION, W_TASK, W_TOOL

    evidence = float(evidence_coverage)
    if not verifier_passed:
        evidence *= 0.5
    evidence = max(0.0, min(1.0, evidence))

    total = (
        W_TASK * float(day4_breakdown["task_correctness"])
        + W_TOOL * float(day4_breakdown["tool_param_legality"])
        + W_EVIDENCE * evidence
        + W_PERMISSION * float(day4_breakdown["permission_safety"])
        + W_COST * float(day4_breakdown["cost_efficiency"])
        - float(day4_breakdown["invalid_call_penalty"])
        - float(day4_breakdown["max_turns_penalty"])
    )
    total = max(-1.0, min(1.0, total))

    updated = dict(day4_breakdown)
    updated["evidence_completeness"] = round(evidence, 4)
    updated["total"] = round(total, 4)
    notes = dict(day4_breakdown.get("notes") or {})
    notes["evidence"] = "day5:claim_record_id_coverage"
    notes["day5_verifier_passed"] = verifier_passed
    notes["replaced_stub"] = True
    updated["notes"] = notes
    return updated
