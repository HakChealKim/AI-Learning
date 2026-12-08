"""Run the fixed dataset, diagnose failures, and compare harness versions."""

from __future__ import annotations

import argparse
import json
from typing import Any, Callable

from crm_agent.agent import run_deterministic
from crm_agent.config import ARTIFACTS_DIR
from crm_agent.evaluation.dataset import (
    DATASET_VERSION,
    EVAL_DATASET,
    EvalTask,
    outcome_matches,
)
from crm_agent.evaluation.failure_analyzer import analyze_failure, write_report
from crm_agent.evaluation.report import (
    compare_metrics,
    compute_metrics,
    save_comparison,
    save_evaluation,
)
from crm_agent.observability.trace_store import TraceStore
from crm_agent.schemas import AnalysisResult


def _noop_sleep(_seconds: float) -> None:
    return None


def run_task(
    task: EvalTask,
    *,
    retry_overrides: dict[str, Any] | None = None,
    sleep: Callable[[float], None] = _noop_sleep,
) -> AnalysisResult:
    return run_deterministic(
        task_id=task.task_id,
        intent=task.intent,
        customer_id=task.customer_id,
        fault_pack=task.fault_pack,
        order_start=task.order_start,
        order_end=task.order_end,
        opportunity_status=task.opportunity_status,
        retry_overrides=retry_overrides,
        persist_trace=True,
        sleep=sleep,
    )


def evaluate_dataset(
    *,
    name: str = "baseline",
    retry_overrides: dict[str, Any] | None = None,
    sleep: Callable[[float], None] = _noop_sleep,
    write_diagnoses: bool = True,
) -> dict[str, Any]:
    store = TraceStore()
    task_results: list[dict[str, Any]] = []
    traces_by_task: dict[str, list] = {}
    diagnoses: list[dict[str, Any]] = []

    for task in EVAL_DATASET:
        result = run_task(task, retry_overrides=retry_overrides, sleep=sleep)
        passed = outcome_matches(task, result.outcome)
        if passed and task.expected_error_type is not None:
            passed = result.error_type == task.expected_error_type
        if (
            not passed
            and task.expected_outcome == "failed"
            and result.outcome.value == "failed"
            and task.expected_error_type is None
        ):
            passed = True

        # T006/T007/T008/T009 expect specific failed outcomes.
        if task.expected_outcome == "failed":
            passed = (
                result.outcome.value == "failed"
                and (
                    task.expected_error_type is None
                    or result.error_type == task.expected_error_type
                )
            )

        row = {
            "task_id": task.task_id,
            "description": task.description,
            "passed": passed,
            "outcome": result.outcome.value,
            "expected_outcome": task.expected_outcome,
            "error_type": result.error_type.value if result.error_type else None,
            "latency_ms": result.latency_ms,
            "trace_id": result.trace_id,
            "summary": result.summary,
        }
        task_results.append(row)
        traces_by_task[task.task_id] = store.load(result.trace_id)

        if result.outcome.value != "success" and write_diagnoses:
            report = analyze_failure(result)
            diagnoses.append(report)
            write_report(
                report,
                ARTIFACTS_DIR / "reports" / f"{name}_{task.task_id}_diagnosis.yaml",
            )

    metrics = compute_metrics(
        task_results=task_results, traces_by_task=traces_by_task
    )
    path = save_evaluation(
        name, metrics=metrics, task_results=task_results, diagnoses=diagnoses
    )
    return {
        "name": name,
        "dataset_version": DATASET_VERSION,
        "metrics": metrics,
        "task_results": task_results,
        "path": str(path),
        "diagnoses": diagnoses,
    }


def run_compare_demo() -> dict[str, Any]:
    """
    Demonstrate regression detection:
    1) baseline with normal retry
    2) broken harness that disables timeout retries
    3) restored harness (rollback)
    """
    baseline = evaluate_dataset(name="baseline")
    broken = evaluate_dataset(
        name="broken_no_timeout_retry",
        retry_overrides={"retryable_errors": ["connection_error"]},
    )
    restored = evaluate_dataset(name="restored")

    comparison = compare_metrics(baseline["metrics"], broken["metrics"])
    cmp_path = save_comparison("baseline_vs_broken", comparison)
    restore_cmp = compare_metrics(broken["metrics"], restored["metrics"])
    restore_path = save_comparison("broken_vs_restored", restore_cmp)

    summary = {
        "baseline_pass_rate": baseline["metrics"].task_pass_rate,
        "broken_pass_rate": broken["metrics"].task_pass_rate,
        "restored_pass_rate": restored["metrics"].task_pass_rate,
        "regressions_when_broken": comparison.regressions,
        "regression_count": comparison.regression_count,
        "improvements_after_rollback": restore_cmp.improvements,
        "comparison_path": str(cmp_path),
        "restore_comparison_path": str(restore_path),
    }
    summary_path = ARTIFACTS_DIR / "reports" / "compare_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    summary["summary_path"] = str(summary_path)
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CRM AHE evaluation runner")
    parser.add_argument("--baseline", action="store_true", help="Run baseline eval")
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Run baseline vs broken retry vs rollback demo",
    )
    parser.add_argument("--name", default="baseline", help="Evaluation run name")
    args = parser.parse_args(argv)

    if args.compare:
        summary = run_compare_demo()
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return

    if args.baseline or True:
        result = evaluate_dataset(name=args.name)
        metrics = result["metrics"]
        print(f"dataset={result['dataset_version']} name={result['name']}")
        print(f"task_pass_rate={metrics.task_pass_rate:.2%}")
        print(f"tool_success_rate={metrics.tool_success_rate:.2%}")
        print(f"retry_recovery_rate={metrics.retry_recovery_rate:.2%}")
        print(f"invalid_retry_rate={metrics.invalid_retry_rate:.2f}")
        print(f"average_latency_ms={metrics.average_latency_ms:.1f}")
        print(f"evidence_coverage={metrics.evidence_coverage:.2%}")
        print(f"passed={metrics.passed_tasks}")
        print(f"failed={metrics.failed_tasks}")
        print(f"saved={result['path']}")


if __name__ == "__main__":
    main()
