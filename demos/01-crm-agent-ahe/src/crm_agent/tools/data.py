"""Fixed local fake CRM data for deterministic demos and evals."""

from __future__ import annotations

from crm_agent.schemas import (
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
            )
        ],
        total=1,
    ),
    "CUST-002": OpportunityListOutput(
        items=[
            OpportunityItem(
                opportunity_id="OPP-2001",
                name="Store Expansion",
                amount=15000,
                currency="USD",
                stage="qualification",
            )
        ],
        total=1,
    ),
}


def filter_orders(
    customer_id: str, start_date: str, end_date: str
) -> OrderListOutput:
    base = ORDERS.get(customer_id)
    if base is None:
        return OrderListOutput(items=[], total=0)
    items = [
        item
        for item in base.items
        if start_date <= item.created_at <= end_date
    ]
    return OrderListOutput(items=items, total=len(items))


def filter_opportunities(
    customer_id: str, status: str
) -> OpportunityListOutput:
    base = OPPORTUNITIES.get(customer_id)
    if base is None:
        return OpportunityListOutput(items=[], total=0)
    if status == "all":
        return base
    # Fake data uses stage, not CRM status; treat "open" as non-closed stages.
    open_stages = {"proposal", "qualification", "negotiation"}
    if status == "open":
        items = [item for item in base.items if item.stage in open_stages]
    else:
        items = [item for item in base.items if item.stage == status]
    return OpportunityListOutput(items=items, total=len(items))
