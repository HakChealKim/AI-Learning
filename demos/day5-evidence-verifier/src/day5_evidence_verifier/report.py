"""Build structured reports from agent observations. Never invent records."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from day5_evidence_verifier.schema import AnalysisReport, EvidenceItem


def _order_ids(orders: dict[str, Any] | None) -> list[str]:
    if not orders:
        return []
    return [str(i.get("order_id")) for i in (orders.get("items") or []) if i.get("order_id")]


def _opp_ids(opps: dict[str, Any] | None) -> list[str]:
    if not opps:
        return []
    return [
        str(i.get("opportunity_id"))
        for i in (opps.get("items") or [])
        if i.get("opportunity_id")
    ]


def _order_total(orders: dict[str, Any] | None) -> float:
    if not orders:
        return 0.0
    return sum(float(i.get("amount", 0)) for i in (orders.get("items") or []))


def apply_conflict_overlay(state: Any) -> Any:
    """
    Teaching overlay: keep real order facts, shrink open opportunity amount
    so order total and opportunity value conflict. Does not change demo02 data.
    """
    cloned = deepcopy(state)
    if cloned.opportunities and cloned.opportunities.get("items"):
        items = []
        for item in cloned.opportunities["items"]:
            mutated = dict(item)
            if mutated.get("status") == "open":
                mutated["amount"] = 1000.0
            items.append(mutated)
        cloned.opportunities = dict(cloned.opportunities)
        cloned.opportunities["items"] = items
    return cloned


def build_report(
    *,
    task: Any,
    result: Any,
    state: Any | None = None,
    conflict_mode: bool = False,
) -> AnalysisReport:
    state = state if state is not None else result.state
    evidence: list[EvidenceItem] = []
    uncertainties: list[str] = []
    next_actions: list[str] = []
    confidence = 1.0
    empty_result = False
    query_failed = bool(result.error_type)

    # Failure paths: disclose, do not fabricate
    if result.error_type:
        reason = result.error_type
        msg = result.error_message or reason
        conclusion = f"查询失败（{reason}）：{msg}。未获得可核验的业务记录，不作业务推断。"
        if reason == "permission_error":
            conclusion = "订单查询被拒绝（permission_error）。越权调用已停止，不编造订单。"
            next_actions.append("确认授权范围后再调用 order.list")
        elif reason == "validation_error":
            next_actions.append("修正日期窗或参数后重试")
        elif reason == "not_found":
            next_actions.append("核对 customer_id 是否存在")
        uncertainties.append(f"query_failed:{reason}")
        return AnalysisReport(
            conclusion=conclusion,
            evidence=[],
            uncertainties=uncertainties,
            next_actions=next_actions,
            confidence=0.0,
            empty_result=False,
            query_failed=True,
        )

    if state.profile:
        evidence.append(
            EvidenceItem(
                claim=f"客户 {state.profile.get('customer_id')} 状态为 {state.profile.get('status')}",
                source_tool="customer.get_profile",
                record_ids=[str(state.profile.get("customer_id"))],
            )
        )

    if state.orders is not None:
        ids = _order_ids(state.orders)
        total = _order_total(state.orders)
        count = int(state.orders.get("total", len(ids)))
        if count == 0:
            empty_result = True
            evidence.append(
                EvidenceItem(
                    claim="窗口内查询成功，订单为空（0 笔），不是查询失败",
                    source_tool="order.list",
                    record_ids=[],
                )
            )
            uncertainties.append("空订单只说明该窗口无记录，不能推断客户没有采购能力")
            confidence = min(confidence, 0.7)
        else:
            evidence.append(
                EvidenceItem(
                    claim=f"窗口内有 {count} 笔订单，总额 {total}",
                    source_tool="order.list",
                    record_ids=ids,
                )
            )

    if state.opportunities is not None:
        ids = _opp_ids(state.opportunities)
        items = state.opportunities.get("items") or []
        open_count = sum(1 for i in items if i.get("status") == "open")
        if not items:
            evidence.append(
                EvidenceItem(
                    claim="商机查询成功，结果为空",
                    source_tool="opportunity.list",
                    record_ids=[],
                )
            )
            empty_result = True
        else:
            evidence.append(
                EvidenceItem(
                    claim=f"返回 {len(items)} 条商机，其中 open {open_count} 条",
                    source_tool="opportunity.list",
                    record_ids=ids,
                )
            )
            for item in items:
                if item.get("status") == "open":
                    evidence.append(
                        EvidenceItem(
                            claim=f"开放商机 {item.get('opportunity_id')} 金额 {item.get('amount')}",
                            source_tool="opportunity.list",
                            record_ids=[str(item.get("opportunity_id"))],
                        )
                    )

    # Conflict: recent order total vs open opportunity amount
    if conflict_mode and state.orders is not None and state.opportunities is not None:
        order_total = _order_total(state.orders)
        open_amounts = [
            float(i.get("amount", 0))
            for i in (state.opportunities.get("items") or [])
            if i.get("status") == "open"
        ]
        if open_amounts and order_total > max(open_amounts):
            uncertainties.append(
                "冲突：order.list 订单总额 "
                f"{order_total} 高于 opportunity.list 开放商机金额 {max(open_amounts)}；"
                "两源数字分别披露，不下合并结论"
            )
            confidence = min(confidence, 0.4)
            next_actions.append("人工核对订单与商机金额口径后再下结论")

    # Tasks that asked for orders/opps but did not call them
    intent = task.intent
    need_orders = intent in {
        "orders",
        "profile_orders",
        "orders_opps",
        "summary",
        "analyze",
        "dynamic_active_pipeline",
        "dynamic_high_value",
    }
    need_opps = intent in {
        "opportunities",
        "profile_opps",
        "orders_opps",
        "summary",
        "analyze",
        "dynamic_active_pipeline",
        "dynamic_high_value",
    }
    if need_orders and state.orders is None:
        uncertainties.append("任务需要订单证据，但未拿到 order.list 结果")
        confidence = min(confidence, 0.3)
    if need_opps and state.opportunities is None and not (
        state.stop_reason in {"inactive_customer_short_circuit", "order_total_below_threshold"}
    ):
        uncertainties.append("任务需要商机证据，但未拿到 opportunity.list 结果")
        confidence = min(confidence, 0.3)

    parts = [e.claim for e in evidence]
    conclusion = "；".join(parts) if parts else "没有足够证据形成业务结论"
    if empty_result:
        conclusion = conclusion + "。空结果已与查询失败区分。"
    if uncertainties and any(u.startswith("冲突") for u in uncertainties):
        conclusion = conclusion + "。存在跨源冲突，结论降置信。"

    conflicted = any(u.startswith("冲突") for u in uncertainties)
    if conflicted:
        pass
    elif state.profile and state.profile.get("status") == "active" and not empty_result:
        next_actions.append("可基于已绑定记录做销售跟进")
    elif empty_result:
        next_actions.append("扩大日期窗或确认客户后再查，不要编造订单")

    return AnalysisReport(
        conclusion=conclusion,
        evidence=evidence,
        uncertainties=uncertainties,
        next_actions=next_actions,
        confidence=round(confidence, 4),
        empty_result=empty_result,
        query_failed=False,
    )


def report_missing_record_ids(report: AnalysisReport) -> AnalysisReport:
    """Negative fixture: strip record_ids from a count/amount claim."""
    cloned = AnalysisReport(
        conclusion=report.conclusion,
        evidence=[
            EvidenceItem(claim=e.claim, source_tool=e.source_tool, record_ids=[])
            if e.source_tool in {"order.list", "opportunity.list"} and e.record_ids
            else EvidenceItem(claim=e.claim, source_tool=e.source_tool, record_ids=list(e.record_ids))
            for e in report.evidence
        ],
        uncertainties=list(report.uncertainties),
        next_actions=list(report.next_actions),
        confidence=report.confidence,
        empty_result=report.empty_result,
        query_failed=report.query_failed,
    )
    return cloned


def report_unsupported_order_claim(customer_id: str) -> AnalysisReport:
    """Negative fixture: claim orders without calling order.list."""
    return AnalysisReport(
        conclusion=f"{customer_id} 近窗有 2 笔订单，总额 16500",
        evidence=[
            EvidenceItem(
                claim="近 90 天有 3 笔订单",
                source_tool="order.list",
                record_ids=[],
            )
        ],
        uncertainties=[],
        next_actions=[],
        confidence=0.9,
    )
