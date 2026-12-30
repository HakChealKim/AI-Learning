from crm_tool_retrieval.evaluation.dataset import DATASET_VERSION, load_benchmark
from crm_tool_retrieval.evaluation.metrics import recall_at_k, selection_accuracy
from crm_tool_retrieval.paths import BENCHMARK_PATH


def test_benchmark_version_and_size():
    assert DATASET_VERSION == "2026-12-30.crm-retrieval.v1"
    assert DATASET_VERSION != "2026-03-14.agentbench.v1"
    questions = load_benchmark()
    assert len(questions) >= 100
    categories = {q["category"] for q in questions}
    for cat in [
        "客户查询",
        "客户详情",
        "联系人查询",
        "订单查询",
        "订单统计",
        "销售跟进",
        "商机分析",
        "客户综合分析",
        "多工具组合任务",
        "多轮上下文任务",
    ]:
        assert cat in categories
    for q in questions:
        assert q["required_tools"]
        assert "optional_tools" in q
        assert "irrelevant_tools" in q


def test_metrics_helpers():
    assert recall_at_k(["a", "b"], ["a", "c"], 2) == 0.5
    assert selection_accuracy(["a"], ["z"], ["a", "b"]) == 1.0
    assert selection_accuracy(["a"], ["z"], ["a", "z"]) == 0.0


def test_benchmark_file_exists():
    assert BENCHMARK_PATH.exists()
