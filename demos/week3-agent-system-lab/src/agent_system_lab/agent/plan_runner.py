"""Execute a persisted plan. Comprehensive analysis uses this instead of the fixed loop."""

from __future__ import annotations

from agent_system_lab.agent.executor import ToolExecutor
from agent_system_lab.agent.orchestrator import CrmDemoOrchestrator
from agent_system_lab.agent.planning_tree import PlanningTree
from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.models import (
    AnalysisReport,
    IntentLabel,
    IntentResult,
    Plan,
    TaskStatus,
    ToolErrorPayload,
    ToolResult,
)
from agent_system_lab.observability.trace import TraceRecorder

INACTIVE_STOP_INTENTS = {
    IntentLabel.CUSTOMER_PURCHASE,
    IntentLabel.CUSTOMER_OPPORTUNITY,
    IntentLabel.CUSTOMER_RISK,
    IntentLabel.CUSTOMER_FOLLOWUP,
    IntentLabel.CUSTOMER_COMPREHENSIVE,
}


class PlanRunner:
    def __init__(self, executor: ToolExecutor, selector: RuleToolSelector, tree: PlanningTree) -> None:
        self.executor = executor
        self.selector = selector
        self.tree = tree
        self.report_builder = CrmDemoOrchestrator(executor, selector)

    def run(
        self,
        *,
        intent: IntentResult,
        tenant_id: str,
        trace: TraceRecorder,
        turn_index: int,
        max_task_calls: int | None = None,
    ) -> tuple[AnalysisReport | None, list[ToolResult], ToolErrorPayload | None, str, Plan]:
        tree = self.tree
        root_id = tree.plan.plan_id
        if tree.node(root_id).status == TaskStatus.PENDING:
            tree.start(root_id)
        trace.emit(
            event_type="PLAN",
            status="success",
            turn_index=turn_index,
            args_summary={
                "plan_id": root_id,
                "node_count": len(tree.plan.nodes),
                "parallel_groups": sorted(
                    {
                        node.parallel_group
                        for node in tree.plan.nodes
                        if node.parallel_group
                    }
                ),
            },
        )

        results = self._results_from_plan()
        calls = 0
        while True:
            ready = self._ready_nodes()
            if not ready:
                break
            if max_task_calls is not None and calls >= max_task_calls:
                return None, results, None, "paused", tree.plan
            node = ready[0]
            calls += 1
            tree.start(node.plan_id)
            trace.emit(
                event_type="TOOL_SELECTED",
                status="success",
                turn_index=turn_index,
                tool_name=node.tool_name,
                args_summary=node.arguments,
            )
            result = self.executor.execute(
                tool_name=str(node.tool_name),
                arguments=node.arguments,
                tenant_id=tenant_id,
                trace=trace,
                turn_index=turn_index,
            )
            results.append(result)
            trace.add_row(
                turn_index=turn_index,
                state=f"intent={intent.intent.value}; plan={node.plan_id}",
                action="tool_call",
                tool_name=node.tool_name,
                arguments=node.arguments,
                observation=result.model_dump(mode="json"),
                termination_reason=None,
            )
            if result.attempts > 1 and tree.node(node.plan_id).status == TaskStatus.RUNNING:
                tree.mark_retrying(node.plan_id)
                tree.mark_running_after_retry(node.plan_id)
            if not result.success:
                reason = result.error.message if result.error else "tool failed"
                tree.fail(node.plan_id, reason, result.model_dump(mode="json"))
                self._prune_unfinished("stopped after tool failure")
                tree.fail(root_id, reason)
                report = AnalysisReport(
                    conclusion=(
                        f"查询失败：{node.tool_name} 返回 "
                        f"{result.error.code.value if result.error else 'UNKNOWN'}。未编造业务数据。"
                    ),
                    evidence=[],
                    uncertainties=["工具调用失败，结论不可用。"],
                    next_actions=["检查参数、权限或稍后重试可恢复错误。"],
                    confidence=0.0,
                    query_failed=True,
                )
                return report, results, result.error, "tool_failed", tree.plan

            tree.complete(node.plan_id, result.model_dump(mode="json"))
            if (
                node.tool_name == "customer.get_profile"
                and isinstance(result.data, dict)
                and result.data.get("status") == "inactive"
                and intent.intent in INACTIVE_STOP_INTENTS
            ):
                self._prune_unfinished("inactive customer")
                break

        if any(
            node.node_kind == "task"
            and node.status in {TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.RETRYING}
            for node in tree.plan.nodes
        ):
            return None, results, None, "paused", tree.plan

        customer_id = intent.entities.get("customer_id")
        used_default_window = (
            "start_date" not in intent.entities or "end_date" not in intent.entities
        )
        report = self.report_builder._build_report(
            intent=intent,
            customer_id=str(customer_id),
            results=results,
            used_default_window=used_default_window,
        )
        if tree.node(root_id).status == TaskStatus.RUNNING:
            tree.complete(root_id, {"termination_reason": "completed"})
        return report, results, None, "completed", tree.plan

    def _ready_nodes(self):
        by_id = {node.plan_id: node for node in self.tree.plan.nodes}
        ready = []
        for node in self.tree.plan.nodes:
            if node.node_kind != "task" or node.status != TaskStatus.PENDING:
                continue
            deps = [by_id[dep] for dep in node.dependencies]
            if any(dep.status in {TaskStatus.FAILED, TaskStatus.SKIPPED} for dep in deps):
                self.tree.prune(node.plan_id, "dependency not completed")
                continue
            if all(dep.status == TaskStatus.COMPLETED for dep in deps):
                ready.append(node)
        return ready

    def _prune_unfinished(self, reason: str) -> None:
        pending_ids = [
            node.plan_id
            for node in self.tree.plan.nodes
            if node.node_kind == "task" and node.status == TaskStatus.PENDING
        ]
        for plan_id in pending_ids:
            if self.tree.node(plan_id).status == TaskStatus.PENDING:
                self.tree.prune(plan_id, reason)

    def _results_from_plan(self) -> list[ToolResult]:
        results: list[ToolResult] = []
        for node in self.tree.plan.nodes:
            if node.node_kind != "task" or node.status != TaskStatus.COMPLETED:
                continue
            if isinstance(node.execution_result, dict):
                results.append(ToolResult.model_validate(node.execution_result))
        return results
