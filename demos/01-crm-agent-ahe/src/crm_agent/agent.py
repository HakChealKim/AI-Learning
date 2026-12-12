"""Customer analysis Agent: deterministic planner with optional LLM mode."""

from __future__ import annotations

import argparse
import json
import time
import uuid
from typing import Any

from pydantic import ValidationError

from crm_agent.config import ARTIFACTS_DIR, resolve_fault_scenarios
from crm_agent.middleware.fault_injection import FaultInjector
from crm_agent.middleware.retry import RetryPolicy
from crm_agent.middleware.validation import tool_error_from_validation
from crm_agent.observability.trace import TraceCollector
from crm_agent.observability.trace_store import TraceStore
from crm_agent.planner import Plan, build_plan
from crm_agent.schemas import (
    AnalysisResult,
    CustomerProfile,
    ErrorType,
    EventType,
    OpportunityListOutput,
    OrderListOutput,
    Status,
    ToolError,
)
from crm_agent.tool_selector import build_executors
from crm_agent.tools.customer import get_customer_profile_tool
from crm_agent.tools.opportunity import get_opportunity_list_tool
from crm_agent.tools.order import get_order_list_tool
from crm_agent.tools.runtime import ToolRuntime


_TRACE_TOOL_NAMES = {
    "customer_get_profile": "customer.get_profile",
    "order_list": "order.list",
    "opportunity_list": "opportunity.list",
}


def _error_payload(exc: ToolError) -> dict[str, Any]:
    return {
        "ok": False,
        "error_type": exc.error_type.value,
        "message": exc.message,
        "field": exc.field,
        "retryable": exc.retryable,
    }


def _record_schema_rejection(
    tracer: TraceCollector,
    trace_store: TraceStore | None,
    *,
    tool_name: str,
    args: dict[str, Any] | None,
    message: str,
) -> None:
    """Record a schema rejection that never reached ToolRuntime."""
    step = tracer.next_step()
    call_event = tracer.emit(
        event_type=EventType.TOOL_CALL,
        status=Status.SUCCESS,
        tool_name=tool_name,
        args_summary=args,
        step=step,
        attempt=1,
    )
    validation_event = tracer.emit(
        event_type=EventType.VALIDATION,
        status=Status.FAILED,
        tool_name=tool_name,
        args_summary=args,
        error_type=ErrorType.VALIDATION_ERROR,
        error_message=message,
        step=step,
        attempt=1,
    )
    if trace_store is not None:
        trace_store.append(call_event)
        trace_store.append(validation_event)


def tool_observation(
    tool_map: dict[str, Any],
    call: dict[str, Any],
    *,
    tracer: TraceCollector | None = None,
    trace_store: TraceStore | None = None,
) -> str:
    """Run one model tool call and return a JSON observation.

    ToolError and schema ValidationError are returned to the model instead of
    crashing the loop. Retry already happened inside ToolRuntime before a
    ToolError is raised. Schema failures happen before that, so they are not
    retried here either.
    """
    tool = tool_map.get(call["name"])
    if tool is None:
        payload: Any = {"error": f"unknown tool {call['name']}"}
    else:
        try:
            payload = tool.invoke(call["args"])
        except ToolError as exc:
            payload = _error_payload(exc)
        except ValidationError as exc:
            tool_error = tool_error_from_validation(exc)
            args = call.get("args")
            if tracer is not None:
                _record_schema_rejection(
                    tracer,
                    trace_store,
                    tool_name=_TRACE_TOOL_NAMES.get(call["name"], call["name"]),
                    args=args if isinstance(args, dict) else None,
                    message=tool_error.message,
                )
            payload = _error_payload(tool_error)
    return json.dumps(payload, ensure_ascii=False)


def _new_ids(task_id: str) -> tuple[str, str]:
    trace_id = f"TRACE-{uuid.uuid4().hex[:8].upper()}"
    session_id = f"SESSION-{task_id}-{uuid.uuid4().hex[:6].upper()}"
    return trace_id, session_id


def run_deterministic(
    *,
    task_id: str,
    intent: str,
    customer_id: str,
    fault_pack: str | None = None,
    fault_scenarios: list[dict[str, Any]] | None = None,
    order_start: str | None = None,
    order_end: str | None = None,
    opportunity_status: str = "open",
    retry_overrides: dict[str, Any] | None = None,
    persist_trace: bool = True,
    sleep: Any = None,
) -> AnalysisResult:
    """Run the deterministic planner against simulated MCP tools."""
    plan = build_plan(
        task_id=task_id,
        intent=intent,
        customer_id=customer_id,
        order_start=order_start,
        order_end=order_end,
        opportunity_status=opportunity_status,
    )
    return execute_plan(
        plan,
        fault_pack=fault_pack,
        fault_scenarios=fault_scenarios,
        retry_overrides=retry_overrides,
        persist_trace=persist_trace,
        sleep=sleep,
    )


