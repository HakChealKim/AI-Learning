from __future__ import annotations

from agent_system_lab.agent.verifier import RuleSelfVerifier
from agent_system_lab.cli import main
from agent_system_lab.evaluation.dataset import get_task
from agent_system_lab.evaluation.harness import EvalHarness
from agent_system_lab.evaluation.ragseo_dataset import DATASET_VERSION, RAGSEO_DATASET
from agent_system_lab.evaluation.ragseo_harness import run_ragseo_eval
from agent_system_lab.intent.recognizer import RuleIntentRecognizer
from agent_system_lab.mcp.registry import default_registry
from agent_system_lab.models import (
    AnalysisReport,
    EvidenceItem,
    IntentLabel,
    SessionRecord,
    ToolErrorCode,
    ToolResult,
    UserTurnRequest,
)
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import InMemorySessionPersistence


def _session() -> SessionRecord:
    return SessionManager(InMemorySessionPersistence()).get_or_create(
        session_id=None, user_id="u1", tenant_id="t1"
    )


def test_rag_intent_does_not_require_customer_id() -> None:
    intent = RuleIntentRecognizer().recognize(query="请检索文档：退货政策", session=_session())
    assert intent.intent == IntentLabel.RAG_SEARCH
    assert intent.requires_tools is True
    assert "customer_id" not in intent.entities
    assert intent.entities["query_text"] == "退货政策"


def test_seo_intent_extracts_page_id() -> None:
    intent = RuleIntentRecognizer().recognize(
        query="请分析网站内容 PAGE-001", session=_session()
    )
    assert intent.intent == IntentLabel.SEO_ANALYSIS
    assert intent.entities["page_id"] == "PAGE-001"
    assert intent.entities["seo_mode"] == "page"


def test_rag_hit_returns_doc_ids(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请检索文档：退货政策")
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["rag.search"]
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert any(item.startswith("DOC-") for item in record_ids)
    assert response.plan is not None
    assert response.verification is not None
    assert response.verification.passed is True


def test_rag_empty_is_not_query_failure(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请检索文档：量子纠缠烹饪")
    )
    assert response.error is None
    assert response.report is not None
    assert response.report.empty_result is True
    assert response.report.query_failed is False
    assert response.tool_results[0].empty_result is True


def test_rag_missing_query_fails_without_inventing_docs(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请做一次 RAG 文档搜索")
    )
    assert response.error is not None
    assert response.error.code == ToolErrorCode.INVALID_ARGUMENT
    assert response.tool_results == []
    assert response.report is None


def test_seo_page_analysis_returns_page_id(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请分析网站内容 PAGE-001")
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["seo.analyze_page"]
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert "PAGE-001" in record_ids


def test_seo_unknown_page_is_not_found(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请分析网站内容 PAGE-999")
    )
    assert response.error is not None
    assert response.error.code == ToolErrorCode.NOT_FOUND
    assert response.report is not None
    assert response.report.query_failed is True
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert record_ids == []
    assert response.tool_results[0].data is None


def test_keyword_research_returns_kw_and_no_search_volume(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(user_id="u1", tenant_id="t1", query="请做 SEO 关键词研究：退货政策")
    )
    assert response.error is None
    assert [item.tool for item in response.tool_results] == ["seo.keyword_research"]
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert any(item.startswith("KW-") for item in record_ids)
    joined = " ".join(response.report.uncertainties)
    assert "搜索量" in joined
    assert response.tool_results[0].data["search_volume"] is None


def test_verifier_rejects_unknown_doc_id() -> None:
    report = AnalysisReport(
        conclusion="检索命中一篇文档。",
        evidence=[
            EvidenceItem(
                claim="检索命中 DOC-999。",
                source_tool="rag.search",
                record_ids=["DOC-999"],
            )
        ],
    )
    raw = [
        ToolResult(
            success=True,
            tool="rag.search",
            data={"items": [{"doc_id": "DOC-001", "title": "退货政策"}], "total": 1},
            source="rag-mock-v1",
            record_count=1,
        )
    ]
    result = RuleSelfVerifier().verify(
        report, raw, trace_id="TRACE-TEST", tenant_id="t1"
    )
    assert result.passed is False
    assert any("DOC-999" in item for item in result.unsupported_claims)


def test_crm_comprehensive_still_uses_three_tools(memory_runtime: AgentRuntime) -> None:
    response = memory_runtime.handle(
        UserTurnRequest(
            user_id="u1",
            tenant_id="t1",
            query="请综合分析客户 CUST-001 的档案、订单和商机",
        )
    )
    assert response.intent.intent == IntentLabel.CUSTOMER_COMPREHENSIVE
    assert [item.tool for item in response.tool_results] == [
        "customer.get_profile",
        "order.list",
        "opportunity.list",
    ]
    record_ids = [rid for item in response.report.evidence for rid in item.record_ids]
    assert "CUST-001" in record_ids
    assert "ORD-1001" in record_ids
    assert "OPP-1001" in record_ids


def test_phase5_eval_e017_still_runs() -> None:
    run = EvalHarness().run(agent_variant="D", tasks=[get_task("E017")])
    assert run.scores[0].task_id == "E017"
    assert run.dataset_version == "2026-03-14.agentbench.v1"
    assert run.metrics.total_tasks == 1


def test_registry_keeps_crm_server_and_adds_ragseo() -> None:
    tools = {tool.tool_name: tool for tool in default_registry().list_tools(tenant_id="t1")}
    assert tools["customer.get_profile"].server_id == "crm-mock-v1"
    assert tools["rag.search"].server_id == "rag-mock-v1"
    assert tools["seo.analyze_page"].permission == "seo.read"


def test_ragseo_dataset_and_eval_cli(tmp_path, monkeypatch) -> None:
    assert DATASET_VERSION == "2026-12-24.ragseo.v1"
    assert [task.task_id for task in RAGSEO_DATASET] == [
        "R001",
        "R002",
        "R003",
        "S001",
        "S002",
        "S003",
    ]
    payload = run_ragseo_eval()
    assert payload["failed_tasks"] == []
    report_dir = tmp_path / "reports"
    monkeypatch.setattr("agent_system_lab.evaluation.ragseo_harness.REPORTS_DIR", report_dir)
    monkeypatch.setattr("agent_system_lab.cli.REPORTS_DIR", report_dir)
    code = main(["eval-ragseo", "--sqlite", str(tmp_path / "ragseo.sqlite")])
    assert code == 0
    assert (report_dir / "week3_phase6_ragseo_eval.json").exists()
