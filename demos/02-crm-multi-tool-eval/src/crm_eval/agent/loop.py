"""Multi-turn Agent execution loop with max steps and exception handling."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from crm_eval.agent.tool_selector import AgentState, ReactivePolicy, ToolSelector
from crm_eval.config import load_eval_config, resolve_fault_pack
from crm_eval.observability.trace import TraceCollector, TraceStore
from crm_eval.schemas import ErrorType, EventType, Status, ToolCallSpec, ToolError
from crm_eval.tools import invoke_tool
from crm_eval.tools.runtime import FaultInjector, ToolRuntime
from crm_eval.verifier.verifier import VerificationResult, verify_analysis


@dataclass
class AgentResult:
    task_id: str
    outcome: Status
    summary: str
    state: AgentState
    selected_calls: list[ToolCallSpec] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    verification: VerificationResult | None = None
    error_type: str | None = None
    error_message: str | None = None
    trace_id: str = ""
    latency_ms: int = 0
    steps_used: int = 0


def run_agent(
    *,
    task_id: str,
    intent: str,
    customer_id: str,
    fault_pack: str | None = None,
    order_start: str = "2026-09-01",
    order_end: str = "2026-12-01",
    opportunity_status: str = "open",
    min_order_total_for_opps: float | None = None,
    max_steps: int | None = None,
    selector: ToolSelector | None = None,
    persist_trace: bool = True,
    expected_facts: dict[str, Any] | None = None,
) -> AgentResult:
    cfg = load_eval_config()
    max_steps = max_steps or int(cfg.get("agent", {}).get("max_steps", 8))
    selector = selector or ReactivePolicy()

    trace_id = f"TRACE-{uuid.uuid4().hex[:8].upper()}"
    tracer = TraceCollector(trace_id=trace_id, task_id=task_id)
    runtime = ToolRuntime(
        tracer=tracer,
        fault_injector=FaultInjector(resolve_fault_pack(fault_pack)),
    )
    state = AgentState(
        customer_id=customer_id,
        intent=intent,
        order_start=order_start,
        order_end=order_end,
        opportunity_status=opportunity_status,
        min_order_total_for_opps=min_order_total_for_opps,
    )
    selected: list[ToolCallSpec] = []
    evidence_ids: list[str] = []
    fatal: ToolError | None = None

    started = time.perf_counter()
    tracer.emit(event_type=EventType.TASK_START, status=Status.SUCCESS)

    steps_used = 0
    try:
        while steps_used < max_steps:
            nxt = selector.next_call(state)
            if nxt is None:
                break
            steps_used += 1
            selected.append(nxt)
            tracer.emit(
                event_type=EventType.TOOL_SELECTED,
                status=Status.SUCCESS,
                tool_name=nxt.tool_name,
                args_summary=nxt.args,
            )
            try:
                result, evidence = invoke_tool(runtime, nxt.tool_name, nxt.args)
                if evidence:
                    evidence_ids.append(evidence)
                payload = result.model_dump()
                if nxt.tool_name == "customer.get_profile":
                    state.profile = payload
                elif nxt.tool_name == "order.list":
                    state.orders = payload
                elif nxt.tool_name == "opportunity.list":
                    state.opportunities = payload
            except ToolError as exc:
                state.errors.append(nxt.tool_name)
                fatal = exc
                # Dynamic decision: stop on hard failures; allow policy to continue otherwise
                if exc.error_type.value in {
                    "permission_error",
                    "not_found",
                    "validation_error",
                }:
                    state.done = True
                    state.stop_reason = exc.error_type.value
                    break
                # retryable exhausted → stop
                state.done = True
                state.stop_reason = exc.error_type.value
                break
        else:
            state.done = True
            state.stop_reason = "max_steps_reached"
    except Exception as exc:  # noqa: BLE001 — surface unexpected errors in result
        fatal = ToolError(ErrorType.UNKNOWN, str(exc), retryable=False)
        state.done = True
        state.stop_reason = "exception"

    verification = verify_analysis(
        state, expected_facts=expected_facts, evidence_ids=evidence_ids
    )
    tracer.emit(
        event_type=EventType.VERIFY,
        status=Status.SUCCESS if verification.passed else Status.FAILED,
        args_summary={
            "unsupported_claims": verification.unsupported_claims,
            "checks": verification.checks,
        },
    )

    latency_ms = int((time.perf_counter() - started) * 1000)
    if fatal and state.stop_reason in {
        "permission_error",
        "not_found",
        "validation_error",
        "timeout",
        "exception",
    }:
        # Task-level outcome depends on whether failure was the expected path;
        # runner interprets against gold. Here mark failed if no successful artifacts
        # for required intents handled in evaluation.
        outcome = Status.FAILED
        summary = f"Stopped ({state.stop_reason}): {fatal.message}"
    elif state.profile or state.orders or state.opportunities:
        if state.stop_reason in {"inactive_customer_short_circuit", "order_total_below_threshold"}:
            outcome = Status.SUCCESS
            summary = _summarize(state)
        elif verification.passed:
            outcome = Status.SUCCESS
            summary = _summarize(state)
        else:
            outcome = Status.DEGRADED
            summary = _summarize(state) + " | verifier_flags=" + ",".join(
                verification.unsupported_claims or ["check_failed"]
            )
    else:
        outcome = Status.FAILED
        summary = f"No artifacts collected ({state.stop_reason or 'unknown'})"

    tracer.emit(
        event_type=EventType.TASK_END,
        status=outcome,
        error_type=fatal.error_type if fatal else None,
        error_message=fatal.message if fatal else None,
        latency_ms=latency_ms,
    )
    if persist_trace and tracer.events:
        TraceStore().write_all(tracer.events)

    return AgentResult(
        task_id=task_id,
        outcome=outcome,
        summary=summary,
        state=state,
        selected_calls=selected,
        evidence_ids=evidence_ids,
        verification=verification,
        error_type=fatal.error_type.value if fatal else None,
        error_message=fatal.message if fatal else None,
        trace_id=trace_id,
        latency_ms=latency_ms,
        steps_used=steps_used,
    )


def _summarize(state: AgentState) -> str:
    parts = [f"intent={state.intent}"]
    if state.profile:
        parts.append(
            f"customer={state.profile['customer_id']} status={state.profile['status']}"
        )
    if state.orders is not None:
        total = sum(float(i["amount"]) for i in state.orders.get("items", []))
        parts.append(f"orders={state.orders.get('total')} amount={total}")
    if state.opportunities is not None:
        parts.append(f"opps={state.opportunities.get('total')}")
    if state.stop_reason:
        parts.append(f"stop={state.stop_reason}")
    return "; ".join(parts)
