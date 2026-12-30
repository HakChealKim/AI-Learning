# Week 4 — CRM Agent Tool Retrieval Engine

独立的 CRM 工具检索实验：Tool Registry、规则 Query Generator、BM25、可替换 Embedding、RRF 混合检索、必召保护、规则 Reranker。检索与 MCP Provider 解耦。默认路径不用 LLM，也不需要 API key。

当前环境没有真实 embedding 模型或 API，Embedding 默认是本地 stand-in `hashing-standin-v1`。CLI、索引产物和实验报告都会标明这一点，stand-in 分数不是训练向量模型成绩。

架构与运行说明见 [docs/](docs/README.md)。

## 安装

```bash
cd demos/04-crm-tool-retrieval
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## 跑 Demo

```bash
python -m crm_tool_retrieval demo
python -m crm_tool_retrieval demo --query "查询 CUST-001 的订单" --show-stages
python -m crm_tool_retrieval retrieve --query "请综合分析客户 CUST-001"
python -m crm_tool_retrieval index
```

默认综合分析 `CUST-001`。产物：`artifacts/reports/week4_demo.json`、`artifacts/indexes/tool_index.json`。

## 跑评测

```bash
python -m crm_tool_retrieval eval --all
```

题库：`2026-12-30.crm-retrieval.v1`（100 题）。不修改、不替代 demo02 金标 `2026-03-14.agentbench.v1`。

对比组：

- A. Original Query + Embedding
- B. Query Rewrite + Embedding
- C. Query Rewrite + BM25 + Embedding + RRF
- D. Hybrid Retrieval + Mandatory Injection + Reranker

产物见 `artifacts/evaluations/` 与 `artifacts/reports/`。报告只记录本次实测。

## 测试

```bash
pytest
```

## 边界

- 默认检索路径不执行 MCP；`--execute` 才走本地 CRM mock adapter
- 必召注入只进入候选集，并记录原因
- 权限过滤不看语义分数
- Embedding / Reranker 走统一接口，后续可替换
- Token 消耗是确定性估算，不是模型账单
- 不新增 Web 页，不 republish
