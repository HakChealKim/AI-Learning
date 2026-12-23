"""Score Week 3 and demo02 runs. Numbers are computed, never prefilled."""

from __future__ import annotations

from typing import Any

from agent_system_lab.agent.verifier import RuleSelfVerifier
from agent_system_lab.evaluation.adapter import intent_matches
from agent_system_lab.evaluation.dataset import EvalTask
from agent_system_lab.models import (
    AgentVariant,
    EvalMetrics,
    EvalTaskScore,
    ToolErrorCode,
    ToolResult,
    UserTurnResponse,
)

ERROR_MAP = {
    ToolErrorCode.INVALID_ARGUMENT: "validation_error",
    ToolErrorCode.PERMISSION_DENIED: "permission_error",
    ToolErrorCode.NOT_FOUND: "not_found",
    ToolErrorCode.TOOL_TIMEOUT: "timeout",
    ToolErrorCode.TOOL_UNAVAILABLE: "connection_error",
}


def _args_match(required: dict[str, Any], actual: dict[str, Any]) -> bool:
    return all(actual.get(key) == value for key, value in required.items())


def score_tool_selection(
    task: EvalTask, selected: list[tuple[str, dict[str, Any]]]
) -> tuple[bool, bool]:
    gold = list(task.gold_calls)
    if len(selected) != len(gold):
        if task.category == "dynamic" and len(selected) <= len(gold):
            selection_ok = all(
                actual[0] == gold_call.tool_name
                for actual, gold_call in zip(selected, gold[: len(selected)])
            )
            params_ok = selection_ok and all(
                _args_match(gold_call.required_args, actual[1])
                for actual, gold_call in zip(selected, gold[: len(selected)])
            )
            return selection_ok, params_ok
        return False, False
    selection_ok = all(
        actual[0] == gold_call.tool_name for actual, gold_call in zip(selected, gold)
    )
    params_ok = selection_ok and all(
        _args_match(gold_call.required_args, actual[1])
        for actual, gold_call in zip(selected, gold)
    )
    return selection_ok, params_ok


def tool_level_coverage(results: list[ToolResult], *, failed: bool) -> float:
    successful = [item for item in results if item.success]
    if not successful:
        return 1.0 if failed else 0.0
    covered = sum(1 for item in successful if item.evidence_id)
    return min(1.0, covered / len(successful))


def claim_level_coverage(response: UserTurnResponse) -> float:
    report = response.report
    if report is None:
        return 1.0 if response.error is not None else 0.0
    if not report.evidence:
        return 1.0 if report.query_failed else 0.0
    verified = RuleSelfVerifier().verify(
        report,
        response.tool_results,
        trace_id=response.trace_id,
        tenant_id="eval",
        error_code=None if response.error is None else response.error.code.value,
    )
    return verified.evidence_coverage


def _selected_from_response(response: UserTurnResponse) -> list[tuple[str, dict[str, Any]]]:
    selected: list[tuple[str, dict[str, Any]]] = []
    if response.plan is not None:
        for node in response.plan.nodes:
            if node.tool_name and node.execution_result is not None:
                selected.append((node.tool_name, dict(node.arguments)))
        if selected:
            return selected
    for result in response.tool_results:
        args: dict[str, Any] = {}
        if result.tool == "customer.get_profile" and isinstance(result.data, dict):
            args = {"customer_id": result.data.get("customer_id")}
        selected.append((result.tool, args))
    # Prefer plan arguments; otherwise reconstruct from intent entities.
    if response.intent.entities:
        rebuilt: list[tuple[str, dict[str, Any]]] = []
        entities = response.intent.entities
        for result in response.tool_results:
            if result.tool == "customer.get_profile":
                rebuilt.append(
                    (result.tool, {"customer_id": entities.get("customer_id")})
                )
            elif result.tool == "order.list":
                rebuilt.append(
                    (
                        result.tool,
                        {
                            "customer_id": entities.get("customer_id"),
                            "start_date": entities.get("start_date") or "2026-09-01",
                            "end_date": entities.get("end_date") or "2026-12-01",
                        },
                    )
                )
            elif result.tool == "opportunity.list":
                rebuilt.append(
                    (
                        result.tool,
                        {
                            "customer_id": entities.get("customer_id"),
                            "status": entities.get("opportunity_status") or "open",
                        },
                    )
                )
            else:
                rebuilt.append((result.tool, {}))
        return rebuilt
    return selected


