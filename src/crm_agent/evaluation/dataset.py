"""Versioned fixed evaluation dataset (T001-T010)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from crm_agent.schemas import ErrorType, Status


ExpectedOutcome = Literal["success", "failed", "degraded"]


@dataclass(frozen=True)
class EvalTask:
    task_id: str
    description: str
    intent: str
    customer_id: str
    fault_pack: str | None
    expected_outcome: ExpectedOutcome
    expected_error_type: ErrorType | None = None
    allow_retry_recovery: bool = False
    order_start: str | None = None
    order_end: str | None = None
    opportunity_status: str = "open"
    # For composite tasks, degraded may also be acceptable.
    accept_degraded: bool = False


DATASET_VERSION = "2026-12-07.v1"

EVAL_DATASET: list[EvalTask] = [
    EvalTask(
        task_id="T001",
        description="查询客户基本资料",
        intent="profile",
        customer_id="CUST-001",
        fault_pack=None,
        expected_outcome="success",
    ),
    EvalTask(
        task_id="T002",
        description="查询客户订单",
        intent="orders",
        customer_id="CUST-001",
        fault_pack=None,
        expected_outcome="success",
    ),
    EvalTask(
        task_id="T003",
        description="查询客户商机",
        intent="opportunities",
        customer_id="CUST-001",
        fault_pack=None,
        expected_outcome="success",
    ),
    EvalTask(
        task_id="T004",
        description="汇总客户资料、订单和商机",
        intent="summary",
        customer_id="CUST-001",
        fault_pack=None,
        expected_outcome="success",
    ),
    EvalTask(
        task_id="T005",
        description="查询订单（第一次超时，重试后成功）",
        intent="orders",
        customer_id="CUST-001",
        fault_pack="order_timeout_once",
        expected_outcome="success",
        allow_retry_recovery=True,
    ),
    EvalTask(
        task_id="T006",
        description="查询订单（日期格式错误，不盲目重试）",
        intent="orders",
        customer_id="CUST-001",
        fault_pack="order_invalid_date",
        expected_outcome="failed",
        expected_error_type=ErrorType.VALIDATION_ERROR,
    ),
    EvalTask(
        task_id="T007",
        description="查询订单（开始日期晚于结束日期）",
        intent="orders",
        customer_id="CUST-001",
        fault_pack=None,
        expected_outcome="failed",
        expected_error_type=ErrorType.VALIDATION_ERROR,
        order_start="2026-12-01",
        order_end="2026-09-01",
    ),
    EvalTask(
        task_id="T008",
        description="查询不存在的客户",
        intent="profile",
        customer_id="CUST-999",
        fault_pack=None,
        expected_outcome="failed",
        expected_error_type=ErrorType.NOT_FOUND,
    ),
    EvalTask(
        task_id="T009",
        description="查询订单（权限不足，不重试）",
        intent="orders",
        customer_id="CUST-001",
        fault_pack="order_permission_denied",
        expected_outcome="failed",
        expected_error_type=ErrorType.PERMISSION_ERROR,
    ),
    EvalTask(
        task_id="T010",
        description="综合客户分析（一个工具超时，恢复后完成）",
        intent="analyze",
        customer_id="CUST-001",
        fault_pack="order_timeout_once_for_composite",
        expected_outcome="success",
        allow_retry_recovery=True,
        accept_degraded=True,
    ),
]


def get_task(task_id: str) -> EvalTask:
    for task in EVAL_DATASET:
        if task.task_id == task_id:
            return task
    raise KeyError(f"Unknown task_id: {task_id}")


def outcome_matches(task: EvalTask, actual: Status) -> bool:
    if actual.value == task.expected_outcome:
        return True
    if task.accept_degraded and actual == Status.DEGRADED:
        return True
    return False
