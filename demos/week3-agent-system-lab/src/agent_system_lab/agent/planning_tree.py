"""Planning Tree: branch, prune, resume, complete, replan. Status goes through the state machine."""

from __future__ import annotations

import uuid

from agent_system_lab.agent.plan_store import PlanPersistence
from agent_system_lab.agent.state_machine import reject_direct_status_write, transition
from agent_system_lab.models import Plan, PlanNode, TaskStatus, utc_now_iso


class PlanNodeNotFound(KeyError):
    pass


class PlanningTree:
    def __init__(self, plan: Plan, store: PlanPersistence) -> None:
        self.plan = plan
        self.store = store

    def node(self, plan_id: str) -> PlanNode:
        for item in self.plan.nodes:
            if item.plan_id == plan_id:
                return item
        raise PlanNodeNotFound(plan_id)

    def persist(self) -> Plan:
        self.plan.updated_at = utc_now_iso()
        root = self.node(self.plan.plan_id)
        self.plan.status = root.status
        existing = self.store.get(plan_id=self.plan.plan_id, tenant_id=self.plan.tenant_id)
        saved = self.store.save(
            self.plan,
            expected_version=None if existing is None else self.plan.version,
        )
        self.plan = saved
        return saved

    def branch(self, plan_id: str, children: list[PlanNode]) -> None:
        parent = self.node(plan_id)
        for child in children:
            child.parent_plan_id = parent.plan_id
            if child.status != TaskStatus.PENDING:
                reject_direct_status_write(child.plan_id, child.status)
            self.plan.nodes.append(child)
        self.persist()

    def prune(self, plan_id: str, reason: str) -> None:
        node = self.node(plan_id)
        transition(node, TaskStatus.SKIPPED, failure_reason=reason)
        self.persist()

    def resume(self, plan_id: str) -> PlanNode:
        loaded = self.store.get(plan_id=self.plan.plan_id, tenant_id=self.plan.tenant_id)
        if loaded is not None:
            self.plan = loaded
        return self.node(plan_id)

    def start(self, plan_id: str) -> PlanNode:
        node = self.node(plan_id)
        transition(node, TaskStatus.RUNNING)
        self.persist()
        return node

    def mark_retrying(self, plan_id: str) -> PlanNode:
        node = self.node(plan_id)
        transition(node, TaskStatus.RETRYING)
        self.persist()
        return node

    def mark_running_after_retry(self, plan_id: str) -> PlanNode:
        node = self.node(plan_id)
        transition(node, TaskStatus.RUNNING)
        self.persist()
        return node

    def complete(self, plan_id: str, result: object) -> None:
        node = self.node(plan_id)
        transition(node, TaskStatus.COMPLETED, execution_result=result)
        self.persist()

    def fail(self, plan_id: str, reason: str, result: object | None = None) -> None:
        node = self.node(plan_id)
        transition(node, TaskStatus.FAILED, failure_reason=reason, execution_result=result)
        self.persist()

    def replan(self, plan_id: str, reason: str) -> Plan:
        failed = self.node(plan_id)
        if failed.status != TaskStatus.FAILED:
            reject_direct_status_write(plan_id, failed.status)
        replacement = PlanNode(
            plan_id=f"PLN-{uuid.uuid4().hex[:10].upper()}",
            parent_plan_id=failed.parent_plan_id,
            intent=failed.intent,
            description=f"replan: {failed.description}",
            status=TaskStatus.PENDING,
            dependencies=list(failed.dependencies),
            tool_name=failed.tool_name,
            arguments=dict(failed.arguments),
            parallel_group=failed.parallel_group,
            node_kind=failed.node_kind,
            failure_reason=reason,
        )
        # The failed node stays FAILED. The replacement starts PENDING.
        self.plan.nodes.append(replacement)
        self.persist()
        return self.plan

    def set_status_from_model(self, plan_id: str, status: TaskStatus | str) -> None:
        reject_direct_status_write(plan_id, status)
