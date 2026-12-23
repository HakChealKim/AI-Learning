from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from agent_system_lab.cli import main
from agent_system_lab.evaluation.adapter import query_for_task, request_for_task
from agent_system_lab.evaluation.dataset import DATASET_VERSION, EVAL_DATASET, get_task
from agent_system_lab.evaluation.harness import EvalHarness
from agent_system_lab.evaluation.metrics import aggregate
from agent_system_lab.evaluation.variants import build_week3_runtime
from agent_system_lab.models import AgentVariant, EvalTaskScore
from agent_system_lab.storage.eval_store import SqliteEvalStore


def test_loads_immutable_demo02_dataset() -> None:
    assert DATASET_VERSION == "2026-03-14.agentbench.v1"
    assert len(EVAL_DATASET) == 32
    ids = [task.task_id for task in EVAL_DATASET]
    assert ids[0] == "E001"
    assert ids[-1] == "E032"
    snapshot = deepcopy(
        [
            {
                "task_id": task.task_id,
                "gold": [(call.tool_name, dict(call.required_args)) for call in task.gold_calls],
            }
            for task in EVAL_DATASET
        ]
    )
    EvalHarness().run(agent_variant=AgentVariant.D, tasks=[get_task("E001")])
    after = [
        {
            "task_id": task.task_id,
            "gold": [(call.tool_name, dict(call.required_args)) for call in task.gold_calls],
        }
        for task in EVAL_DATASET
    ]
    assert after == snapshot


def test_adapter_e017_e031_e029() -> None:
    e017 = get_task("E017")
    req = request_for_task(e017)
    assert "CUST-001" in req.query
    assert req.fault_pack is None
    assert "2026-09-01" in req.query and "2026-12-01" in req.query

    e031 = get_task("E031")
    query = query_for_task(e031)
    assert "2026-12-01" in query and "2026-09-01" in query
    assert query.index("2026-12-01") < query.index("2026-09-01")

    e029 = get_task("E029")
    assert request_for_task(e029).fault_pack == "order_permission"


def test_intent_extracts_closed_and_all_opportunity_status(memory_runtime) -> None:
    session = memory_runtime.sessions.get_or_create(
        session_id=None, user_id="u1", tenant_id="t1"
    )
    closed = memory_runtime.intent.recognize(
        query="查看客户 CUST-001 的档案和已关闭商机", session=session
    )
    assert closed.entities["opportunity_status"] == "closed"
    all_status = memory_runtime.intent.recognize(
        query="请综合分析客户 CUST-001 的档案、订单和全部商机 2026-09-01 到 2026-12-01",
        session=session,
    )
    assert all_status.entities["opportunity_status"] == "all"


def test_d_variant_e017_e008_e032() -> None:
    harness = EvalHarness()
    e017 = harness.run(agent_variant="D", tasks=[get_task("E017")]).scores[0]
    assert e017.trace_id
    runtime = build_week3_runtime(AgentVariant.D)
    response = runtime.handle(request_for_task(get_task("E017")))
    assert response.report is not None
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert any(rid.startswith("ORD-") for rid in record_ids)
    assert any(rid.startswith("OPP-") for rid in record_ids)
    assert response.verification is not None
    assert response.verification.skipped is False

    empty = runtime.handle(request_for_task(get_task("E008")))
    assert empty.report is not None
    assert empty.report.query_failed is False
    # Week 3 profiles first; CUST-003 inactive stops before orders.
    # Empty vs failure is still distinguishable on a direct empty-order query.
    empty_orders = runtime.handle(
        request_for_task(get_task("E002")).model_copy(
            update={"query": "查询客户 CUST-001 的订单 2026-09-01 到 2026-09-02"}
        )
    )
    assert empty_orders.report is not None
    assert empty_orders.report.empty_result is True
    assert empty_orders.report.query_failed is False

    timeout = runtime.handle(request_for_task(get_task("E032")))
    assert timeout.error is None
    events = getattr(timeout, "_trace_events")
    assert any(event["event_type"] == "RETRY" for event in events)


