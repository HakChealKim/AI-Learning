# 如何运行

## 安装

```bash
cd demos/04-crm-tool-retrieval
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

默认路径不需要 API key。

## Demo

```bash
python -m crm_tool_retrieval demo
python -m crm_tool_retrieval demo --query "查询 CUST-001 的订单" --show-stages
python -m crm_tool_retrieval demo --query "那订单呢？" --history '[{"role":"user","content":"查看 CUST-001 的客户详情"}]'
python -m crm_tool_retrieval retrieve --query "统计 CUST-002 的订单金额"
```

CLI 会分别打印 BM25、Embedding、RRF。若默认 embedding 为 stand-in，输出会写明 `hashing-standin-v1`。

可选记录一次 mock 执行：

```bash
python -m crm_tool_retrieval demo --query "查看 CUST-001 的客户详情" --execute
```

## 建索引

```bash
python -m crm_tool_retrieval index
```

产物：`artifacts/indexes/tool_index.json`

## 评测

```bash
python -m crm_tool_retrieval eval --all
```

产物：

- `artifacts/evaluations/week4_variant_{A,B,C,D}.json`
- `artifacts/reports/week4_recall_failures.json`
- `artifacts/reports/week4_performance_comparison.json`
- `artifacts/reports/week4_performance_comparison.md`
- `artifacts/reports/week4_experiment_report.md`
- `docs/EXPERIMENT_REPORT.md`

## 测试

```bash
pytest
```
