"""Rule Task Planner. Splits a CRM intent into dependent and parallel nodes."""

from __future__ import annotations

import uuid

from agent_system_lab.agent.tool_selector import RuleToolSelector
from agent_system_lab.models import IntentLabel, IntentResult, Plan, PlanNode, SessionRecord, TaskStatus


def _new_id() -> str:
    return f"PLN-{uuid.uuid4().hex[:10].upper()}"


class RuleTaskPlanner:
    def __init__(self, selector: RuleToolSelector | None = None) -> None:
        self.selector = selector or RuleToolSelector()

    def plan(self, intent: IntentResult, session: SessionRecord) -> Plan:
        root_id = _new_id()
        root = PlanNode(
            plan_id=root_id,
            parent_plan_id=None,
            intent=intent.intent.value,
            description=f"Plan {intent.intent.value}",
            status=TaskStatus.PENDING,
            node_kind="root",
        )
        nodes = [root]
        tool_ids: dict[str, str] = {}
        for tool_name, arguments in self.selector.planned_calls(intent):
            node_id = _new_id()
            tool_ids[tool_name] = node_id
            dependencies: list[str] = []
            parallel_group = None
            if tool_name != "customer.get_profile" and "customer.get_profile" in tool_ids:
                dependencies.append(tool_ids["customer.get_profile"])
            if (
                tool_name == "seo.keyword_research"
                and "seo.analyze_page" in tool_ids
            ):
                dependencies.append(tool_ids["seo.analyze_page"])
            if (
                tool_name in {"order.list", "opportunity.list"}
                and intent.intent
                in {
                    IntentLabel.CUSTOMER_COMPREHENSIVE,
                    IntentLabel.CUSTOMER_RISK,
                    IntentLabel.CUSTOMER_FOLLOWUP,
                }
            ):
                parallel_group = "after_profile"
            nodes.append(
                PlanNode(
                    plan_id=node_id,
                    parent_plan_id=root_id,
                    intent=intent.intent.value,
                    description=tool_name,
                    status=TaskStatus.PENDING,
                    dependencies=dependencies,
                    tool_name=tool_name,
                    arguments=dict(arguments),
                    parallel_group=parallel_group,
                    node_kind="task",
                )
            )
        return Plan(
            plan_id=root_id,
            session_id=session.session_id,
            tenant_id=session.tenant_id,
            intent=intent.intent.value,
            entities=dict(intent.entities),
            status=TaskStatus.PENDING,
            nodes=nodes,
        )
