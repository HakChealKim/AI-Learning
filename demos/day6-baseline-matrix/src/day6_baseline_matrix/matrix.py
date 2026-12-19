"""Run Prompt-only vs rules on a shared task slice and aggregate metrics."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from day6_baseline_matrix.paths import REPORTS_DIR, ensure_import_paths
from day6_baseline_matrix.policies import PROMPT_ONLY_SYSTEM, get_selector

# ≥10 tasks, including faults. Same slice for both policies.
TASK_IDS = [
    "E001",
    "E008",
    "E015",
    "E016",
    "E017",
    "E022",
    "E023",
    "E026",
    "E028",
    "E029",
    "E031",
    "E032",
]


def _required_tools(task: Any, result: Any) -> list[str]:
    # Expected-failure tasks: no business evidence required
    if task.success_on_expected_failure:
        return []
    intent = task.intent
    if intent == "profile":
        return ["customer.get_profile"]
    if intent == "orders":
        return ["order.list"]
    if intent == "opportunities":
        return ["opportunity.list"]
    tools = ["customer.get_profile"]
    if intent in {
        "profile_orders",
        "orders_opps",
        "summary",
        "analyze",
        "dynamic_active_pipeline",
        "dynamic_high_value",
    }:
        tools.append("order.list")
    if intent in {
        "profile_opps",
        "orders_opps",
        "summary",
        "analyze",
        "dynamic_active_pipeline",
        "dynamic_high_value",
    }:
        tools.append("opportunity.list")
    # Respect legitimate short-circuits from the rules policy
    if result.state.stop_reason == "inactive_customer_short_circuit":
        return ["customer.get_profile"]
    if result.state.stop_reason == "order_total_below_threshold":
        return ["customer.get_profile", "order.list"]
    return tools


def _task_evidence_coverage(task: Any, result: Any, report: Any, verification: Any) -> float:
    """Share of task-required tools whose claims are bound to record_ids."""
    required = _required_tools(task, result)
    if not required:
        return 1.0 if verification.passed or result.error_type else 0.0
    supported_tools = {
        c.source_tool for c in verification.claim_checks if c.supported
    }
    hit = sum(1 for tool in required if tool in supported_tools)
    return hit / len(required)


def _classify_failure(task: Any, scored: Any, verification: Any, result: Any) -> str | None:
    if scored.passed and verification.passed:
        return None
    if not scored.tool_selection_correct or not scored.parameter_correct:
        return "工具理解不足"
    if result.steps_used > len(task.gold_calls) + 1:
        return "重复调用"
    if scored.passed and not verification.passed:
        return "不验证下结论"
    if not verification.passed:
        return "不验证下结论"
    return "策略不均衡"


def run_one(task_id: str, policy: str) -> dict[str, Any]:
    ensure_import_paths()
    from crm_eval.agent.loop import run_agent
    from crm_eval.evaluation.dataset import get_task
    from crm_eval.evaluation.metrics import score_task
    from day5_evidence_verifier.report import build_report
    from day5_evidence_verifier.verifier import verify_report

    task = get_task(task_id)
    selector = get_selector(policy)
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
        selector=selector,
        persist_trace=False,
    )
    scored = score_task(task, result)
    report = build_report(task=task, result=result)
    verification = verify_report(report, state=result.state, error_type=result.error_type)
    coverage = _task_evidence_coverage(task, result, report, verification)

    # Rules baseline: eval pass AND evidence verifier pass AND required evidence present
    # Prompt-only: scored as-is; evidence measured but not used as a gate
    if policy == "rules":
        task_success = bool(scored.passed and verification.passed and coverage >= 1.0)
    else:
        task_success = bool(scored.passed)

    failure_class = _classify_failure(task, scored, verification, result)
    if policy == "prompt" and coverage < 1.0 and scored.passed:
        failure_class = "不验证下结论"
    return {
        "task_id": task_id,
        "policy": policy,
        "category": task.category,
        "task_success": task_success,
        "eval_passed": scored.passed,
        "tool_selection_correct": scored.tool_selection_correct,
        "parameter_correct": scored.parameter_correct,
        "evidence_coverage": round(coverage, 4),
        "claim_coverage": verification.evidence_coverage,
        "evidence_passed": verification.passed,
        "unsupported_claims": verification.unsupported_claims,
        "tool_calls": len(result.selected_calls),
        "latency_ms": result.latency_ms,
        "outcome": result.outcome.value,
        "failure_class": failure_class,
        "selected_calls": [
            {"tool_name": c.tool_name, "args": c.args} for c in result.selected_calls
        ],
        "trace_id": result.trace_id,
        "conclusion": report.conclusion,
    }


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows) or 1
    fails = [r for r in rows if r["failure_class"]]
    return {
        "n": len(rows),
        "task_success_rate": sum(r["task_success"] for r in rows) / n,
        "tool_selection_accuracy": sum(r["tool_selection_correct"] for r in rows) / n,
        "parameter_accuracy": sum(r["parameter_correct"] for r in rows) / n,
        "evidence_coverage": sum(r["evidence_coverage"] for r in rows) / n,
        "average_tool_calls": sum(r["tool_calls"] for r in rows) / n,
        "average_latency_ms": sum(r["latency_ms"] for r in rows) / n,
        "failure_classes": dict(Counter(r["failure_class"] for r in fails)),
        "failed_tasks": [r["task_id"] for r in rows if not r["task_success"]],
    }


def run_matrix(task_ids: list[str] | None = None) -> dict[str, Any]:
    ids = task_ids or list(TASK_IDS)
    prompt_rows = [run_one(tid, "prompt") for tid in ids]
    rules_rows = [run_one(tid, "rules") for tid in ids]
    return {
        "task_ids": ids,
        "control_variables": {
            "base_model": "none (rules=ReactivePolicy; prompt=local stand-in, no LLM key)",
            "tool_schema": "crm_eval customer.get_profile / order.list / opportunity.list",
            "task_set": ids,
            "max_turns": 8,
            "temperature": "n/a (deterministic local policies)",
            "eval_env": "demos/02-crm-multi-tool-eval mock MCP",
            "prompt_only_system": PROMPT_ONLY_SYSTEM,
        },
        "prompt": {"rows": prompt_rows, "metrics": _aggregate(prompt_rows)},
        "rules": {"rows": rules_rows, "metrics": _aggregate(rules_rows)},
        "rl_prerequisites": {
            "task_volume": "不具备：仅 32 题 mock，远不够 RL",
            "reward_quality": "部分具备：Day4/5 教学奖励，非生产级",
            "resettable_sandbox": "具备：mock CRM",
            "training_compute": "不具备：本周不做训练",
        },
    }


def write_reports(suite: dict[str, Any]) -> dict[str, str]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / "day6_baseline_matrix.json"
    md_path = REPORTS_DIR / "day6_baseline_matrix.md"
    json_path.write_text(json.dumps(suite, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pm, rm = suite["prompt"]["metrics"], suite["rules"]["metrics"]
    lines = [
        "# Day6 Baseline Matrix",
        "",
        f"- Tasks: {', '.join(suite['task_ids'])}",
        f"- Prompt-only: local stand-in (`prompt-only-local-v1`)",
        f"- Rules: ReactivePolicy + Day5 verifier gate",
        "",
        "## Metrics",
        "",
        "| Metric | Prompt-only | Rules+Verifier |",
        "|--------|-------------|----------------|",
        f"| Task Success | {pm['task_success_rate']:.1%} | {rm['task_success_rate']:.1%} |",
        f"| Tool Selection | {pm['tool_selection_accuracy']:.1%} | {rm['tool_selection_accuracy']:.1%} |",
        f"| Parameter Accuracy | {pm['parameter_accuracy']:.1%} | {rm['parameter_accuracy']:.1%} |",
        f"| Evidence Coverage | {pm['evidence_coverage']:.1%} | {rm['evidence_coverage']:.1%} |",
        f"| Avg Tool Calls | {pm['average_tool_calls']:.2f} | {rm['average_tool_calls']:.2f} |",
        "",
        "## Three layers",
        "",
        "1. 工具调用正确：Tool Selection + Parameter",
        "2. 业务任务完成：Task Success",
        "3. 结论有证据：Evidence Coverage（Day5 claim↔record_ids）",
        "",
        "## Failure classes (Prompt-only)",
        "",
    ]
    if pm["failure_classes"]:
        for k, v in pm["failure_classes"].items():
            lines.append(f"- {k}: {v}")
    else:
        lines.append("- none")
    lines.extend(
        [
            "",
            "## Per-task",
            "",
            "| Task | Prompt success | Rules success | Prompt evidence | Rules evidence |",
            "|------|----------------|---------------|-----------------|----------------|",
        ]
    )
    for p, r in zip(suite["prompt"]["rows"], suite["rules"]["rows"]):
        lines.append(
            f"| {p['task_id']} | {p['task_success']} | {r['task_success']} | "
            f"{p['evidence_coverage']:.2f} | {r['evidence_coverage']:.2f} |"
        )
    lines.extend(
        [
            "",
            "## Note",
            "",
            "本阶段轨迹优先用于回归与未来 SFT，而非立刻 RL。",
            "",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(md_path)}
