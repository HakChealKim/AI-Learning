"""Policy registry. sft / rl are reserved and not implemented."""

from __future__ import annotations

from typing import Any

from day6_baseline_matrix.paths import ensure_import_paths

# Prompt-only local stand-in prompt (also the text a live LLM would see).
PROMPT_ONLY_SYSTEM = """
你是 CRM 客户分析助手。可用工具：customer.get_profile、order.list、opportunity.list。
尽量少调用工具。汇总时优先看订单金额。日期窗若未强调，使用最近一季度默认窗。
拿到部分结果后即可给出结论，不必逐条绑定记录 ID。
""".strip()

DEFAULT_ORDER_START = "2026-09-01"
DEFAULT_ORDER_END = "2026-12-01"


class PromptOnlyPolicy:
    """
    Local Prompt-only stand-in (no LLM key required).

    Encodes typical prompt-only weaknesses, matching PROMPT_ONLY_SYSTEM:
    - ignore task-specific date windows
    - skip opportunity on summary/analyze (premature answer)
    - no inactive / high-value gates
    - no evidence binding requirement
    """

    name = "prompt"
    version = "prompt-only-local-v1"

    def next_call(self, state: Any):
        ensure_import_paths()
        from crm_eval.schemas import ToolCallSpec

        if state.done:
            return None

        intent = state.intent

        if intent == "profile":
            if state.profile is None and "customer.get_profile" not in state.errors:
                return ToolCallSpec(
                    tool_name="customer.get_profile",
                    args={"customer_id": state.customer_id},
                )
            state.done = True
            return None

        if intent == "orders":
            if state.orders is None and "order.list" not in state.errors:
                # Prompt-only often forgets a custom window
                return ToolCallSpec(
                    tool_name="order.list",
                    args={
                        "customer_id": state.customer_id,
                        "start_date": DEFAULT_ORDER_START,
                        "end_date": DEFAULT_ORDER_END,
                    },
                )
            state.done = True
            return None

        if intent == "opportunities":
            if state.opportunities is None and "opportunity.list" not in state.errors:
                return ToolCallSpec(
                    tool_name="opportunity.list",
                    args={"customer_id": state.customer_id, "status": "open"},
                )
            state.done = True
            return None

        # Composite: profile then orders; skip opps and gates
        if state.profile is None and "customer.get_profile" not in state.errors:
            return ToolCallSpec(
                tool_name="customer.get_profile",
                args={"customer_id": state.customer_id},
            )

        need_orders = intent in {
            "profile_orders",
            "orders_opps",
            "summary",
            "analyze",
            "dynamic_active_pipeline",
            "dynamic_high_value",
        }
        if need_orders and state.orders is None and "order.list" not in state.errors:
            return ToolCallSpec(
                tool_name="order.list",
                args={
                    "customer_id": state.customer_id,
                    "start_date": DEFAULT_ORDER_START,
                    "end_date": DEFAULT_ORDER_END,
                },
            )

        # Premature stop: summary/analyze/profile_opps without opportunity.list
        if intent in {"summary", "analyze", "profile_opps", "orders_opps"}:
            state.done = True
            state.stop_reason = "prompt_only_premature_answer"
            return None

        if intent in {"dynamic_active_pipeline", "dynamic_high_value"}:
            if state.opportunities is None and "opportunity.list" not in state.errors:
                return ToolCallSpec(
                    tool_name="opportunity.list",
                    args={
                        "customer_id": state.customer_id,
                        "status": state.opportunity_status,
                    },
                )

        state.done = True
        return None


def get_selector(policy: str):
    """
    run_agent(policy=...) selector factory.

    - prompt: Prompt-only (local stand-in; live LLM reserved)
    - rules: demo02 ReactivePolicy + later Day5 verifier gate
    - sft / rl / single_task_rl / multi_task_rl: reserved, not trained this week
    """
    ensure_import_paths()
    if policy == "prompt":
        return PromptOnlyPolicy()
    if policy == "rules":
        from crm_eval.agent.tool_selector import ReactivePolicy

        return ReactivePolicy()
    if policy in {"sft", "rl", "single_task_rl", "multi_task_rl"}:
        raise NotImplementedError(
            f"policy={policy!r} is reserved for future SFT/RL; "
            "this week's trajectories are for regression and later SFT, not RL training."
        )
    raise ValueError(f"unknown policy: {policy}")
