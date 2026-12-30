from crm_tool_retrieval.registry.catalog import build_default_registry
from crm_tool_retrieval.retrieve.bm25 import BM25Retriever
from crm_tool_retrieval.retrieve.embedding import EmbeddingRetriever, HashingStandinEmbedding
from crm_tool_retrieval.retrieve.hybrid import HybridRetriever
from crm_tool_retrieval.retrieve.tokenize import tokenize


def test_chinese_tokenizer_uses_dictionary():
    tokens = tokenize("请做订单统计")
    assert "订单" in tokens or "订单统计" in tokens


def test_bm25_returns_topk_with_scores():
    tools = build_default_registry().list_tools()
    hits = BM25Retriever(tools).search("客户详情 档案", top_k=5)
    assert len(hits) == 5
    assert hits[0].score >= hits[-1].score
    assert hits[0].source == "bm25"


def test_embedding_standin_is_labeled():
    provider = HashingStandinEmbedding()
    assert provider.is_standin is True
    assert provider.name == "hashing-standin-v1"
    tools = build_default_registry().list_tools()
    hits = EmbeddingRetriever(tools, provider=provider).search("订单列表", top_k=3)
    assert hits[0].extras["embedding_is_standin"] is True


def test_rrf_deduplicates_candidates():
    tools = build_default_registry().list_tools()
    bm25 = BM25Retriever(tools)
    emb = EmbeddingRetriever(tools)
    hybrid = HybridRetriever(bm25, emb)
    _, _, fused = hybrid.search("商机分析", top_k=5)
    names = [h.tool_name for h in fused]
    assert len(names) == len(set(names))
    assert all(h.source == "rrf" for h in fused)
