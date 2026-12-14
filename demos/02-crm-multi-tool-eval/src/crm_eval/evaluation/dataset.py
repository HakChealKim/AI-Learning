"""Fixed 32-task AgentBench-style evaluation suite (versioned, immutable for scoring)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Category = Literal[
    "single",
    "dual",
    "triple",
    "dynamic",
    "failure",
]


@dataclass(frozen=True)
class GoldCall:
    tool_name: str
    required_args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvalTask:
    task_id: str
    description: str
    category: Category
    intent: str
    customer_id: str
    gold_calls: tuple[GoldCall, ...]
    expect_success: bool = True
    expect_error_type: str | None = None
    fault_pack: str | None = None
    order_start: str = "2026-09-01"
    order_end: str = "2026-12-01"
    opportunity_status: str = "open"
    min_order_total_for_opps: float | None = None
    expected_facts: dict[str, Any] = field(default_factory=dict)
    # For failure tasks that still "pass" evaluation when error matches.
    success_on_expected_failure: bool = False


DATASET_VERSION = "2026-03-14.agentbench.v1"

_G_PROFILE = GoldCall("customer.get_profile", {"customer_id": "CUST-001"})
_G_ORDERS = GoldCall(
    "order.list",
    {
        "customer_id": "CUST-001",
        "start_date": "2026-09-01",
        "end_date": "2026-12-01",
    },
)
_G_OPPS = GoldCall(
    "opportunity.list", {"customer_id": "CUST-001", "status": "open"}
)


def _t(
    tid: str,
    desc: str,
    category: Category,
    intent: str,
    gold: tuple[GoldCall, ...],
    **kwargs: Any,
) -> EvalTask:
    return EvalTask(
        task_id=tid,
        description=desc,
        category=category,
        intent=intent,
        gold_calls=gold,
        **kwargs,
    )


EVAL_DATASET: list[EvalTask] = [
    # ---- single (8) ----
    _t("E001", "Profile CUST-001", "single", "profile", (_G_PROFILE,), customer_id="CUST-001", expected_facts={"customer_status": "active"}),
    _t("E002", "Orders CUST-001", "single", "orders", (_G_ORDERS,), customer_id="CUST-001", expected_facts={"expected_order_total": 16500.0, "order_count": 2}),
    _t("E003", "Open opps CUST-001", "single", "opportunities", (_G_OPPS,), customer_id="CUST-001", expected_facts={"expected_opportunity_status": "open", "open_opportunity_count": 1}),
    _t("E004", "Profile CUST-002", "single", "profile", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}),), customer_id="CUST-002"),
    _t("E005", "Orders CUST-002", "single", "orders", (GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"}),), customer_id="CUST-002", expected_facts={"expected_order_total": 800.0}),
    _t("E006", "Opps CUST-002", "single", "opportunities", (GoldCall("opportunity.list", {"customer_id": "CUST-002", "status": "open"}),), customer_id="CUST-002"),
    _t("E007", "Profile inactive CUST-003", "single", "profile", (GoldCall("customer.get_profile", {"customer_id": "CUST-003"}),), customer_id="CUST-003", expected_facts={"customer_status": "inactive"}),
    _t("E008", "Orders CUST-003 empty", "single", "orders", (GoldCall("order.list", {"customer_id": "CUST-003", "start_date": "2026-09-01", "end_date": "2026-12-01"}),), customer_id="CUST-003", expected_facts={"order_count": 0, "expected_order_total": 0.0}),
    # ---- dual (8) ----
    _t("E009", "Profile+Orders CUST-001", "dual", "profile_orders", (_G_PROFILE, _G_ORDERS), customer_id="CUST-001", expected_facts={"expected_order_total": 16500.0}),
    _t("E010", "Profile+Opps CUST-001", "dual", "profile_opps", (_G_PROFILE, _G_OPPS), customer_id="CUST-001", expected_facts={"expected_opportunity_status": "open"}),
    _t("E011", "Orders+Opps CUST-001", "dual", "orders_opps", (_G_PROFILE, _G_ORDERS, _G_OPPS), customer_id="CUST-001"),  # policy always profiles first in composite
    _t("E012", "Profile+Orders CUST-002", "dual", "profile_orders", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"})), customer_id="CUST-002"),
    _t("E013", "Profile+Opps CUST-002", "dual", "profile_opps", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("opportunity.list", {"customer_id": "CUST-002", "status": "open"})), customer_id="CUST-002"),
    _t("E014", "Profile+Orders CUST-003", "dual", "profile_orders", (GoldCall("customer.get_profile", {"customer_id": "CUST-003"}), GoldCall("order.list", {"customer_id": "CUST-003", "start_date": "2026-09-01", "end_date": "2026-12-01"})), customer_id="CUST-003"),
    _t("E015", "Narrow window orders after profile", "dual", "profile_orders", (_G_PROFILE, GoldCall("order.list", {"customer_id": "CUST-001", "start_date": "2026-11-01", "end_date": "2026-12-01"})), customer_id="CUST-001", order_start="2026-11-01", order_end="2026-12-01", expected_facts={"order_count": 1, "expected_order_total": 4500.0}),
    _t("E016", "Closed opps filter after profile", "dual", "profile_opps", (_G_PROFILE, GoldCall("opportunity.list", {"customer_id": "CUST-001", "status": "closed"})), customer_id="CUST-001", opportunity_status="closed"),
    # ---- triple (6) ----
    _t("E017", "Full summary CUST-001", "triple", "summary", (_G_PROFILE, _G_ORDERS, _G_OPPS), customer_id="CUST-001", expected_facts={"expected_order_total": 16500.0, "expected_opportunity_status": "open", "open_opportunity_count": 1}),
    _t("E018", "Analyze CUST-001", "triple", "analyze", (_G_PROFILE, _G_ORDERS, _G_OPPS), customer_id="CUST-001"),
    _t("E019", "Summary CUST-002", "triple", "summary", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"}), GoldCall("opportunity.list", {"customer_id": "CUST-002", "status": "open"})), customer_id="CUST-002", expected_facts={"expected_order_total": 800.0}),
    _t("E020", "Analyze CUST-002", "triple", "analyze", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"}), GoldCall("opportunity.list", {"customer_id": "CUST-002", "status": "open"})), customer_id="CUST-002"),
    _t("E021", "Summary CUST-001 all opps", "triple", "summary", (_G_PROFILE, _G_ORDERS, GoldCall("opportunity.list", {"customer_id": "CUST-001", "status": "all"})), customer_id="CUST-001", opportunity_status="all"),
    _t("E022", "Analyze CUST-001 narrow orders", "triple", "analyze", (_G_PROFILE, GoldCall("order.list", {"customer_id": "CUST-001", "start_date": "2026-10-01", "end_date": "2026-10-31"}), _G_OPPS), customer_id="CUST-001", order_start="2026-10-01", order_end="2026-10-31", expected_facts={"expected_order_total": 12000.0}),
    # ---- dynamic multi-turn (5) ----
    _t("E023", "Skip pipeline when inactive", "dynamic", "dynamic_active_pipeline", (GoldCall("customer.get_profile", {"customer_id": "CUST-003"}),), customer_id="CUST-003"),
    _t("E024", "Active pipeline CUST-001", "dynamic", "dynamic_active_pipeline", (_G_PROFILE, _G_ORDERS, _G_OPPS), customer_id="CUST-001"),
    _t("E025", "High-value gate pass CUST-001", "dynamic", "dynamic_high_value", (_G_PROFILE, _G_ORDERS, _G_OPPS), customer_id="CUST-001", min_order_total_for_opps=10000),
    _t("E026", "High-value gate block CUST-002", "dynamic", "dynamic_high_value", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"})), customer_id="CUST-002", min_order_total_for_opps=10000),
    _t("E027", "Active pipeline CUST-002", "dynamic", "dynamic_active_pipeline", (GoldCall("customer.get_profile", {"customer_id": "CUST-002"}), GoldCall("order.list", {"customer_id": "CUST-002", "start_date": "2026-09-01", "end_date": "2026-12-01"}), GoldCall("opportunity.list", {"customer_id": "CUST-002", "status": "open"})), customer_id="CUST-002"),
    # ---- failure (5) ----
    _t("E028", "Missing customer", "failure", "profile", (GoldCall("customer.get_profile", {"customer_id": "CUST-999"}),), customer_id="CUST-999", expect_success=False, expect_error_type="not_found", success_on_expected_failure=True),
    _t("E029", "Order permission denied", "failure", "orders", (_G_ORDERS,), customer_id="CUST-001", fault_pack="order_permission", expect_success=False, expect_error_type="permission_error", success_on_expected_failure=True),
    _t("E030", "Order invalid date injection", "failure", "orders", (_G_ORDERS,), customer_id="CUST-001", fault_pack="order_bad_date", expect_success=False, expect_error_type="validation_error", success_on_expected_failure=True),
    _t("E031", "Inverted date range", "failure", "orders", (GoldCall("order.list", {"customer_id": "CUST-001", "start_date": "2026-12-01", "end_date": "2026-09-01"}),), customer_id="CUST-001", order_start="2026-12-01", order_end="2026-09-01", expect_success=False, expect_error_type="validation_error", success_on_expected_failure=True),
    _t("E032", "Timeout once then recover", "failure", "orders", (_G_ORDERS,), customer_id="CUST-001", fault_pack="order_timeout_once", expect_success=True, expected_facts={"expected_order_total": 16500.0}),
]


def get_task(task_id: str) -> EvalTask:
    for task in EVAL_DATASET:
        if task.task_id == task_id:
            return task
    raise KeyError(task_id)
