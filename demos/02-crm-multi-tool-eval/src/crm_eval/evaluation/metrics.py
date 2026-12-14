from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from crm_eval.agent.loop import AgentResult
from crm_eval.evaluation.dataset import EvalTask, GoldCall
from crm_eval.schemas import Status


@dataclass
class TaskScore:
    task_id: str
    passed: bool
    tool_selection_correct: bool
    parameter_correct: bool
    evidence_coverage: float
    tool_calls: int
    latency_ms: int
    category: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class SuiteMetrics:
    tool_selection_accuracy: float
    parameter_accuracy: float
    task_success_rate: float
    evidence_coverage: float
    average_tool_calls: float
    average_latency_ms: float
    total_tasks: int
    passed_tasks: list[str] = field(default_factory=list)
    failed_tasks: list[str] = field(default_factory=list)


def _args_match(gold: GoldCall, actual_args: dict[str, Any]) -> bool:
    for key, value in gold.required_args.items():
        if actual_args.get(key) != value:
            return False
    return True


def score_tool_selection(task: EvalTask, result: AgentResult) -> tuple[bool, bool]:
    """Return (selection_ok, params_ok) against gold call sequence (order-sensitive)."""
    actual = result.selected_calls
    gold = list(task.gold_calls)
    if len(actual) != len(gold):
        # Allow prefix equality for dynamic early-stop when gold is exact expected path
        if task.category == "dynamic" and len(actual) <= len(gold):
            selection_ok = all(
                a.tool_name == g.tool_name for a, g in zip(actual, gold[: len(actual)])
            )
            params_ok = selection_ok and all(
                _args_match(g, a.args) for a, g in zip(actual, gold[: len(actual)])
            )
            return selection_ok, params_ok
        return False, False
    selection_ok = all(a.tool_name == g.tool_name for a, g in zip(actual, gold))
    params_ok = selection_ok and all(
        _args_match(g, a.args) for a, g in zip(actual, gold)
    )
    return selection_ok, params_ok


def evidence_coverage(result: AgentResult) -> float:
    successful_tools = sum(
        1
        for name, val in (
            ("profile", result.state.profile),
            ("orders", result.state.orders),
            ("opportunities", result.state.opportunities),
        )
        if val is not None
    )
    if successful_tools == 0:
        return 1.0 if result.outcome == Status.FAILED else 0.0
    return min(1.0, len(result.evidence_ids) / successful_tools)


def score_task(task: EvalTask, result: AgentResult) -> TaskScore:
    selection_ok, params_ok = score_tool_selection(task, result)
    cov = evidence_coverage(result)

    if task.success_on_expected_failure:
        passed = (
            result.outcome == Status.FAILED
            and result.error_type == task.expect_error_type
            and selection_ok
        )
    elif task.expect_success:
        passed = result.outcome in {Status.SUCCESS, Status.DEGRADED} and (
            result.verification.passed if result.verification else True
        )
        # Prefer SUCCESS; DEGRADED only if verifier soft-fail is acceptable
        if result.outcome == Status.DEGRADED and result.verification:
            passed = result.verification.passed or (
                not result.verification.unsupported_claims
                and all(
                    v
                    for k, v in result.verification.checks.items()
                    if k.startswith("fact_") or k.endswith("_ok")
                )
            )
        # For success tasks also require selection mostly correct
        passed = bool(passed and selection_ok and params_ok)
        if result.verification and not result.verification.passed:
            # hard fail on unsupported claims
            if result.verification.unsupported_claims:
                passed = False
    else:
        passed = result.outcome == Status.FAILED and (
            task.expect_error_type is None or result.error_type == task.expect_error_type
        )

    return TaskScore(
        task_id=task.task_id,
        passed=bool(passed),
        tool_selection_correct=selection_ok,
        parameter_correct=params_ok,
        evidence_coverage=cov,
        tool_calls=len(result.selected_calls),
        latency_ms=result.latency_ms,
        category=task.category,
        details={
            "outcome": result.outcome.value,
            "error_type": result.error_type,
            "stop_reason": result.state.stop_reason,
            "summary": result.summary,
            "trace_id": result.trace_id,
            "verification": {
                "passed": result.verification.passed if result.verification else None,
                "checks": result.verification.checks if result.verification else {},
                "unsupported": result.verification.unsupported_claims
                if result.verification
                else [],
                "evidence_map": result.verification.evidence_map
                if result.verification
                else {},
            },
        },
    )


def aggregate(scores: list[TaskScore]) -> SuiteMetrics:
    n = len(scores) or 1
    passed = [s.task_id for s in scores if s.passed]
    failed = [s.task_id for s in scores if not s.passed]
    return SuiteMetrics(
        tool_selection_accuracy=sum(s.tool_selection_correct for s in scores) / n,
        parameter_accuracy=sum(s.parameter_correct for s in scores) / n,
        task_success_rate=len(passed) / n,
        evidence_coverage=sum(s.evidence_coverage for s in scores) / n,
        average_tool_calls=sum(s.tool_calls for s in scores) / n,
        average_latency_ms=sum(s.latency_ms for s in scores) / n,
        total_tasks=len(scores),
        passed_tasks=passed,
        failed_tasks=failed,
    )


def metrics_dict(metrics: SuiteMetrics) -> dict[str, Any]:
    return asdict(metrics)
