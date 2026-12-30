from crm_tool_retrieval.pipeline import RetrievalEngine
from crm_tool_retrieval.provider.mock_crm import LocalCrmMockAdapter
from crm_tool_retrieval.rank.reranker import RuleScoreReranker


def test_pipeline_records_stage_scores():
    engine = RetrievalEngine()
    result = engine.retrieve("查询 CUST-001 的订单", variant="D")
    assert result.trace.bm25
    assert result.trace.embedding
    assert result.trace.rrf
    assert result.trace.rerank
    assert result.trace.embedding_is_standin is True
    assert result.trace.query_plan.intent == "ORDER_QUERY"


def test_cli_variants_keep_embedding_label():
    engine = RetrievalEngine()
    for variant in ("A", "B", "C", "D"):
        result = engine.retrieve("CUST-001 的客户详情", variant=variant)
        assert result.trace.variant == variant
        assert result.candidate_count >= 1


def test_default_reranker_is_deterministic():
    engine = RetrievalEngine()
    a = engine.retrieve("分析 CUST-001 的商机", variant="D")
    b = engine.retrieve("分析 CUST-001 的商机", variant="D")
    assert [h.tool_name for h in a.trace.rerank] == [h.tool_name for h in b.trace.rerank]
    assert isinstance(engine.reranker, RuleScoreReranker)


def test_provider_is_separate_from_retrieval():
    engine = RetrievalEngine()
    result = engine.retrieve("查看 CUST-001 的销售跟进", variant="D")
    adapter = LocalCrmMockAdapter()
    # Retrieval selected tools; execution is a separate call.
    payload = adapter.call("followup.list", {"customer_id": "CUST-001"})
    assert payload["success"] is True
    assert "followup.list" in result.candidate_tools or "followup.list" in result.selected_tools