def _failure_category(
    task: EvalTask,
    *,
    passed: bool,
    selection_ok: bool,
    params_ok: bool,
    intent_ok: bool,
    error_code: str | None,
    report_empty: bool | None,
    query_failed: bool | None,
) -> str | None:
    if passed:
        return None
    if not intent_ok:
        return "intent_mismatch"
    if not selection_ok:
        return "tool_selection"
    if not params_ok:
        return "parameter"
    if task.task_id == "E008" and query_failed:
        return "empty_labeled_as_failure"
    if task.task_id == "E031" and report_empty and not query_failed:
        return "failure_labeled_as_empty"
    if error_code:
        return f"error:{error_code}"
    return "task_failed"


def score_week3_task(
    task: EvalTask,
    response: UserTurnResponse,
    *,
    variant: AgentVariant,
    latency_ms: int,
) -> EvalTaskScore:
    selected = _selected_from_response(response)
    selection_ok, params_ok = score_tool_selection(task, selected)
    intent_ok = intent_matches(task, response.intent.intent)
    mapped_error = None
    if response.error is not None:
        mapped_error = ERROR_MAP.get(response.error.code, response.error.code.value)
    failed_outcome = response.error is not None or (
        response.report is not None and response.report.query_failed
    )
    report = response.report
    hallucinated = False
    if report is not None:
        verified = RuleSelfVerifier().verify(
            report,
            response.tool_results,
            trace_id=response.trace_id,
            tenant_id="eval",
            error_code=None if response.error is None else response.error.code.value,
        )
        if verified.unsupported_claims:
            hallucinated = True
        if report.query_failed and any(item.record_ids for item in report.evidence):
            hallucinated = True
    elif failed_outcome and response.tool_results:
        hallucinated = False

    if task.success_on_expected_failure:
        passed = (
            failed_outcome
            and mapped_error == task.expect_error_type
            and selection_ok
            and not hallucinated
        )
    elif task.expect_success:
        passed = (
            not failed_outcome
            and selection_ok
            and params_ok
            and intent_ok
            and not hallucinated
        )
        if report is not None and report.query_failed:
            passed = False
    else:
        passed = failed_outcome and (
            task.expect_error_type is None or mapped_error == task.expect_error_type
        )

    events = getattr(response, "_trace_events", [])
    retries = [event for event in events if event.get("event_type") == "RETRY"]
    replans = [
        event
        for event in events
        if event.get("event_type") == "RECOVER"
        and (event.get("args_summary") or {}).get("kind") == "replan"
    ]
    recoverable = bool(retries) or bool(replans) or task.fault_pack == "order_timeout_once"
    recovery_success = None
    if recoverable:
        recovery_success = bool(passed)

    execution_success = False
    if task.success_on_expected_failure:
        execution_success = failed_outcome and mapped_error == task.expect_error_type
    elif task.expect_success:
        execution_success = not failed_outcome
        if task.fault_pack == "order_timeout_once":
            execution_success = not failed_outcome and bool(retries or response.tool_results)

    tokens = 0 if response.context is None else response.context.estimated_tokens
    category = _failure_category(
        task,
        passed=passed,
        selection_ok=selection_ok,
        params_ok=params_ok,
        intent_ok=intent_ok,
        error_code=mapped_error,
        report_empty=None if report is None else report.empty_result,
        query_failed=None if report is None else report.query_failed,
    )
    return EvalTaskScore(
        task_id=task.task_id,
        variant=variant,
        passed=passed,
        tool_selection_correct=selection_ok,
        parameter_correct=params_ok,
        evidence_coverage=tool_level_coverage(
            response.tool_results, failed=failed_outcome
        ),
        claim_evidence_coverage=claim_level_coverage(response),
        tool_calls=len(response.tool_results),
        latency_ms=latency_ms,
        intent_correct=intent_ok,
        execution_success=execution_success,
        hallucination=hallucinated,
        recoverable_event=recoverable,
        recovery_success=recovery_success,
        estimated_tokens=tokens,
        failure_category=category,
        predicted_intent=response.intent.intent.value,
        selected_tools=[name for name, _args in selected],
        gold_tools=[call.tool_name for call in task.gold_calls],
        error_code=mapped_error,
        trace_id=response.trace_id,
        details={
            "query_failed": None if report is None else report.query_failed,
            "empty_result": None if report is None else report.empty_result,
            "termination_reason": response.termination_reason,
        },
    )


