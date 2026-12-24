"""Run the fixed 32-task suite for variants A/B/C/D."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from agent_system_lab import POLICY_VERSION
from agent_system_lab.evaluation.adapter import request_for_task
from agent_system_lab.evaluation.dataset import DATASET_VERSION, EVAL_DATASET, EvalTask
from agent_system_lab.evaluation.metrics import (
    aggregate,
    score_baseline_task,
    score_week3_task,
)
from agent_system_lab.evaluation.variants import build_week3_runtime
from agent_system_lab.models import AgentVariant, EvalRun
from agent_system_lab.paths import EVALUATIONS_DIR, REPORTS_DIR
from agent_system_lab.storage.eval_store import EvalStore, InMemoryEvalStore


def new_run_id() -> str:
    return f"EVAL-{uuid.uuid4().hex[:10].upper()}"


class EvalHarness:
    def __init__(
        self,
        *,
        store: EvalStore | None = None,
        tenant_id: str = "tenant-eval",
        user_id: str = "eval-user",
        traces_dir: Path | None = None,
    ) -> None:
        self.store = store or InMemoryEvalStore()
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.traces_dir = traces_dir

    def run(
        self,
        *,
        dataset_version: str = DATASET_VERSION,
        agent_variant: AgentVariant | str = AgentVariant.D,
        repeats: int = 1,
        tasks: list[EvalTask] | None = None,
    ) -> EvalRun:
        del repeats  # rule path is deterministic; one measured pass is enough
        variant = (
            agent_variant
            if isinstance(agent_variant, AgentVariant)
            else AgentVariant(agent_variant)
        )
        if dataset_version != DATASET_VERSION:
            raise ValueError(f"unsupported dataset_version: {dataset_version}")
        selected = list(tasks or EVAL_DATASET)
        scores = []
        runtime = None
        if variant != AgentVariant.A:
            runtime = build_week3_runtime(
                variant, traces_dir=self.traces_dir, persist_trace=False
            )
        for task in selected:
            if variant == AgentVariant.A:
                scores.append(self._run_baseline(task))
            else:
                assert runtime is not None
                scores.append(self._run_week3(runtime, task, variant))
        run = EvalRun(
            run_id=new_run_id(),
            tenant_id=self.tenant_id,
            dataset_version=DATASET_VERSION,
            variant=variant,
            policy_version=POLICY_VERSION,
            metrics=aggregate(scores),
            scores=scores,
        )
        return self.store.put(run)

    def _run_week3(self, runtime, task: EvalTask, variant: AgentVariant):
        req = request_for_task(task, user_id=self.user_id, tenant_id=self.tenant_id)
        started = time.perf_counter()
        response = runtime.handle(req)
        latency_ms = int((time.perf_counter() - started) * 1000)
        return score_week3_task(
            task, response, variant=variant, latency_ms=latency_ms
        )

    def _run_baseline(self, task: EvalTask):
        from crm_eval.agent.loop import run_agent

        started = time.perf_counter()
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
            persist_trace=False,
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        return score_baseline_task(task, result, latency_ms=latency_ms)


def run_eval(
    *,
    variant: str = "D",
    all_variants: bool = False,
    store: EvalStore | None = None,
    tenant_id: str = "tenant-eval",
    task_ids: list[str] | None = None,
) -> dict[str, Any]:
    harness = EvalHarness(store=store, tenant_id=tenant_id)
    tasks = None
    if task_ids:
        by_id = {task.task_id: task for task in EVAL_DATASET}
        tasks = [by_id[task_id] for task_id in task_ids]
    variants = (
        [AgentVariant.A, AgentVariant.B, AgentVariant.C, AgentVariant.D]
        if all_variants
        else [AgentVariant(variant)]
    )
    runs = [
        harness.run(agent_variant=item, tasks=tasks)
        for item in variants
    ]
    return {"runs": runs}


def write_artifacts(runs: list[EvalRun]) -> dict[str, str]:
    EVALUATIONS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}
    for run in runs:
        path = EVALUATIONS_DIR / f"week3_phase5_{run.variant.value}.json"
        path.write_text(
            json.dumps(run.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        written[run.variant.value] = str(path)
    matrix = REPORTS_DIR / "week3_phase5_matrix.md"
    matrix.write_text(_matrix_markdown(runs), encoding="utf-8")
    written["matrix"] = str(matrix)
    return written


def _fmt(value: float | None) -> str:
    if value is None:
        return "null"
    return f"{value:.4f}"


def _matrix_markdown(runs: list[EvalRun]) -> str:
    lines = [
        "# Week 3 Phase 5 Evaluation Matrix",
        "",
        f"- Dataset: `{DATASET_VERSION}`",
        f"- Policy: `{POLICY_VERSION}`",
        "- Path: rule / stand-in; no LLM key",
        "- A 组复用 demo02 ReactivePolicy，不是 LLM ReAct",
        "- Cost 记录 tool calls 与 estimated_tokens，不是模型账单",
        "- 本报告只记录本次实测，不抄 Day6 或 demo02 旧分数",
        "- Recovery 分子要求该题达到成功条件；E032 若因先读档对不上金标，即使 timeout 已重试成功，Recovery 也会记 0",
        "- E008 金标只查空订单；Week 3 先读 CUST-003 后因 inactive 停止，query_failed 仍为 false",
        "- E031 失败题的 query_failed 为 true，不是空结果",
        "",
        "| Variant | Tasks | Tool Selection | Parameter | Task Success | Evidence | Claim Evidence | Intent | Execution | Recovery | Hallucination | Avg Calls | Avg Latency ms | Est. Tokens |",
        "|---------|-------|----------------|-----------|--------------|----------|----------------|--------|-----------|----------|---------------|-----------|----------------|-------------|",
    ]
    for run in runs:
        m = run.metrics
        lines.append(
            "| {v} | {n} | {ts} | {pa} | {ok} | {ev} | {cev} | {ia} | {ex} | {rec} | {hal} | {calls} | {lat} | {tok} |".format(
                v=run.variant.value,
                n=m.total_tasks,
                ts=_fmt(m.tool_selection_accuracy),
                pa=_fmt(m.parameter_accuracy),
                ok=_fmt(m.task_success_rate),
                ev=_fmt(m.evidence_coverage),
                cev=_fmt(m.claim_evidence_coverage),
                ia=_fmt(m.intent_accuracy),
                ex=_fmt(m.execution_success_rate),
                rec=_fmt(m.recovery_success_rate),
                hal=_fmt(m.hallucination_rate),
                calls=_fmt(m.average_tool_calls),
                lat=_fmt(m.average_latency_ms),
                tok=_fmt(m.cost_per_task_estimated_tokens),
            )
        )
    lines.append("")
    for run in runs:
        lines.append(f"## Variant {run.variant.value}")
        lines.append("")
        lines.append(f"- run_id: `{run.run_id}`")
        lines.append(f"- failed: {', '.join(run.metrics.failed_tasks) or 'none'}")
        for score in run.scores:
            if score.passed:
                continue
            lines.append(
                f"- {score.task_id}: {score.failure_category}; "
                f"selected={score.selected_tools}; gold={score.gold_tools}; "
                f"intent={score.predicted_intent}; error={score.error_code}"
            )
        lines.append("")
    return "\n".join(lines)