def execute_plan(
    plan: Plan,
    *,
    fault_pack: str | None = None,
    fault_scenarios: list[dict[str, Any]] | None = None,
    retry_overrides: dict[str, Any] | None = None,
    persist_trace: bool = True,
    sleep: Any = None,
) -> AnalysisResult:
    trace_id, session_id = _new_ids(plan.task_id)
    tracer = TraceCollector(
        trace_id=trace_id, task_id=plan.task_id, session_id=session_id
    )
    store = TraceStore() if persist_trace else None
    scenarios = resolve_fault_scenarios(
        fault_pack, override_scenarios=fault_scenarios
    )
    injector = FaultInjector(scenarios)
    policy = RetryPolicy.from_config(retry_overrides)
    runtime = ToolRuntime(
        tracer=tracer,
        fault_injector=injector,
        retry_policy=policy,
        trace_store=store,
        sleep=sleep,
    )
    executors = build_executors(runtime)

    started = time.perf_counter()
    tracer.emit(
        event_type=EventType.TASK_START,
        status=Status.SUCCESS,
        args_summary={"intent": plan.intent, "calls": [c.tool_name for c in plan.calls]},
    )

    profile: CustomerProfile | None = None
    orders: OrderListOutput | None = None
    opportunities: OpportunityListOutput | None = None
    evidence_ids: list[str] = []
    missing: list[str] = []
    fatal_error: ToolError | None = None

    for call in plan.calls:
        executor = executors[call.tool_name]
        try:
            result, evidence_id = executor(call.args)
            if evidence_id:
                evidence_ids.append(evidence_id)
            if call.tool_name == "customer.get_profile":
                profile = result
            elif call.tool_name == "order.list":
                orders = result
            elif call.tool_name == "opportunity.list":
                opportunities = result
        except ToolError as exc:
            if call.required:
                fatal_error = exc
                break
            missing.append(call.tool_name)
            # Soft-fail optional tools (composite / analyze intents).
            continue

    latency_ms = int((time.perf_counter() - started) * 1000)

    if fatal_error is not None:
        outcome = Status.FAILED
        summary = (
            f"Task {plan.task_id} failed on tool call: "
            f"{fatal_error.error_type.value}: {fatal_error.message}"
        )
        analysis = AnalysisResult(
            task_id=plan.task_id,
            outcome=outcome,
            summary=summary,
            profile=profile,
            orders=orders,
            opportunities=opportunities,
            missing=missing,
            error_type=fatal_error.error_type,
            error_message=fatal_error.message,
            evidence_ids=evidence_ids,
            trace_id=trace_id,
            latency_ms=latency_ms,
        )
    elif missing:
        outcome = Status.DEGRADED
        summary = _build_summary(
            plan, profile, orders, opportunities, missing=missing
        )
        analysis = AnalysisResult(
            task_id=plan.task_id,
            outcome=outcome,
            summary=summary,
            profile=profile,
            orders=orders,
            opportunities=opportunities,
            missing=missing,
            evidence_ids=evidence_ids,
            trace_id=trace_id,
            latency_ms=latency_ms,
        )
    else:
        outcome = Status.SUCCESS
        summary = _build_summary(plan, profile, orders, opportunities)
        analysis = AnalysisResult(
            task_id=plan.task_id,
            outcome=outcome,
            summary=summary,
            profile=profile,
            orders=orders,
            opportunities=opportunities,
            missing=missing,
            evidence_ids=evidence_ids,
            trace_id=trace_id,
            latency_ms=latency_ms,
        )

    tracer.emit(
        event_type=EventType.TASK_END,
        status=outcome,
        error_type=analysis.error_type,
        error_message=analysis.error_message,
        latency_ms=latency_ms,
        evidence_id=evidence_ids[-1] if evidence_ids else None,
        args_summary={"missing": missing},
    )
    if store is not None:
        store.write_all(tracer.events)

    return analysis


def _build_summary(
    plan: Plan,
    profile: CustomerProfile | None,
    orders: OrderListOutput | None,
    opportunities: OpportunityListOutput | None,
    missing: list[str] | None = None,
) -> str:
    parts: list[str] = [f"Intent={plan.intent}"]
    if profile:
        parts.append(
            f"Customer {profile.customer_id} ({profile.customer_name}) "
            f"in {profile.industry}/{profile.country}, status={profile.status}."
        )
    if orders is not None:
        total_amount = sum(item.amount for item in orders.items)
        parts.append(
            f"Orders: {orders.total} in window, total_amount={total_amount}."
        )
    if opportunities is not None:
        pipeline = sum(item.amount for item in opportunities.items)
        parts.append(
            f"Open opportunities: {opportunities.total}, pipeline={pipeline}."
        )
    if missing:
        parts.append(
            "Degraded: missing evidence for "
            + ", ".join(missing)
            + " (not invented)."
        )
    return " ".join(parts)


