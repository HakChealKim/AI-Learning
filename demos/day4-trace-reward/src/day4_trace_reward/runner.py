"""Run CRM eval tasks and emit Day4 JSONL traces + reward breakdown."""

from __future__ import annotations

import json
from typing import Any

from day4_trace_reward.paths import TRACES_DIR, ensure_crm_eval_on_path
from day4_trace_reward.reward import calculate_reward, turn_step_reward
from day4_trace_reward.trace import make_step, summarize_state, write_jsonl

POLICY_VERSION = "reactive-v1-day4"
MAX_TURNS_DEFAULT = 8


def _obs_for_tool(tool_name: str, state: Any, error: dict[str, Any] | None) -> Any:
    if error:
        return error
    if tool_name == "customer.get_profile":
        return state.profile
    if tool_name == "order.list":
        return state.orders
    if tool_name == "opportunity.list":
        return state.opportunities
    return None


def _count_invalid_calls(task: Any, selected: list[Any]) -> int:
    """Count calls that miss gold name/args when compared positionally."""
    gold = list(task.gold_calls)
    invalid = 0
    for idx, call in enumerate(selected):
        if idx >= len(gold):
            invalid += 1
            continue
        g = gold[idx]
        if call.tool_name != g.tool_name:
            invalid += 1
            continue
        for key, value in g.required_args.items():
            if call.args.get(key) != value:
                invalid += 1
                break
    # Extra calls beyond gold already counted; missing gold calls are task failure, not invalid
    return invalid


def _call_invalid_at(task: Any, selected: list[Any], index: int) -> bool:
    gold = list(task.gold_calls)
    if index >= len(gold):
        return True
    call = selected[index]
    g = gold[index]
    if call.tool_name != g.tool_name:
        return True
    for key, value in g.required_args.items():
        if call.args.get(key) != value:
            return True
    return False


def _termination_reason(result: Any, max_turns: int) -> str:
    stop = result.state.stop_reason
    if stop == "max_steps_reached":
        return "max_turns"
    if result.error_type:
        return f"error:{result.error_type}"
    if result.outcome.value == "success":
        return "success"
    if result.outcome.value == "degraded":
        return "degraded"
    if stop:
        return stop
    return "failed"


