from crm_eval.agent.tool_selector import AgentState
from crm_eval.verifier.verifier import verify_analysis


def test_order_total_and_evidence_mapping():
    state = AgentState(
        customer_id="CUST-001",
        intent="summary",
        profile={
            "customer_id": "CUST-001",
            "customer_name": "Example Company",
            "industry": "Manufacturing",
            "country": "Japan",
            "status": "active",
        },
        orders={
            "items": [{"order_id": "ORD-1", "amount": 100}, {"order_id": "ORD-2", "amount": 50}],
            "total": 2,
        },
        opportunities={
            "items": [{"opportunity_id": "OPP-1", "status": "open", "stage": "proposal", "amount": 1, "name": "x", "currency": "USD"}],
            "total": 1,
        },
    )
    result = verify_analysis(
        state,
        expected_facts={
            "expected_order_total": 150,
            "expected_opportunity_status": "open",
            "claimed": {"customer_name": "Example Company"},
        },
        evidence_ids=["EVD-1", "EVD-2", "EVD-3"],
    )
    assert result.passed
    assert result.evidence_map["order_facts"] == "order.list"
    assert result.checks["order_total_ok"] is True


def test_unsupported_claim_without_orders():
    state = AgentState(customer_id="CUST-001", intent="profile", profile={"status": "active"})
    result = verify_analysis(
        state,
        expected_facts={"claimed": {"order_total_amount": 999}},
    )
    assert "order_total_without_orders" in result.unsupported_claims
    assert result.passed is False