def test_a_baseline_runs_without_editing_demo02() -> None:
    before = Path(__file__).resolve().parents[2] / "02-crm-multi-tool-eval" / "src" / "crm_eval" / "agent" / "loop.py"
    stamp = before.stat().st_mtime
    score = EvalHarness().run(agent_variant="A", tasks=[get_task("E017")]).scores[0]
    assert score.variant == AgentVariant.A
    assert score.selected_tools
    assert before.stat().st_mtime == stamp


def test_bcd_switches() -> None:
    req = request_for_task(get_task("E017"))
    b = build_week3_runtime(AgentVariant.B).handle(req)
    c = build_week3_runtime(AgentVariant.C).handle(req)
    d = build_week3_runtime(AgentVariant.D).handle(req)
    assert b.plan is None
    assert c.plan is not None
    assert d.plan is not None
    assert d.verification is not None and d.verification.skipped is False
    assert b.verification is not None and b.verification.skipped is True
    assert c.verification is not None and c.verification.skipped is True


def test_metric_aggregation_recovery_null_when_no_events() -> None:
    scores = [
        EvalTaskScore(
            task_id="T1",
            variant=AgentVariant.D,
            passed=True,
            tool_selection_correct=True,
            parameter_correct=True,
            evidence_coverage=1.0,
            claim_evidence_coverage=1.0,
            tool_calls=2,
            latency_ms=10,
            intent_correct=True,
            execution_success=True,
            hallucination=False,
            recoverable_event=False,
            estimated_tokens=100,
        ),
        EvalTaskScore(
            task_id="T2",
            variant=AgentVariant.D,
            passed=False,
            tool_selection_correct=False,
            parameter_correct=False,
            evidence_coverage=0.5,
            claim_evidence_coverage=0.5,
            tool_calls=1,
            latency_ms=20,
            intent_correct=True,
            execution_success=False,
            hallucination=True,
            recoverable_event=False,
            estimated_tokens=50,
        ),
    ]
    metrics = aggregate(scores)
    assert metrics.total_tasks == 2
    assert metrics.task_success_rate == 0.5
    assert metrics.recovery_success_rate is None
    recovered = scores[0].model_copy(
        update={"recoverable_event": True, "recovery_success": True}
    )
    metrics2 = aggregate([recovered, scores[1]])
    assert metrics2.recovery_success_rate == 1.0


def test_eval_store_tenant_isolation(tmp_path: Path) -> None:
    store = SqliteEvalStore(tmp_path / "eval.sqlite")
    run = EvalHarness(store=store, tenant_id="tenant-a").run(
        agent_variant="D", tasks=[get_task("E001")]
    )
    assert store.get(run_id=run.run_id, tenant_id="tenant-a") is not None
    assert store.get(run_id=run.run_id, tenant_id="tenant-b") is None


def test_e031_failure_is_not_empty_result() -> None:
    runtime = build_week3_runtime(AgentVariant.D)
    response = runtime.handle(request_for_task(get_task("E031")))
    assert response.report is not None
    assert response.report.query_failed is True
    assert response.report.empty_result is False
    score = EvalHarness().run(agent_variant="D", tasks=[get_task("E031")]).scores[0]
    assert score.failure_category != "failure_labeled_as_empty"
    assert score.error_code == "validation_error"


def test_cli_eval_variant_d_writes_metrics(tmp_path: Path, monkeypatch) -> None:
    out_dir = tmp_path / "evaluations"
    report_dir = tmp_path / "reports"
    monkeypatch.setattr("agent_system_lab.evaluation.harness.EVALUATIONS_DIR", out_dir)
    monkeypatch.setattr("agent_system_lab.evaluation.harness.REPORTS_DIR", report_dir)
    code = main(
        [
            "eval",
            "--variant",
            "D",
            "--task",
            "E017",
            "--sqlite",
            str(tmp_path / "eval.sqlite"),
        ]
    )
    assert code == 0
    payload = json.loads((out_dir / "week3_phase5_D.json").read_text(encoding="utf-8"))
    assert payload["dataset_version"] == "2026-03-14.agentbench.v1"
    assert "metrics" in payload
    assert payload["metrics"]["total_tasks"] == 1