def run_llm_stream(prompt: str) -> str:
    """Stream a SiliconFlow chat completion (matches OpenAI-compatible SDK usage)."""
    from crm_agent.llm import build_openai_client, get_llm_settings

    settings = get_llm_settings()
    if settings is None:
        return (
            "SILICONFLOW_API_KEY not set; copy .env.example to .env and fill the key. "
            "Deterministic eval still works: python -m crm_agent.agent --task T004"
        )

    client = build_openai_client(settings)
    stream = client.chat.completions.create(
        model=settings.model,
        messages=[{"role": "user", "content": prompt}],
        stream=True,
    )
    chunks: list[str] = []
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.content:
            print(delta.content, end="", flush=True)
            chunks.append(delta.content)
        reasoning = getattr(delta, "reasoning_content", None)
        if reasoning:
            print(reasoning, end="", flush=True)
            chunks.append(reasoning)
    print()
    return "".join(chunks)


def run_llm_interactive(prompt: str, *, fault_pack: str | None = None) -> str:
    """Optional LLM + tools path via SiliconFlow (OpenAI-compatible)."""
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

    from crm_agent.llm import build_chat_model, get_llm_settings

    settings = get_llm_settings()
    if settings is None:
        return (
            "SILICONFLOW_API_KEY not set; copy .env.example to .env and fill the key. "
            "Deterministic eval still works: python -m crm_agent.agent --task T004"
        )

    trace_id, session_id = _new_ids("LLM")
    tracer = TraceCollector(
        trace_id=trace_id, task_id="LLM", session_id=session_id
    )
    runtime = ToolRuntime(
        tracer=tracer,
        fault_injector=FaultInjector(resolve_fault_scenarios(fault_pack)),
        retry_policy=RetryPolicy.from_config(),
        trace_store=TraceStore(),
    )
    tools = [
        get_customer_profile_tool(runtime),
        get_order_list_tool(runtime),
        get_opportunity_list_tool(runtime),
    ]
    model = build_chat_model(settings, temperature=0).bind_tools(tools)
    tool_map = {tool.name: tool for tool in tools}

    messages: list[Any] = [
        SystemMessage(
            content=(
                "You are a CRM analyst. Call tools for facts; never invent missing "
                "fields. Prefer customer_get_profile, order_list, opportunity_list."
            )
        ),
        HumanMessage(content=prompt),
    ]

    # Bounded tool loop; reasoning models may skip tools — still return text.
    for _ in range(4):
        ai = model.invoke(messages)
        messages.append(ai)
        tool_calls = getattr(ai, "tool_calls", None) or []
        if not tool_calls:
            return str(ai.content or "")

        for call in tool_calls:
            messages.append(
                ToolMessage(
                    content=tool_observation(
                        tool_map,
                        call,
                        tracer=tracer,
                        trace_store=runtime.trace_store,
                    ),
                    tool_call_id=call["id"],
                )
            )

    # Final answer after tool budget.
    final = model.invoke(messages)
    if isinstance(final, AIMessage):
        return str(final.content or "")
    return str(final)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CRM AHE Agent demo")
    parser.add_argument(
        "--task",
        help="Run a fixed eval task id (T001-T010)",
    )
    parser.add_argument(
        "--prompt",
        help="Free-form prompt using SiliconFlow LLM + CRM tools",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="With --prompt: stream raw SiliconFlow chat (no tools)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print AnalysisResult as JSON",
    )
    parser.add_argument(
        "--fault-pack",
        help=(
            "With --prompt, inject a named scenario pack from config/agent.yaml "
            "(for example order_timeout_once or order_permission_denied)"
        ),
    )
    args = parser.parse_args(argv)

    if args.fault_pack and not args.prompt:
        parser.error("--fault-pack is only used with --prompt")
    if args.fault_pack and args.stream:
        parser.error("--fault-pack does not apply to --stream")

    if args.prompt:
        if args.stream:
            run_llm_stream(args.prompt)
        else:
            print(run_llm_interactive(args.prompt, fault_pack=args.fault_pack))
        return

    if not args.task:
        parser.error("Provide --task T00x or --prompt '...'")

    from crm_agent.evaluation.dataset import get_task

    task = get_task(args.task)
    result = run_deterministic(
        task_id=task.task_id,
        intent=task.intent,
        customer_id=task.customer_id,
        fault_pack=task.fault_pack,
        order_start=task.order_start,
        order_end=task.order_end,
        opportunity_status=task.opportunity_status,
    )
    if args.json:
        print(result.model_dump_json(indent=2))
    else:
        print(f"[{result.outcome.value}] {result.summary}")
        print(f"trace_id={result.trace_id} latency_ms={result.latency_ms}")
        print(f"traces dir: {ARTIFACTS_DIR / 'traces'}")


if __name__ == "__main__":
    main()
