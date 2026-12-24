"""Run the small RAG / SEO suite and record this run's facts only."""

from __future__ import annotations

import json
from typing import Any

from agent_system_lab import POLICY_VERSION
from agent_system_lab.evaluation.ragseo_dataset import DATASET_VERSION, RAGSEO_DATASET, RagSeoTask
from agent_system_lab.models import UserTurnRequest
from agent_system_lab.paths import REPORTS_DIR
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import InMemorySessionPersistence


def _record_ids(response) -> list[str]:
    if response.report is None:
        return []
    return [record_id for item in response.report.evidence for record_id in item.record_ids]


def score_ragseo_task(task: RagSeoTask, response) -> dict[str, Any]:
    selected = [item.tool for item in response.tool_results]
    record_ids = _record_ids(response)
    error_code = None if response.error is None else response.error.code.value
    empty_result = bool(response.report.empty_result) if response.report is not None else False
    query_failed = bool(response.report.query_failed) if response.report is not None else bool(response.error)
    reasons: list[str] = []
    if response.intent.intent.value != task.expect_intent:
        reasons.append("intent_mismatch")
    if tuple(selected) != task.expect_tools:
        reasons.append("tool_mismatch")
    if task.expect_error != error_code:
        reasons.append("error_mismatch")
    if task.expect_record_prefix and not any(
        item.startswith(task.expect_record_prefix) for item in record_ids
    ):
        reasons.append("missing_record_id")
    if task.expect_empty and not empty_result:
        reasons.append("expected_empty")
    if task.expect_empty and query_failed:
        reasons.append("empty_labeled_as_failure")
    if task.expect_query_failed and not query_failed and error_code is None:
        reasons.append("expected_failure")
    if task.task_id == "S003":
        notes = [] if response.report is None else response.report.uncertainties
        if not any("搜索量" in note for note in notes):
            reasons.append("missing_search_volume_uncertainty")
        conclusion = "" if response.report is None else response.report.conclusion
        if "搜索量" in conclusion and any(char.isdigit() for char in conclusion):
            reasons.append("invented_search_volume")
    if task.task_id == "R003" and record_ids:
        reasons.append("invented_documents")
    if task.task_id == "S002" and record_ids:
        reasons.append("invented_page")
    return {
        "task_id": task.task_id,
        "query": task.query,
        "passed": not reasons,
        "reasons": reasons,
        "intent": response.intent.intent.value,
        "selected_tools": selected,
        "record_ids": record_ids,
        "error_code": error_code,
        "empty_result": empty_result,
        "query_failed": query_failed,
        "termination_reason": response.termination_reason,
    }


def run_ragseo_eval(*, runtime: AgentRuntime | None = None) -> dict[str, Any]:
    active = runtime or AgentRuntime(
        SessionManager(InMemorySessionPersistence()),
        persist_trace=False,
    )
    scores = []
    for task in RAGSEO_DATASET:
        response = active.handle(
            UserTurnRequest(
                user_id="ragseo-eval",
                tenant_id="tenant-ragseo",
                query=task.query,
                task_id=task.task_id,
            )
        )
        scores.append(score_ragseo_task(task, response))
    passed = sum(1 for item in scores if item["passed"])
    return {
        "dataset_version": DATASET_VERSION,
        "policy_version": POLICY_VERSION,
        "path": "rule / stand-in",
        "notes": [
            "本文件只记录本次 RAG / SEO 小题运行事实。",
            "检索为本地关键词重叠，不是向量库或真实搜索引擎。",
            "不包含预填命中率或 SEO 排名。",
        ],
        "total_tasks": len(scores),
        "passed_tasks": passed,
        "failed_tasks": [item["task_id"] for item in scores if not item["passed"]],
        "scores": scores,
    }


def write_ragseo_eval(payload: dict[str, Any]) -> str:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "week3_phase6_ragseo_eval.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)
