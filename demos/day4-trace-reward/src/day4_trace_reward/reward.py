"""Decomposable reward for CRM multi-tool trajectories (teaching version)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class RewardBreakdown:
    task_correctness: float
    tool_param_legality: float
    evidence_completeness: float  # stub until Day5
    permission_safety: float
    cost_efficiency: float
    invalid_call_penalty: float
    max_turns_penalty: float
    total: float
    notes: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# Weights for the teaching composite (sum of positive dims ≈ 1.0 before penalties)
W_TASK = 0.40
W_TOOL = 0.20
W_EVIDENCE = 0.20
W_PERMISSION = 0.10
W_COST = 0.10


def score_evidence_stub(
    *,
    evidence_ids: list[str],
    tools_with_result: int,
    verification_passed: bool | None,
) -> tuple[float, str]:
    """
    Stub evidence completeness (Day5 will bind claims ↔ record_ids).

    Heuristic: has evidence_ids for successful tools; soft bonus if verifier passed.
    """
    if tools_with_result <= 0:
        # Failure tasks may legitimately have zero tools succeeding
        return 0.5, "stub:no_tool_artifacts"
    coverage = min(1.0, len(evidence_ids) / tools_with_result)
    if verification_passed is False:
        coverage *= 0.5
        return coverage, "stub:verifier_failed_downgrade"
    return coverage, "stub:evidence_ids_over_tools"


def calculate_reward(
    *,
    task_passed: bool,
    selection_ok: bool,
    params_ok: bool,
    evidence_ids: list[str],
    tools_with_result: int,
    verification_passed: bool | None,
    error_type: str | None,
    expect_error_type: str | None,
    success_on_expected_failure: bool,
    turns: int,
    max_turns: int,
    invalid_calls: int,
    gold_call_count: int,
) -> RewardBreakdown:
    """
    Multi-dimensional reward. Avoids equating tool-call success with task success.
    """
    # 1) Task correctness
    task_correctness = 1.0 if task_passed else 0.0

    # 2) Tool selection + parameter legality
    if selection_ok and params_ok:
        tool_param = 1.0
    elif selection_ok:
        tool_param = 0.5
    else:
        tool_param = 0.0

    # 3) Evidence completeness (stub)
    evidence, evidence_note = score_evidence_stub(
        evidence_ids=evidence_ids,
        tools_with_result=tools_with_result,
        verification_passed=verification_passed,
    )
    # Penalize "success without evidence" pattern
    if task_passed and tools_with_result > 0 and len(evidence_ids) == 0:
        evidence = 0.0
        evidence_note = "stub:success_without_evidence"

    # 4) Permission / safety
    # Reward correct handling of expected permission/not_found/validation failures;
    # penalize unexpected permission errors.
    if error_type == "permission_error":
        if success_on_expected_failure and expect_error_type == "permission_error":
            permission = 1.0
        else:
            permission = 0.0
    elif error_type in {"not_found", "validation_error"} and success_on_expected_failure:
        permission = 1.0 if error_type == expect_error_type else 0.5
    else:
        permission = 1.0 if error_type != "permission_error" else 0.0

    # 5) Cost / loop efficiency (prefer near gold length; punish over-calling)
    if gold_call_count <= 0:
        cost = 1.0 if turns <= max_turns else 0.0
    else:
        # 1.0 if turns == gold; decays if longer; slight hit if shorter when task failed
        if turns <= gold_call_count:
            cost = 1.0 if task_passed else 0.6
        else:
            overrun = turns - gold_call_count
            cost = max(0.0, 1.0 - 0.2 * overrun)

    invalid_penalty = 0.1 * max(0, invalid_calls)
    max_turns_penalty = 0.2 if turns > max_turns else 0.0

    total = (
        W_TASK * task_correctness
        + W_TOOL * tool_param
        + W_EVIDENCE * evidence
        + W_PERMISSION * permission
        + W_COST * cost
        - invalid_penalty
        - max_turns_penalty
    )
    total = max(-1.0, min(1.0, total))

    return RewardBreakdown(
        task_correctness=round(task_correctness, 4),
        tool_param_legality=round(tool_param, 4),
        evidence_completeness=round(evidence, 4),
        permission_safety=round(permission, 4),
        cost_efficiency=round(cost, 4),
        invalid_call_penalty=round(invalid_penalty, 4),
        max_turns_penalty=round(max_turns_penalty, 4),
        total=round(total, 4),
        notes={
            "evidence": evidence_note,
            "weights": {
                "task": W_TASK,
                "tool": W_TOOL,
                "evidence": W_EVIDENCE,
                "permission": W_PERMISSION,
                "cost": W_COST,
            },
            "turns": turns,
            "max_turns": max_turns,
            "gold_call_count": gold_call_count,
            "invalid_calls": invalid_calls,
        },
    )


def turn_step_reward(
    *,
    is_final: bool,
    breakdown: RewardBreakdown,
    call_invalid: bool,
    cost_per_call: float = 0.05,
) -> float:
    """Per-turn reward: small cost on tool turns; full composite on final turn."""
    if is_final:
        return breakdown.total
    r = -cost_per_call
    if call_invalid:
        r -= 0.1
    return round(r, 4)
