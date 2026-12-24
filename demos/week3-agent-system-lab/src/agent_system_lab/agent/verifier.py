"""Rule Self Verifier. Reads raw tool results; never rewrites the report."""

from __future__ import annotations

import uuid
from typing import Any, Protocol

from agent_system_lab.models import (
    AnalysisReport,
    ClaimCheck,
    EvidenceItem,
    ToolErrorPayload,
    ToolResult,
    VerificationResult,
    utc_now_iso,
)


def new_verification_id() -> str:
    return f"VER-{uuid.uuid4().hex[:10].upper()}"


def _result_for(results: list[ToolResult], tool: str) -> ToolResult | None:
    for item in results:
        if item.tool == tool:
            return item
    return None


def _known_ids(result: ToolResult | None, tool: str) -> set[str]:
    if result is None or not result.success or not isinstance(result.data, dict):
        return set()
    data = result.data
    if tool == "customer.get_profile":
        customer_id = data.get("customer_id")
        return {str(customer_id)} if customer_id else set()
    if tool == "order.list":
        return {
            str(item.get("order_id"))
            for item in data.get("items") or []
            if isinstance(item, dict) and item.get("order_id")
        }
    if tool == "opportunity.list":
        return {
            str(item.get("opportunity_id"))
            for item in data.get("items") or []
            if isinstance(item, dict) and item.get("opportunity_id")
        }
    if tool == "rag.search":
        return {
            str(item.get("doc_id"))
            for item in data.get("items") or []
            if isinstance(item, dict) and item.get("doc_id")
        }
    if tool == "seo.analyze_page":
        page_id = data.get("page_id")
        return {str(page_id)} if page_id else set()
    if tool == "seo.keyword_research":
        return {
            str(item.get("keyword_id"))
            for item in data.get("items") or []
            if isinstance(item, dict) and item.get("keyword_id")
        }
    return set()


def _claim_needs_record_ids(item: EvidenceItem, result: ToolResult | None) -> bool:
    if item.source_tool in {"customer.get_profile", "seo.analyze_page"}:
        return True
    if result is None or not result.success:
        return True
    if item.source_tool in {
        "order.list",
        "opportunity.list",
        "rag.search",
        "seo.keyword_research",
    }:
        return result.record_count > 0
    return True


def _observation_supports_claim(
    item: EvidenceItem, results: list[ToolResult]
) -> tuple[bool, str]:
    result = _result_for(results, item.source_tool)
    if result is None:
        return False, "source_tool_not_called"
    if not result.success:
        return False, "source_tool_failed"
    if _claim_needs_record_ids(item, result) and not item.record_ids:
        return False, "missing_record_ids"
    known = _known_ids(result, item.source_tool)
    for record_id in item.record_ids:
        if record_id not in known:
            return False, f"record_id_not_in_observation:{record_id}"
    if not item.record_ids and item.source_tool == "order.list":
        items = []
        total = result.record_count
        if isinstance(result.data, dict):
            items = result.data.get("items") or []
            total = int(result.data.get("total", len(items)))
        if items or total != 0:
            return False, "empty_claim_but_orders_present"
    if not item.record_ids and item.source_tool == "opportunity.list":
        items = []
        if isinstance(result.data, dict):
            items = result.data.get("items") or []
        if items:
            return False, "empty_claim_but_opps_present"
    if not item.record_ids and item.source_tool == "rag.search":
        items = []
        if isinstance(result.data, dict):
            items = result.data.get("items") or []
        if items:
            return False, "empty_claim_but_docs_present"
    if not item.record_ids and item.source_tool == "seo.keyword_research":
        items = []
        if isinstance(result.data, dict):
            items = result.data.get("items") or []
        if items:
            return False, "empty_claim_but_keywords_present"
    if item.source_tool == "order.list" and isinstance(result.data, dict):
        count = int(result.data.get("total", result.record_count))
        if "没有订单" in item.claim or "0 笔" in item.claim:
            if count != 0:
                return False, "claim_empty_but_count_nonzero"
        if "笔订单" in item.claim and "有 " in item.claim:
            try:
                claimed = int(item.claim.split("有 ")[1].split(" 笔")[0])
                if claimed != count:
                    return False, f"order_count_mismatch:{claimed}!={count}"
            except (IndexError, ValueError):
                pass
            if item.record_ids and len(item.record_ids) != count:
                return False, "record_ids_count_mismatch"
    return True, "ok"


class SelfVerifier(Protocol):
    def verify(
        self,
        report: AnalysisReport,
        raw_results: list[ToolResult],
        *,
        trace_id: str,
        tenant_id: str,
        error_code: str | None = None,
    ) -> VerificationResult: ...


