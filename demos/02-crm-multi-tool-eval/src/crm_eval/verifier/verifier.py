"""Verifier: extract customer facts, map evidence, validate totals/stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from crm_eval.agent.tool_selector import AgentState


@dataclass
class VerificationResult:
    passed: bool
    facts: dict[str, Any] = field(default_factory=dict)
    evidence_map: dict[str, str] = field(default_factory=dict)
    checks: dict[str, bool] = field(default_factory=dict)
    unsupported_claims: list[str] = field(default_factory=list)


def extract_facts(state: AgentState) -> dict[str, Any]:
    facts: dict[str, Any] = {"customer_id": state.customer_id}
    if state.profile:
        facts.update(
            {
                "customer_name": state.profile.get("customer_name"),
                "industry": state.profile.get("industry"),
                "country": state.profile.get("country"),
                "customer_status": state.profile.get("status"),
            }
        )
    if state.orders is not None:
        items = state.orders.get("items") or []
        facts["order_count"] = state.orders.get("total", len(items))
        facts["order_total_amount"] = sum(float(i.get("amount", 0)) for i in items)
        facts["order_ids"] = [i.get("order_id") for i in items]
    if state.opportunities is not None:
        items = state.opportunities.get("items") or []
        facts["opportunity_count"] = state.opportunities.get("total", len(items))
        facts["opportunity_statuses"] = sorted(
            {i.get("status") for i in items if i.get("status")}
        )
        facts["opportunity_stages"] = [i.get("stage") for i in items]
        facts["open_opportunity_count"] = sum(
            1 for i in items if i.get("status") == "open"
        )
    return facts


def map_evidence(state: AgentState, evidence_ids: list[str] | None = None) -> dict[str, str]:
    """Map fact groups to evidence provenance labels (tool sources)."""
    mapping: dict[str, str] = {}
    if state.profile:
        mapping["profile_facts"] = "customer.get_profile"
    if state.orders is not None:
        mapping["order_facts"] = "order.list"
    if state.opportunities is not None:
        mapping["opportunity_facts"] = "opportunity.list"
    if evidence_ids:
        mapping["evidence_ids"] = ",".join(evidence_ids)
    return mapping


def verify_order_total(state: AgentState, expected_total: float | None) -> bool:
    if expected_total is None:
        return True
    if state.orders is None:
        return False
    actual = sum(float(i.get("amount", 0)) for i in state.orders.get("items") or [])
    return abs(actual - float(expected_total)) < 1e-6


def verify_opportunity_status(state: AgentState, expected_status: str | None) -> bool:
    if expected_status is None:
        return True
    if state.opportunities is None:
        return False
    items = state.opportunities.get("items") or []
    if expected_status == "open":
        return all(i.get("status") == "open" for i in items)
    if expected_status == "all_present":
        return True
    return all(i.get("status") == expected_status for i in items)


def find_unsupported_claims(
    state: AgentState, claimed: dict[str, Any] | None
) -> list[str]:
    """Flag conclusions that lack backing tool artifacts."""
    unsupported: list[str] = []
    claimed = claimed or {}
    if "customer_name" in claimed and not state.profile:
        unsupported.append("customer_name_without_profile")
    if "order_total_amount" in claimed and state.orders is None:
        unsupported.append("order_total_without_orders")
    if "open_opportunity_count" in claimed and state.opportunities is None:
        unsupported.append("opportunity_claim_without_tool")
    # Invented fields not in extracted facts
    facts = extract_facts(state)
    for key, value in claimed.items():
        if key in {
            "customer_id",
            "expected_order_total",
            "expected_opportunity_status",
            "gold_tools",
        }:
            continue
        if key not in facts:
            unsupported.append(f"claim_not_in_facts:{key}")
        elif facts.get(key) != value and key in facts:
            # value mismatch is a failed check, not necessarily unsupported
            pass
    return unsupported


def verify_analysis(
    state: AgentState,
    *,
    expected_facts: dict[str, Any] | None = None,
    evidence_ids: list[str] | None = None,
) -> VerificationResult:
    expected_facts = expected_facts or {}
    facts = extract_facts(state)
    evidence_map = map_evidence(state, evidence_ids)
    checks = {
        "order_total_ok": verify_order_total(
            state, expected_facts.get("expected_order_total")
        ),
        "opportunity_status_ok": verify_opportunity_status(
            state, expected_facts.get("expected_opportunity_status")
        ),
    }
    # Compare selected expected fact keys when provided
    for key in ("customer_status", "order_count", "open_opportunity_count"):
        if key in expected_facts:
            checks[f"fact_{key}"] = facts.get(key) == expected_facts.get(key)

    unsupported = find_unsupported_claims(state, expected_facts.get("claimed"))
    passed = all(checks.values()) and not unsupported
    return VerificationResult(
        passed=passed,
        facts=facts,
        evidence_map=evidence_map,
        checks=checks,
        unsupported_claims=unsupported,
    )
