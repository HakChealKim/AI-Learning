"""Report builder reused by the Phase 2 planner. The fixed Phase 1 loop is no longer the runtime path."""

from __future__ import annotations

from typing import Any

from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.ragseo_report import build_ragseo_report
from agent_system_lab.agent.tool_selector import DEFAULT_END, DEFAULT_START, RuleToolSelector
from agent_system_lab.models import (
    AnalysisReport,
    EvidenceItem,
    IntentLabel,
    IntentResult,
    ToolErrorCode,
    ToolErrorPayload,
    ToolResult,
)
from agent_system_lab.observability.trace import TraceRecorder

MISSING_SOURCES = (
    "沟通记录：当前阶段仅复用 customer.get_profile / order.list / opportunity.list，无沟通 MCP。",
    "跟进任务：当前阶段无 follow-up MCP。",
    "独立风险评分：当前阶段无风险模型或风险工具，不能编造风险等级。",
)


def _ids_from_orders(data: dict[str, Any] | None) -> list[str]:
    if not data:
        return []
    return [str(item["order_id"]) for item in data.get("items", [])]


def _ids_from_opps(data: dict[str, Any] | None) -> list[str]:
    if not data:
        return []
    return [str(item["opportunity_id"]) for item in data.get("items", [])]


class CrmDemoOrchestrator:
    def __init__(self, executor: ToolExecutor, selector: RuleToolSelector) -> None:
        self.executor = executor
        self.selector = selector

    def run(
        self,
        *,
        intent: IntentResult,
        tenant_id: str,
        trace: TraceRecorder,
        turn_index: int,
    ) -> tuple[AnalysisReport | None, list[ToolResult], ToolErrorPayload | None, str]:
        customer_id = intent.entities.get("customer_id")
        ragseo = intent.intent in {IntentLabel.RAG_SEARCH, IntentLabel.SEO_ANALYSIS}
        if intent.requires_tools and not ragseo and not customer_id:
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="customer_id is required for CRM tool intents",
                retryable=False,
            )
            return None, [], error, "missing_customer_id"
        if intent.intent == IntentLabel.RAG_SEARCH and not intent.entities.get("query_text"):
            error = ToolErrorPayload(
                code=ToolErrorCode.INVALID_ARGUMENT,
                message="query_text is required for RAG_SEARCH",
                retryable=False,
                field="query_text",
            )
            return None, [], error, "missing_query_text"

        used_default_window = (
            "start_date" not in intent.entities or "end_date" not in intent.entities
        )
        planned = self.selector.planned_calls(intent)
        results: list[ToolResult] = []
        state: dict[str, Any] = {"completed_tools": []}
        profile: dict[str, Any] | None = None

        for tool_name, args in planned:
            selected = self.selector.select(
                intent=intent,
                spec=None,
                available=self.executor.registry.list_tools(tenant_id=tenant_id),
                state=state,
            )
            trace.emit(
                event_type="TOOL_SELECTED",
                status="success",
                turn_index=turn_index,
                tool_name=selected or tool_name,
                args_summary=args,
            )
            result = self.executor.execute(
                tool_name=tool_name,
                arguments=args,
                tenant_id=tenant_id,
                trace=trace,
                turn_index=turn_index,
            )
            results.append(result)
            trace.add_row(
                turn_index=turn_index,
                state=f"intent={intent.intent.value}; customer={customer_id}",
                action="tool_call",
                tool_name=tool_name,
                arguments=args,
                observation=result.model_dump(mode="json"),
                termination_reason=None,
            )
            if not result.success:
                report = AnalysisReport(
                    conclusion=f"查询失败：{tool_name} 返回 {result.error.code.value if result.error else 'UNKNOWN'}。未编造业务数据。",
                    evidence=[],
                    uncertainties=["工具调用失败，结论不可用。"],
                    next_actions=["检查参数、权限或稍后重试可恢复错误。"],
                    confidence=0.0,
                    query_failed=True,
                )
                return report, results, result.error, "tool_failed"

            state["completed_tools"].append(tool_name)
            if tool_name == "customer.get_profile" and isinstance(result.data, dict):
                profile = result.data
                if (
                    profile.get("status") == "inactive"
                    and intent.intent
                    in {
                        IntentLabel.CUSTOMER_PURCHASE,
                        IntentLabel.CUSTOMER_OPPORTUNITY,
                        IntentLabel.CUSTOMER_RISK,
                        IntentLabel.CUSTOMER_FOLLOWUP,
                        IntentLabel.CUSTOMER_COMPREHENSIVE,
                    }
                ):
                    break

        if ragseo:
            report = build_ragseo_report(intent=intent, results=results)
        else:
            report = self._build_report(
                intent=intent,
                customer_id=str(customer_id),
                results=results,
                used_default_window=used_default_window,
            )
        return report, results, None, "completed"

    def _build_report(
        self,
        *,
        intent: IntentResult,
        customer_id: str,
        results: list[ToolResult],
        used_default_window: bool,
    ) -> AnalysisReport:
        by_tool = {item.tool: item for item in results}
        evidence: list[EvidenceItem] = []
        uncertainties: list[str] = []
        next_actions: list[str] = []
        empty_result = False

        profile = by_tool.get("customer.get_profile")
        orders = by_tool.get("order.list")
        opps = by_tool.get("opportunity.list")

        parts: list[str] = []
        if profile and profile.success and isinstance(profile.data, dict):
            data = profile.data
            evidence.append(
                EvidenceItem(
                    claim=(
                        f"{data['customer_name']}（{customer_id}）状态为 {data['status']}，"
                        f"行业 {data['industry']}，国家 {data['country']}。"
                    ),
                    source_tool="customer.get_profile",
                    record_ids=[customer_id],
                )
            )
            parts.append(
                f"{data['customer_name']} 当前状态 {data['status']}。"
            )
            if data.get("status") == "inactive":
                parts.append("客户为 inactive，按规则在读档后停止扩展查询。")
                next_actions.append("如需恢复合作，先确认客户状态变更，再查订单与商机。")

        if orders and orders.success:
            order_ids = _ids_from_orders(orders.data if isinstance(orders.data, dict) else None)
            if orders.record_count == 0:
                empty_result = True
                evidence.append(
                    EvidenceItem(
                        claim=f"{customer_id} 在查询日期窗内没有订单。这是空结果，不是查询失败。",
                        source_tool="order.list",
                        record_ids=[],
                    )
                )
                parts.append("日期窗内无订单。")
            else:
                total = 0.0
                if isinstance(orders.data, dict):
                    total = sum(float(item["amount"]) for item in orders.data.get("items", []))
                evidence.append(
                    EvidenceItem(
                        claim=f"{customer_id} 在查询窗内有 {orders.record_count} 笔订单，金额合计 {total:.0f}。",
                        source_tool="order.list",
                        record_ids=order_ids,
                    )
                )
                parts.append(f"查到 {orders.record_count} 笔订单。")

        if opps and opps.success:
            opp_ids = _ids_from_opps(opps.data if isinstance(opps.data, dict) else None)
            if opps.record_count == 0:
                empty_result = True
                evidence.append(
                    EvidenceItem(
                        claim=f"{customer_id} 没有符合过滤条件的商机。这是空结果，不是查询失败。",
                        source_tool="opportunity.list",
                        record_ids=[],
                    )
                )
                parts.append("无匹配商机。")
            else:
                evidence.append(
                    EvidenceItem(
                        claim=f"{customer_id} 有 {opps.record_count} 条匹配商机。",
                        source_tool="opportunity.list",
                        record_ids=opp_ids,
                    )
                )
                parts.append(f"查到 {opps.record_count} 条商机。")

        if used_default_window and orders is not None:
            uncertainties.append(
                f"用户未给出完整日期窗，订单查询使用默认 {DEFAULT_START}～{DEFAULT_END}。"
            )
        if intent.intent in {
            IntentLabel.CUSTOMER_COMPREHENSIVE,
            IntentLabel.CUSTOMER_RISK,
            IntentLabel.CUSTOMER_FOLLOWUP,
        }:
            uncertainties.extend(MISSING_SOURCES)
            next_actions.append("后续阶段若接入沟通/跟进工具，再补风险与跟进建议。")

        if not parts:
            parts.append("未形成业务结论。")

        return AnalysisReport(
            conclusion=" ".join(parts),
            evidence=evidence,
            uncertainties=uncertainties,
            next_actions=next_actions or ["保留本次 trace，供后续评测复用。"],
            confidence=1.0,
            empty_result=empty_result,
            query_failed=False,
        )