def run_task(task_id: str, *, max_turns: int | None = None, persist: bool = True) -> dict[str, Any]:
    ensure_crm_eval_on_path()
    from crm_eval.agent.loop import run_agent
    from crm_eval.config import load_eval_config
    from crm_eval.evaluation.dataset import get_task
    from crm_eval.evaluation.metrics import score_task

    task = get_task(task_id)
    cfg = load_eval_config()
    max_turns = max_turns or int(cfg.get("agent", {}).get("max_steps", MAX_TURNS_DEFAULT))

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
        max_steps=max_turns,
        persist_trace=True,
    )
    scored = score_task(task, result)

    tools_with_result = sum(
        1
        for val in (result.state.profile, result.state.orders, result.state.opportunities)
        if val is not None
    )
    invalid_calls = _count_invalid_calls(task, result.selected_calls)
    verification_passed = (
        result.verification.passed if result.verification is not None else None
    )

    breakdown = calculate_reward(
        task_passed=scored.passed,
        selection_ok=scored.tool_selection_correct,
        params_ok=scored.parameter_correct,
        evidence_ids=list(result.evidence_ids),
        tools_with_result=tools_with_result,
        verification_passed=verification_passed,
        error_type=result.error_type,
        expect_error_type=task.expect_error_type,
        success_on_expected_failure=task.success_on_expected_failure,
        turns=result.steps_used,
        max_turns=max_turns,
        invalid_calls=invalid_calls,
        gold_call_count=len(task.gold_calls),
    )

    term = _termination_reason(result, max_turns)
    rows: list[dict[str, Any]] = []

    # Progressive state for summaries
    seen_profile = False
    seen_orders = False
    seen_opps = False
    errors_so_far: list[str] = []

    for idx, call in enumerate(result.selected_calls):
        # State summary = before this action
        state_summary = summarize_state(
            intent=task.intent,
            customer_id=task.customer_id,
            has_profile=seen_profile,
            has_orders=seen_orders,
            has_opps=seen_opps,
            stop_reason=None,
            errors=list(errors_so_far),
        )

        # If this call caused the fatal error, mark observation as failed
        err_obs = None
        if result.error_type and idx == len(result.selected_calls) - 1:
            err_obs = {
                "status": "failed",
                "error_type": result.error_type,
                "message": result.error_message,
            }
            errors_so_far.append(call.tool_name)

        obs = _obs_for_tool(call.tool_name, result.state, err_obs)
        step_reward = turn_step_reward(
            is_final=False,
            breakdown=breakdown,
            call_invalid=_call_invalid_at(task, result.selected_calls, idx),
        )
        rows.append(
            make_step(
                trace_id=result.trace_id,
                task_id=task.task_id,
                turn_index=idx,
                policy_version=POLICY_VERSION,
                state_summary=state_summary,
                action="tool_call",
                tool_name=call.tool_name,
                arguments=dict(call.args),
                observation=obs,
                reward=step_reward,
                termination_reason=None,
            )
        )

        # Update artifacts known after this turn (from final state buckets)
        if call.tool_name == "customer.get_profile" and result.state.profile is not None:
            seen_profile = True
        elif call.tool_name == "order.list" and result.state.orders is not None:
            seen_orders = True
        elif call.tool_name == "opportunity.list" and result.state.opportunities is not None:
            seen_opps = True

    # Final answer / termination turn
    final_state = summarize_state(
        intent=task.intent,
        customer_id=task.customer_id,
        has_profile=result.state.profile is not None,
        has_orders=result.state.orders is not None,
        has_opps=result.state.opportunities is not None,
        stop_reason=result.state.stop_reason,
        errors=list(result.state.errors),
    )
    final_obs = {
        "outcome": result.outcome.value,
        "summary": result.summary,
        "score_passed": scored.passed,
        "reward_breakdown": breakdown.as_dict(),
        "verification": {
            "passed": verification_passed,
            "evidence_map": result.verification.evidence_map if result.verification else {},
            "checks": result.verification.checks if result.verification else {},
        },
    }
    rows.append(
        make_step(
            trace_id=result.trace_id,
            task_id=task.task_id,
            turn_index=len(result.selected_calls),
            policy_version=POLICY_VERSION,
            state_summary=final_state,
            action="final_answer",
            tool_name=None,
            arguments=None,
            observation=final_obs,
            reward=turn_step_reward(
                is_final=True, breakdown=breakdown, call_invalid=False
            ),
            termination_reason=term,
            extra={"eval_score": {
                "tool_selection_correct": scored.tool_selection_correct,
                "parameter_correct": scored.parameter_correct,
                "evidence_coverage": scored.evidence_coverage,
            }},
        )
    )

    out: dict[str, Any] = {
        "task_id": task.task_id,
        "trace_id": result.trace_id,
        "termination_reason": term,
        "reward": breakdown.as_dict(),
        "steps": len(rows),
        "rows": rows,
    }

    if persist:
        path = TRACES_DIR / f"{task.task_id}_{result.trace_id}.jsonl"
        write_jsonl(path, rows)
        summary_path = TRACES_DIR / f"{task.task_id}_{result.trace_id}.summary.json"
        summary_path.write_text(
            json.dumps(
                {
                    "task_id": task.task_id,
                    "trace_id": result.trace_id,
                    "termination_reason": term,
                    "reward": breakdown.as_dict(),
                    "steps": len(rows),
                    "jsonl": str(path),
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        out["jsonl_path"] = str(path)
        out["summary_path"] = str(summary_path)

    return out


def run_many(task_ids: list[str]) -> list[dict[str, Any]]:
    return [run_task(tid) for tid in task_ids]
