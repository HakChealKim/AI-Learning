"""Turn demo02 gold tasks into Week 3 natural-language requests."""

from __future__ import annotations

from agent_system_lab.evaluation.dataset import EvalTask
from agent_system_lab.models import IntentLabel, UserTurnRequest

INTENT_ALLOWLIST: dict[str, set[IntentLabel]] = {
    "profile": {IntentLabel.CUSTOMER_PROFILE},
    "orders": {IntentLabel.CUSTOMER_PURCHASE},
    "opportunities": {IntentLabel.CUSTOMER_OPPORTUNITY},
    "profile_orders": {IntentLabel.CUSTOMER_PURCHASE},
    "profile_opps": {IntentLabel.CUSTOMER_OPPORTUNITY},
    "orders_opps": {IntentLabel.CUSTOMER_COMPREHENSIVE},
    "summary": {IntentLabel.CUSTOMER_COMPREHENSIVE},
    "analyze": {IntentLabel.CUSTOMER_COMPREHENSIVE},
    "dynamic_active_pipeline": {IntentLabel.CUSTOMER_COMPREHENSIVE},
    "dynamic_high_value": {IntentLabel.CUSTOMER_COMPREHENSIVE},
}

STATUS_PHRASE = {
    "open": "开放",
    "closed": "已关闭",
    "all": "全部",
}


def query_for_task(task: EvalTask) -> str:
    customer = task.customer_id
    window = f"{task.order_start} 到 {task.order_end}"
    status = STATUS_PHRASE.get(task.opportunity_status, task.opportunity_status)
    intent = task.intent
    if intent == "profile":
        return f"查看客户 {customer} 的档案"
    if intent == "orders":
        return f"查询客户 {customer} 的订单 {window}"
    if intent == "opportunities":
        return f"查询客户 {customer} 的{status}商机"
    if intent == "profile_orders":
        return f"查看客户 {customer} 的档案和订单 {window}"
    if intent == "profile_opps":
        return f"查看客户 {customer} 的档案和{status}商机"
    if intent == "orders_opps":
        return f"查询客户 {customer} 的订单和商机 {window}"
    return f"请综合分析客户 {customer} 的档案、订单和{status}商机 {window}"


def request_for_task(
    task: EvalTask,
    *,
    user_id: str = "eval-user",
    tenant_id: str = "tenant-eval",
) -> UserTurnRequest:
    return UserTurnRequest(
        user_id=user_id,
        tenant_id=tenant_id,
        query=query_for_task(task),
        task_id=task.task_id,
        fault_pack=task.fault_pack,
    )


def intent_matches(task: EvalTask, predicted: IntentLabel | str) -> bool:
    allowed = INTENT_ALLOWLIST.get(task.intent, set())
    label = predicted if isinstance(predicted, IntentLabel) else IntentLabel(predicted)
    return label in allowed