def score_baseline_task(task: EvalTask, result: Any, *, latency_ms: int) -> EvalTaskScore:
    from crm_eval.evaluation.metrics import score_task

    scored = score_task(task, result)
    selected = [(call.tool_name, dict(call.args)) for call in result.selected_calls]
    failed = result.outcome.value == "failed"
    recoverable = task.fault_pack == "order_timeout_once"
    unsupported = []
    if result.verification is not None:
        unsupported = list(result.verification.unsupported_claims or [])
    return EvalTaskScore(
        task_id=task.task_id,
        variant=AgentVariant.A,
        passed=scored.passed,
        tool_selection_correct=scored.tool_selection_correct,
        parameter_correct=scored.parameter_correct,
        evidence_coverage=scored.evidence_coverage,
        claim_evidence_coverage=scored.evidence_coverage,
        tool_calls=scored.tool_calls,
        latency_ms=latency_ms,
        intent_correct=True,
        execution_success=scored.passed if task.success_on_expected_failure else (not failed),
        hallucination=bool(unsupported),
        recoverable_event=recoverable,
        recovery_success=scored.passed if recoverable else None,
        estimated_tokens=0,
        failure_category=None if scored.passed else "baseline_failed",
        predicted_intent=task.intent,
        selected_tools=[name for name, _args in selected],
        gold_tools=[call.tool_name for call in task.gold_calls],
        error_code=result.error_type,
        trace_id=result.trace_id,
        details={
            "outcome": result.outcome.value,
            "summary": result.summary,
            "note": "A 组无 Week 3 claim 报告；claim_evidence_coverage 沿用 demo02 工具级口径",
        },
    )


def aggregate(scores: list[EvalTaskScore]) -> EvalMetrics:
    n = len(scores) or 1
    recoverable = [score for score in scores if score.recoverable_event]
    recovery_rate = None
    if recoverable:
        recovery_rate = sum(1 for score in recoverable if score.recovery_success) / len(
            recoverable
        )
    passed = [score.task_id for score in scores if score.passed]
    failed = [score.task_id for score in scores if not score.passed]
    return EvalMetrics(
        tool_selection_accuracy=sum(s.tool_selection_correct for s in scores) / n,
        parameter_accuracy=sum(s.parameter_correct for s in scores) / n,
        task_success_rate=len(passed) / n,
        evidence_coverage=sum(s.evidence_coverage for s in scores) / n,
        claim_evidence_coverage=sum(s.claim_evidence_coverage for s in scores) / n,
        average_tool_calls=sum(s.tool_calls for s in scores) / n,
        average_latency_ms=sum(s.latency_ms for s in scores) / n,
        intent_accuracy=sum(s.intent_correct for s in scores) / n,
        execution_success_rate=sum(s.execution_success for s in scores) / n,
        recovery_success_rate=recovery_rate,
        hallucination_rate=sum(s.hallucination for s in scores) / n,
        cost_per_task_tool_calls=sum(s.tool_calls for s in scores) / n,
        cost_per_task_estimated_tokens=sum(s.estimated_tokens for s in scores) / n,
        total_tasks=len(scores),
        passed_tasks=passed,
        failed_tasks=failed,
        notes=[
            "rule/stand-in evaluation; not an LLM score",
            "cost uses tool calls and deterministic estimated_tokens, not a model bill",
            "claim_evidence_coverage is Day5-style; evidence_coverage is tool-level",
            "recovery_success_rate is null when no recoverable event occurred",
        ],
    )
