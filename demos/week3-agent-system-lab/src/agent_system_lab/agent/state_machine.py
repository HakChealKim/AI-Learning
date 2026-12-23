"""Plan status changes. Callers, including any LLM, cannot assign status directly."""

from __future__ import annotations

from agent_system_lab.models import PlanNode, TaskStatus, utc_now_iso

ALLOWED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.PENDING: frozenset({TaskStatus.RUNNING, TaskStatus.SKIPPED}),
    TaskStatus.RUNNING: frozenset(
        {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.RETRYING, TaskStatus.SKIPPED}
    ),
    TaskStatus.RETRYING: frozenset({TaskStatus.RUNNING, TaskStatus.FAILED}),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.SKIPPED: frozenset(),
}


class IllegalPlanTransition(ValueError):
    pass


class DirectStatusWriteRejected(PermissionError):
    pass


def transition(
    node: PlanNode,
    new_status: TaskStatus,
    *,
    failure_reason: str | None = None,
    execution_result: object | None = None,
) -> PlanNode:
    allowed = ALLOWED_TRANSITIONS[node.status]
    if new_status not in allowed:
        raise IllegalPlanTransition(
            f"{node.plan_id}: {node.status.value} -> {new_status.value} is not allowed"
        )
    node.status = new_status
    node.updated_at = utc_now_iso()
    if failure_reason is not None:
        node.failure_reason = failure_reason
    if execution_result is not None:
        node.execution_result = execution_result
    return node


def reject_direct_status_write(plan_id: str, status: TaskStatus | str) -> None:
    raise DirectStatusWriteRejected(
        f"{plan_id}: status {status} must change through the plan state machine"
    )
