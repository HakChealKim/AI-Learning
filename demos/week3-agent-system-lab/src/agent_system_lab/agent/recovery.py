"""Failure Recovery decisions. Does not rewrite user date windows."""

from __future__ import annotations

from typing import Protocol

from agent_system_lab.models import (
    IntentResult,
    RecoveryAction,
    ToolErrorCode,
    ToolResult,
    VerificationResult,
)


class FailureRecovery(Protocol):
    def decide(
        self,
        *,
        error_code: ToolErrorCode | None,
        verification: VerificationResult | None,
        tool_results: list[ToolResult],
        intent: IntentResult,
        replan_count: int,
        max_replans: int = 1,
    ) -> RecoveryAction: ...


class RuleFailureRecovery:
    def decide(
        self,
        *,
        error_code: ToolErrorCode | None,
        verification: VerificationResult | None,
        tool_results: list[ToolResult],
        intent: IntentResult,
        replan_count: int,
        max_replans: int = 1,
    ) -> RecoveryAction:
        if error_code in {
            ToolErrorCode.INVALID_ARGUMENT,
            ToolErrorCode.PERMISSION_DENIED,
            ToolErrorCode.NOT_FOUND,
            ToolErrorCode.RATE_LIMIT,
            ToolErrorCode.NOT_IMPLEMENTED,
        }:
            return RecoveryAction(
                kind="terminate",
                reason=f"{error_code.value} is not recoverable in Phase 4",
                retryable=False,
            )
        if error_code in {ToolErrorCode.TOOL_TIMEOUT, ToolErrorCode.TOOL_UNAVAILABLE}:
            return RecoveryAction(
                kind="terminate",
                reason="executor retries already exhausted",
                retryable=False,
            )
        if any(item.success and item.empty_result for item in tool_results) and (
            verification is None or verification.passed
        ):
            if verification is None or not verification.conflicts:
                return RecoveryAction(
                    kind="disclose_empty",
                    reason="empty result is not a query failure",
                    retryable=False,
                )
        if verification is not None and verification.conflicts and verification.passed:
            return RecoveryAction(
                kind="disclose_conflict",
                reason="conflict disclosed and confidence lowered",
                retryable=False,
            )
        if verification is not None and not verification.passed:
            missing_tools = _missing_required_tools(intent, tool_results)
            if missing_tools and replan_count < max_replans:
                return RecoveryAction(
                    kind="replan",
                    reason=f"verification failed; missing tools {missing_tools}",
                    retryable=True,
                )
            return RecoveryAction(
                kind="terminate",
                reason="verification failed and cannot be repaired safely",
                retryable=False,
            )
        if error_code == ToolErrorCode.EMPTY_RESULT:
            return RecoveryAction(
                kind="disclose_empty",
                reason="empty result disclosed",
                retryable=False,
            )
        if error_code == ToolErrorCode.DATA_CONFLICT:
            return RecoveryAction(
                kind="disclose_conflict",
                reason="conflict disclosed",
                retryable=False,
            )
        if error_code == ToolErrorCode.VERIFICATION_FAILED:
            return RecoveryAction(
                kind="terminate",
                reason="verification failed",
                retryable=False,
            )
        return RecoveryAction(
            kind="terminate",
            reason="no recovery needed" if error_code is None else error_code.value,
            retryable=False,
        )


def _missing_required_tools(
    intent: IntentResult, tool_results: list[ToolResult]
) -> list[str]:
    called = {item.tool for item in tool_results if item.success}
    needed: list[str] = []
    mapping = {
        "profile": "customer.get_profile",
        "orders": "order.list",
        "opportunities": "opportunity.list",
        "documents": "rag.search",
        "page": "seo.analyze_page",
        "keywords": "seo.keyword_research",
    }
    inactive = any(
        item.tool == "customer.get_profile"
        and item.success
        and isinstance(item.data, dict)
        and item.data.get("status") == "inactive"
        for item in tool_results
    )
    if inactive:
        required = ["profile"]
    else:
        required = list(intent.required_data)
    for key in required:
        tool = mapping.get(key)
        if tool and tool not in called:
            needed.append(tool)
    return needed
