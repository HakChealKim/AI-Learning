"""Run the fixed 32-task suite and emit artifacts + experiment summary."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from crm_eval.agent.loop import run_agent
from crm_eval.config import ARTIFACTS_DIR
from crm_eval.evaluation.dataset import DATASET_VERSION, EVAL_DATASET
from crm_eval.evaluation.metrics import (
    aggregate,
    metrics_dict,
    score_task,
)
from crm_eval.schemas import tool_json_schemas


def run_suite(*, name: str = "baseline") -> dict[str, Any]:
    scores = []
    trajectories: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for task in EVAL_DATASET:
        result = run_agent(
            task_id=task.task_id,
            intent=task.intent,
            customer_id=task.customer_id,
            fault_pack=task.fault_pack,
            order_start=task.order_start,
            order_end=task.order_end,
            opportunity_status=task.opportunity_status,
            min_order_total_for_opps=task.min_order_total_for_opps,
            expected_facts=dict(task.expected_facts),
            persist_trace=True,
        )
        scored = score_task(task, result)
        scores.append(scored)
        traj = {
            "task_id": task.task_id,
            "category": task.category,
            "description": task.description,
            "selected_calls": [c.model_dump() for c in result.selected_calls],
            "gold_calls": [
                {"tool_name": g.tool_name, "required_args": g.required_args}
                for g in task.gold_calls
            ],
            "outcome": result.outcome.value,
            "summary": result.summary,
            "trace_id": result.trace_id,
            "steps_used": result.steps_used,
            "score": asdict(scored),
        }
        trajectories.append(traj)
        if not scored.passed:
            failures.append(traj)

    metrics = aggregate(scores)
    out = {
        "name": name,
        "dataset_version": DATASET_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tool_schemas": tool_json_schemas(),
        "metrics": metrics_dict(metrics),
        "trajectories": trajectories,
        "failures": failures,
    }

    eval_dir = ARTIFACTS_DIR / "evaluations"
    report_dir = ARTIFACTS_DIR / "reports"
    eval_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    eval_path = eval_dir / f"{name}.json"
    eval_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    fail_path = report_dir / f"{name}_failures.json"
    fail_path.write_text(
        json.dumps(failures, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    out["eval_path"] = str(eval_path)
    out["failures_path"] = str(fail_path)
    return out


def write_markdown_report(suite: dict[str, Any], path: Path) -> None:
    m = suite["metrics"]
    lines = [
        "# CRM Multi-Tool Agent Evaluation Report",
        "",
        f"- Dataset: `{suite['dataset_version']}`",
        f"- Run: `{suite['name']}` @ {suite['generated_at']}",
        "",
        "## Metrics",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Tool Selection Accuracy | {m['tool_selection_accuracy']:.2%} |",
        f"| Parameter Accuracy | {m['parameter_accuracy']:.2%} |",
        f"| Task Success Rate | {m['task_success_rate']:.2%} |",
        f"| Evidence Coverage | {m['evidence_coverage']:.2%} |",
        f"| Average Tool Calls | {m['average_tool_calls']:.2f} |",
        f"| Average Latency (ms) | {m['average_latency_ms']:.1f} |",
        f"| Passed | {len(m['passed_tasks'])}/{m['total_tasks']} |",
        "",
        "## Failed cases",
        "",
    ]
    if not suite["failures"]:
        lines.append("_None_")
    else:
        for f in suite["failures"]:
            lines.append(
                f"- `{f['task_id']}` ({f['category']}): {f['description']} → {f['outcome']}"
            )
            lines.append(f"  - summary: {f['summary']}")
    lines.extend(
        [
            "",
            "## Optimization suggestions",
            "",
            "1. Keep ReactivePolicy for regression; add LLM mode as a separate harness track.",
            "2. Expand holdout tasks beyond the fixed 32 to avoid overfitting tool-selection rules.",
            "3. When wiring real MCP, preserve schema + verifier; only replace tool executors.",
            "4. Track Invalid Retry Rate alongside timeout recovery when enabling fault packs in LLM mode.",
            "5. Strengthen verifier to reject any narrative claims not present in evidence_map.",
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CRM multi-tool evaluation runner")
    parser.add_argument("--name", default="baseline")
    args = parser.parse_args(argv)
    suite = run_suite(name=args.name)
    report_path = ARTIFACTS_DIR / "reports" / f"{args.name}_EXPERIMENT_REPORT.md"
    write_markdown_report(suite, report_path)
    m = suite["metrics"]
    print(f"dataset={suite['dataset_version']} tasks={m['total_tasks']}")
    print(f"tool_selection_accuracy={m['tool_selection_accuracy']:.2%}")
    print(f"parameter_accuracy={m['parameter_accuracy']:.2%}")
    print(f"task_success_rate={m['task_success_rate']:.2%}")
    print(f"evidence_coverage={m['evidence_coverage']:.2%}")
    print(f"average_tool_calls={m['average_tool_calls']:.2f}")
    print(f"average_latency_ms={m['average_latency_ms']:.1f}")
    print(f"failed={m['failed_tasks']}")
    print(f"saved={suite['eval_path']}")
    print(f"report={report_path}")


if __name__ == "__main__":
    main()
