"""Run tasks, emit structured reports, Day5 verifier, Day4-compatible traces."""

from __future__ import annotations

import json
from typing import Any

from day5_evidence_verifier.paths import REPORTS_DIR, TRACES_DIR, ensure_import_paths
from day5_evidence_verifier.report import (
    apply_conflict_overlay,
    build_report,
    report_missing_record_ids,
    report_unsupported_order_claim,
)
from day5_evidence_verifier.reward_bridge import apply_day5_evidence_reward
from day5_evidence_verifier.verifier import verify_report

POLICY_VERSION = "reactive-v1-day5"
DEFAULT_TASKS = ["E001", "E017", "E008", "E028", "E031", "E029", "C001"]


def _run_crm_task(task_id: str) -> tuple[Any, Any, Any]:
    ensure_import_paths()
    from crm_eval.agent.loop import run_agent
    from crm_eval.evaluation.dataset import get_task
    from crm_eval.evaluation.metrics import score_task

    # C001 is a Day5-only conflict overlay on E017 observations
    source_id = "E017" if task_id == "C001" else task_id
    task = get_task(source_id)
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
    return task, result, scored


def run_task(
    task_id: str,
    *,
    persist: bool = True,
    negative: str | None = None,
) -> dict[str, Any]:
    ensure_import_paths()
    from day4_trace_reward.runner import run_task as day4_run
    from day4_trace_reward.trace import make_step, write_jsonl

    conflict_mode = task_id == "C001"
    task, result, scored = _run_crm_task(task_id)
    state = apply_conflict_overlay(result.state) if conflict_mode else result.state

    report = build_report(
        task=task, result=result, state=state, conflict_mode=conflict_mode
    )
    if negative == "missing_record_ids":
        report = report_missing_record_ids(report)
    elif negative == "unsupported":
        report = report_unsupported_order_claim(task.customer_id)

    verification = verify_report(
        report, state=state, error_type=result.error_type
    )

    # Day4 trace with same trace_id, evidence stub replaced
    day4 = day4_run(task.task_id if task_id != "C001" else "E017", persist=False)
    # Align trace_id: reuse crm_eval result.trace_id from this run (day4_run creates a new one)
    day4_reward = apply_day5_evidence_reward(
        day4["reward"],
        evidence_coverage=verification.evidence_coverage,
        verifier_passed=verification.passed,
    )

    rows: list[dict[str, Any]] = []
    for row in day4["rows"]:
        cloned = dict(row)
        cloned["trace_id"] = result.trace_id
        cloned["task_id"] = task_id
        cloned["policy_version"] = POLICY_VERSION
        rows.append(cloned)

    if rows:
        final = dict(rows[-1])
        obs = dict(final.get("observation") or {})
        obs["day5_report"] = report.as_dict()
        obs["day5_verification"] = verification.as_dict()
        obs["reward_breakdown"] = day4_reward
        final["observation"] = obs
        final["reward"] = day4_reward["total"]
        extra = dict(final.get("extra") or {})
        extra["day5"] = {
            "evidence_coverage": verification.evidence_coverage,
            "unsupported_claims": verification.unsupported_claims,
            "passed": verification.passed,
        }
        final["extra"] = extra
        rows[-1] = final
    else:
        rows.append(
            make_step(
                trace_id=result.trace_id,
                task_id=task_id,
                turn_index=0,
                policy_version=POLICY_VERSION,
                state_summary=f"intent={task.intent}; customer={task.customer_id}",
                action="final_answer",
                tool_name=None,
                arguments=None,
                observation={
                    "day5_report": report.as_dict(),
                    "day5_verification": verification.as_dict(),
                },
                reward=day4_reward["total"],
                termination_reason=day4.get("termination_reason"),
            )
        )

    out: dict[str, Any] = {
        "task_id": task_id,
        "trace_id": result.trace_id,
        "report": report.as_dict(),
        "verification": verification.as_dict(),
        "reward": day4_reward,
        "day4_reward_before": day4["reward"],
        "eval_passed": scored.passed,
        "negative": negative,
    }

    if persist:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        TRACES_DIR.mkdir(parents=True, exist_ok=True)
        suffix = f"_{negative}" if negative else ""
        report_path = REPORTS_DIR / f"{task_id}_{result.trace_id}{suffix}.json"
        report_path.write_text(
            json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        jsonl_path = TRACES_DIR / f"{task_id}_{result.trace_id}{suffix}.jsonl"
        write_jsonl(jsonl_path, rows)
        out["report_path"] = str(report_path)
        out["jsonl_path"] = str(jsonl_path)

    return out


def run_suite(task_ids: list[str] | None = None) -> dict[str, Any]:
    ids = task_ids or list(DEFAULT_TASKS)
    runs = [run_task(tid) for tid in ids]
    # Checkpoint negatives on E017
    negatives = [
        run_task("E017", negative="missing_record_ids"),
        run_task("E001", negative="unsupported"),
    ]
    coverages = [r["verification"]["evidence_coverage"] for r in runs]
    avg = sum(coverages) / len(coverages) if coverages else 0.0
    return {
        "runs": runs,
        "negatives": negatives,
        "average_evidence_coverage": round(avg, 4),
    }
