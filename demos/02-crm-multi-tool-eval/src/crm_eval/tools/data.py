from __future__ import annotations

from crm_eval.schemas import (
    CustomerProfile,
    OpportunityItem,
    OpportunityListOutput,
    OrderItem,
    OrderListOutput,
)

CUSTOMERS: dict[str, CustomerProfile] = {
    "CUST-001": CustomerProfile(
        customer_id="CUST-001",
        customer_name="Example Company",
        industry="Manufacturing",
        country="Japan",
        status="active",
    ),
    "CUST-002": CustomerProfile(
        customer_id="CUST-002",
        customer_name="Northwind Trading",
        industry="Retail",
        country="USA",
        status="active",
    ),
    "CUST-003": CustomerProfile(
        customer_id="CUST-003",
        customer_name="Silent Peak Ltd",
        industry="Logistics",
        country="Germany",
        status="inactive",
    ),
}

ORDERS: dict[str, OrderListOutput] = {
    "CUST-001": OrderListOutput(
        items=[
            OrderItem(
                order_id="ORD-1001",
                amount=12000,
                currency="USD",
                status="completed",
                created_at="2026-10-15",
            ),
            OrderItem(
                order_id="ORD-1002",
                amount=4500,
                currency="USD",
                status="completed",
                created_at="2026-11-02",
            ),
        ],
        total=2,
    ),
    "CUST-002": OrderListOutput(
        items=[
            OrderItem(
                order_id="ORD-2001",
                amount=800,
                currency="USD",
                status="completed",
                created_at="2026-09-20",
            )
        ],
        total=1,
    ),
    "CUST-003": OrderListOutput(items=[], total=0),
}

OPPORTUNITIES: dict[str, OpportunityListOutput] = {
    "CUST-001": OpportunityListOutput(
        items=[
            OpportunityItem(
                opportunity_id="OPP-1001",
                name="Annual Supply Contract",
                amount=50000,
                currency="USD",
                stage="proposal",
                status="open",
            ),
            OpportunityItem(
                opportunity_id="OPP-1002",
                name="Spare Parts Bundle",
                amount=8000,
                currency="USD",
                stage="closed_won",
                status="closed",
            ),
        ],
        total=2,
    ),
    "CUST-002": OpportunityListOutput(
        items=[
            OpportunityItem(
                opportunity_id="OPP-2001",
                name="Store Expansion",
                amount=15000,
                currency="USD",
                stage="qualification",
                status="open",
            )
        ],
        total=1,
    ),
    "CUST-003": OpportunityListOutput(items=[], total=0),
}


def filter_orders(customer_id: str, start: str, end: str) -> OrderListOutput:
    base = ORDERS.get(customer_id)
    if base is None:
        return OrderListOutput(items=[], total=0)
    items = [i for i in base.items if start <= i.created_at <= end]
    return OrderListOutput(items=items, total=len(items))


def filter_opportunities(customer_id: str, status: str) -> OpportunityListOutput:
    base = OPPORTUNITIES.get(customer_id)
    if base is None:
        return OpportunityListOutput(items=[], total=0)
    if status == "all":
        return base
    items = [i for i in base.items if i.status == status]
    return OpportunityListOutput(items=items, total=len(items))
