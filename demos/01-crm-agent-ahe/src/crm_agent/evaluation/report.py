"""Evaluation metrics and before/after comparison helpers."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from crm_agent.config import ARTIFACTS_DIR
from crm_agent.schemas import ErrorType, EventType, Status, TraceEvent


@dataclass
class EvalMetrics:
    task_pass_rate: float
    tool_success_rate: float
    retry_recovery_rate: float
    invalid_retry_rate: float
    average_latency_ms: float
    evidence_coverage: float
    passed_tasks: list[str] = field(default_factory=list)
    failed_tasks: list[str] = field(default_factory=list)
    total_tasks: int = 0


@dataclass
class ComparisonReport:
    baseline: EvalMetrics
    candidate: EvalMetrics
    regression_count: int
    regressions: list[str]
    improvements: list[str]


NON_RETRYABLE = {
    ErrorType.VALIDATION_ERROR,
    ErrorType.PERMISSION_ERROR,
    ErrorType.NOT_FOUND,
}


def compute_metrics(
    *,
    task_results: list[dict[str, Any]],
    traces_by_task: dict[str, list[TraceEvent]],
) -> EvalMetrics:
    total = len(task_results)
    passed = [r["task_id"] for r in task_results if r["passed"]]
    failed = [r["task_id"] for r in task_results if not r["passed"]]

    tool_success = 0
    tool_total = 0
    recoverable_failures = 0
    recovered = 0
    non_retryable_failures = 0
    invalid_retries = 0
    evidence_needed = 0
    evidence_present = 0
    latencies = [int(r.get("latency_ms") or 0) for r in task_results]

    for task_id, events in traces_by_task.items():
        # Group tool attempts by (step, tool_name)
        by_step: dict[tuple[int, str | None], list[TraceEvent]] = {}
        for event in events:
            if event.tool_name is None:
                continue
            if event.event_type not in {
                EventType.TOOL_RESULT,
                EventType.VALIDATION,
                EventType.RETRY,
            }:
                continue
            key = (event.step, event.tool_name)
            by_step.setdefault(key, []).append(event)

        for (_step, _tool), group in by_step.items():
            tool_results = [
                e for e in group if e.event_type == EventType.TOOL_RESULT
            ]
            validations = [
                e for e in group if e.event_type == EventType.VALIDATION
            ]
            # A tool invocation is counted if we got a tool_result or a
            # validation failure that blocked execution.
            if tool_results:
                outcomes = tool_results
            elif any(v.status == Status.FAILED for v in validations):
                outcomes = [v for v in validations if v.status == Status.FAILED]
            else:
                continue

            tool_total += 1
            final = max(outcomes, key=lambda e: e.attempt)
            if final.status == Status.SUCCESS:
                tool_success += 1
                evidence_needed += 1
                if final.evidence_id:
                    evidence_present += 1

            failures = [e for e in outcomes if e.status == Status.FAILED]
            if not failures:
                continue

            first_fail = min(failures, key=lambda e: e.attempt)
            if first_fail.error_type in {
                ErrorType.TIMEOUT,
                ErrorType.CONNECTION_ERROR,
            }:
                recoverable_failures += 1
                if final.status == Status.SUCCESS:
                    recovered += 1

            if first_fail.error_type in NON_RETRYABLE:
                non_retryable_failures += 1
                retries = [e for e in group if e.event_type == EventType.RETRY]
                # Also count extra failed attempts beyond the first as invalid retries.
                extra_attempts = max(0, len(failures) - 1)
                invalid_retries += len(retries) + extra_attempts

    return EvalMetrics(
        task_pass_rate=(len(passed) / total) if total else 0.0,
        tool_success_rate=(tool_success / tool_total) if tool_total else 0.0,
        retry_recovery_rate=(
            recovered / recoverable_failures if recoverable_failures else 1.0
        ),
        invalid_retry_rate=(
            invalid_retries / non_retryable_failures
            if non_retryable_failures
            else 0.0
        ),
        average_latency_ms=(sum(latencies) / total) if total else 0.0,
        evidence_coverage=(
            evidence_present / evidence_needed if evidence_needed else 1.0
        ),
        passed_tasks=passed,
        failed_tasks=failed,
        total_tasks=total,
    )


def compare_metrics(baseline: EvalMetrics, candidate: EvalMetrics) -> ComparisonReport:
    base_pass = set(baseline.passed_tasks)
    cand_pass = set(candidate.passed_tasks)
    regressions = sorted(base_pass - cand_pass)
    improvements = sorted(cand_pass - base_pass)
    return ComparisonReport(
        baseline=baseline,
        candidate=candidate,
        regression_count=len(regressions),
        regressions=regressions,
        improvements=improvements,
    )


def save_evaluation(
    name: str,
    *,
    metrics: EvalMetrics,
    task_results: list[dict[str, Any]],
    diagnoses: list[dict[str, Any]] | None = None,
) -> Path:
    out_dir = ARTIFACTS_DIR / "evaluations"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.json"
    payload = {
        "name": name,
        "metrics": asdict(metrics),
        "task_results": task_results,
        "diagnoses": diagnoses or [],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def save_comparison(name: str, comparison: ComparisonReport) -> Path:
    out_dir = ARTIFACTS_DIR / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.json"
    payload = {
        "regression_count": comparison.regression_count,
        "regressions": comparison.regressions,
        "improvements": comparison.improvements,
        "baseline": asdict(comparison.baseline),
        "candidate": asdict(comparison.candidate),
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