class RuleSelfVerifier:
    def verify(
        self,
        report: AnalysisReport,
        raw_results: list[ToolResult],
        *,
        trace_id: str,
        tenant_id: str,
        error_code: str | None = None,
    ) -> VerificationResult:
        checks: list[ClaimCheck] = []
        unsupported: list[str] = []
        notes: list[str] = []
        empty_vs_failure = None
        failed_query = bool(error_code) or report.query_failed

        if failed_query:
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
            ok, reason = _observation_supports_claim(item, raw_results)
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

        if "笔订单" in report.conclusion and not any(
            item.source_tool == "order.list" for item in report.evidence
        ):
            unsupported.append("conclusion_order_claim_without_order_evidence")

        total = len(report.evidence)
        supported_n = sum(1 for check in checks if check.supported)
        if total == 0:
            coverage = 1.0 if failed_query else 0.0
        else:
            coverage = supported_n / total

        conflicts = [note for note in report.uncertainties if note.startswith("冲突")]
        passed = not unsupported and not (failed_query and report.evidence)
        if conflicts and report.confidence > 0.5:
            passed = False
            notes.append("conflict_not_downgraded")
        if report.empty_result and report.query_failed:
            passed = False

        return VerificationResult(
            verification_id=new_verification_id(),
            trace_id=trace_id,
            tenant_id=tenant_id,
            passed=passed,
            evidence_coverage=round(coverage, 4),
            supported_claims=supported_n,
            total_claims=total,
            unsupported_claims=unsupported,
            claim_checks=checks,
            conflicts=conflicts,
            empty_vs_failure=empty_vs_failure,
            notes=notes,
            report=report.model_dump(mode="json"),
            created_at=utc_now_iso(),
        )


def skipped_verification(*, trace_id: str, tenant_id: str) -> VerificationResult:
    return VerificationResult(
        verification_id=new_verification_id(),
        trace_id=trace_id,
        tenant_id=tenant_id,
        passed=True,
        evidence_coverage=0.0,
        supported_claims=0,
        total_claims=0,
        skipped=True,
        notes=["no_crm_report_to_verify"],
        created_at=utc_now_iso(),
    )


def detect_amount_conflict(results: list[ToolResult]) -> str | None:
    orders = _result_for(results, "order.list")
    opps = _result_for(results, "opportunity.list")
    if (
        orders is None
        or opps is None
        or not orders.success
        or not opps.success
        or not isinstance(orders.data, dict)
        or not isinstance(opps.data, dict)
    ):
        return None
    order_total = sum(
        float(item.get("amount") or 0)
        for item in orders.data.get("items") or []
        if isinstance(item, dict)
    )
    open_amounts = [
        float(item.get("amount") or 0)
        for item in opps.data.get("items") or []
        if isinstance(item, dict) and item.get("status") == "open"
    ]
    if open_amounts and order_total > max(open_amounts):
        return (
            "冲突：order.list 订单总额 "
            f"{order_total:.0f} 高于 opportunity.list 开放商机金额 {max(open_amounts):.0f}；"
            "两源数字分别披露，不下合并结论"
        )
    return None


def apply_conflict_disclosure(
    report: AnalysisReport, results: list[ToolResult]
) -> AnalysisReport:
    note = detect_amount_conflict(results)
    if note is None:
        return report
    updated = report.model_copy(deep=True)
    if note not in updated.uncertainties:
        updated.uncertainties.append(note)
    updated.confidence = min(updated.confidence, 0.4)
    if "存在跨源冲突" not in updated.conclusion:
        updated.conclusion = updated.conclusion + " 存在跨源冲突，结论降置信。"
    if "人工核对订单与商机金额口径后再下结论" not in updated.next_actions:
        updated.next_actions.append("人工核对订单与商机金额口径后再下结论")
    return updated


def raw_results_from_store(
    store: Any,
    results: list[ToolResult],
    *,
    tenant_id: str,
) -> list[ToolResult]:
    loaded: list[ToolResult] = []
    for result in results:
        if not result.evidence_id:
            loaded.append(result)
            continue
        record = store.get(result_id=result.evidence_id, tenant_id=tenant_id)
        if record is None:
            loaded.append(result)
            continue
        error = None
        if record.error is not None:
            error = ToolErrorPayload.model_validate(record.error)
        loaded.append(
            ToolResult(
                success=record.success,
                tool=record.tool_name,
                data=record.data,
                source=record.source,
                record_count=record.record_count,
                error=error,
                evidence_id=record.result_id,
                empty_result=record.record_count == 0 and record.success,
                attempts=result.attempts,
            )
        )
    return loaded
