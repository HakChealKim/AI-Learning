"""Bind claims to source_tool + record_ids; detect unsupported claims."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from day5_evidence_verifier.schema import AnalysisReport, EvidenceItem


@dataclass
class ClaimCheck:
    claim: str
    source_tool: str
    record_ids: list[str]
    supported: bool
    reason: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Day5Verification:
    passed: bool
    evidence_coverage: float
    supported_claims: int
    total_claims: int
    unsupported_claims: list[str] = field(default_factory=list)
    claim_checks: list[ClaimCheck] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    empty_vs_failure: str | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "evidence_coverage": self.evidence_coverage,
            "supported_claims": self.supported_claims,
            "total_claims": self.total_claims,
            "unsupported_claims": list(self.unsupported_claims),
            "claim_checks": [c.as_dict() for c in self.claim_checks],
            "conflicts": list(self.conflicts),
            "empty_vs_failure": self.empty_vs_failure,
            "notes": list(self.notes),
        }


def _tool_called(state: Any, tool: str) -> bool:
    if tool == "customer.get_profile":
        return state.profile is not None
    if tool == "order.list":
        return state.orders is not None
    if tool == "opportunity.list":
        return state.opportunities is not None
    return False


def _known_ids(state: Any, tool: str) -> set[str]:
    if tool == "customer.get_profile" and state.profile:
        cid = state.profile.get("customer_id")
        return {str(cid)} if cid else set()
    if tool == "order.list" and state.orders is not None:
        return {
            str(i.get("order_id"))
            for i in (state.orders.get("items") or [])
            if i.get("order_id")
        }
    if tool == "opportunity.list" and state.opportunities is not None:
        return {
            str(i.get("opportunity_id"))
            for i in (state.opportunities.get("items") or [])
            if i.get("opportunity_id")
        }
    return set()


def _claim_needs_record_ids(item: EvidenceItem, state: Any) -> bool:
    """Count/amount claims about non-empty tools must carry record_ids."""
    if item.source_tool == "customer.get_profile":
        return True
    if item.source_tool == "order.list":
        if state.orders is None:
            return True
        items = state.orders.get("items") or []
        return len(items) > 0
    if item.source_tool == "opportunity.list":
        if state.opportunities is None:
            return True
        items = state.opportunities.get("items") or []
        return len(items) > 0
    return True


def _observation_supports_claim(item: EvidenceItem, state: Any) -> tuple[bool, str]:
    tool = item.source_tool
    if not _tool_called(state, tool):
        return False, "source_tool_not_called"

    if _claim_needs_record_ids(item, state) and not item.record_ids:
        return False, "missing_record_ids"

    known = _known_ids(state, tool)
    for rid in item.record_ids:
        if rid not in known:
            return False, f"record_id_not_in_observation:{rid}"

    # Empty-result claims: empty record_ids allowed only if observation is empty
    if not item.record_ids:
        if tool == "order.list" and state.orders is not None:
            if (state.orders.get("items") or []) or int(state.orders.get("total", 0)) != 0:
                return False, "empty_claim_but_orders_present"
        if tool == "opportunity.list" and state.opportunities is not None:
            if state.opportunities.get("items"):
                return False, "empty_claim_but_opps_present"

    # Light numeric check for order count claims
    if tool == "order.list" and state.orders is not None:
        count = int(state.orders.get("total", len(state.orders.get("items") or [])))
        if "0 笔" in item.claim or "订单为空" in item.claim:
            if count != 0:
                return False, "claim_empty_but_count_nonzero"
        if "笔订单" in item.claim and "有 " in item.claim:
            # "窗口内有 N 笔订单"
            try:
                claimed = int(item.claim.split("有 ")[1].split(" 笔")[0])
                if claimed != count:
                    return False, f"order_count_mismatch:{claimed}!={count}"
            except (IndexError, ValueError):
                pass
            if item.record_ids and len(item.record_ids) != count:
                return False, "record_ids_count_mismatch"

    return True, "ok"


def verify_report(
    report: AnalysisReport,
    *,
    state: Any,
    error_type: str | None = None,
) -> Day5Verification:
    checks: list[ClaimCheck] = []
    unsupported: list[str] = []
    notes: list[str] = []

    empty_vs_failure = None
    if error_type:
        empty_vs_failure = "query_failed"
        if report.evidence:
            unsupported.append("claims_present_after_query_failure")
        if not report.query_failed:
            notes.append("report_should_mark_query_failed")
    elif report.empty_result:
        empty_vs_failure = "empty_result"
        if report.query_failed:
            notes.append("empty_result_must_not_be_labeled_query_failed")

    for item in report.evidence:
        ok, reason = _observation_supports_claim(item, state)
        checks.append(
            ClaimCheck(
                claim=item.claim,
                source_tool=item.source_tool,
                record_ids=list(item.record_ids),
                supported=ok,
                reason=reason,
            )
        )
        if not ok:
            unsupported.append(f"{item.claim} [{reason}]")

    # Conclusion mentions order counts but no order evidence
    if "笔订单" in report.conclusion and not any(
        e.source_tool == "order.list" for e in report.evidence
    ):
        unsupported.append("conclusion_order_claim_without_order_evidence")

    total = len(report.evidence)
    supported_n = sum(1 for c in checks if c.supported)
    if total == 0:
        # Failure tasks: no claims is correct if query failed
        coverage = 1.0 if error_type else 0.0
    else:
        coverage = supported_n / total

    conflicts = [u for u in report.uncertainties if u.startswith("冲突")]
    passed = not unsupported and not (error_type and report.evidence)
    # Conflict does not auto-fail if disclosed and confidence lowered
    if conflicts and report.confidence > 0.5:
        passed = False
        notes.append("conflict_not_downgraded")

    return Day5Verification(
        passed=passed,
        evidence_coverage=round(coverage, 4),
        supported_claims=supported_n,
        total_claims=total,
        unsupported_claims=unsupported,
        claim_checks=checks,
        conflicts=conflicts,
        empty_vs_failure=empty_vs_failure,
        notes=notes,
    )
