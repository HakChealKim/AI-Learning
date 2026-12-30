# 技术架构说明

> 范围：Week 4 CRM Agent Tool Retrieval Engine。  
> 约束：全程 mock / 沙箱；检索与 MCP Provider 解耦；不伪造评测数字；默认路径无 API key。

---

## 1. 目标与定位

本周做一个**独立的工具检索实验切片**，回答：在 CRM Agent 面对更多工具时，怎样把候选工具找回来、怎样保护必召工具、怎样在可替换接口下比较检索策略。

它不是 Chatbot，也不替代 Week 3 的 Planner / Runtime。Week 3 源码不复制进本目录。

---

## 2. 主链路

```text
User Query (+ optional multi-turn history)
  -> Query Generator          [规则：意图 / 实体 / 能力 / 改写 / 多查询]
  -> BM25 Retriever           [工具文档 + 中文分词 + 业务词典]
  -> Embedding Retriever      [可替换 EmbeddingProvider]
  -> Hybrid Retriever         [RRF 融合 + 候选去重]
  -> Recall Protection        [必召注入 / 能力映射 / 依赖展开 / 权限过滤]
  -> Reranker & Tool Selector [默认可替换规则打分]
  -> Candidate + Selected tools
可选 Demo 路径才调用 ToolProvider 执行 mock CRM
```

检索默认**不执行** MCP 工具。必召注入只把工具放进候选集，并记录注入原因。

---

## 3. 模块

### 3.1 Tool Registry
每条工具包含：`tool_name, description, domain, capabilities, intent_types, search_aliases, required_params, dependencies, permissions, read_only`。  
目录覆盖客户查询、客户详情、联系人、订单、订单统计、销售跟进、商机、综合分析，以及管理/导出等干扰工具。上周三工具名仍保留为目录中的画像/订单/商机能力对照，但本周检索目录独立。

### 3.2 Query Generator
规则实现。输出结构化 JSON：`intent, entities, capabilities, rewritten_query, queries[]`。  
多轮题从 history 继承 `customer_id`。LLM 不作为默认路径，也不能替换检索。

### 3.3 BM25 Retriever
Tool Document Builder 拼接名称、描述、别名、能力、意图。中文分词使用业务词典最长匹配，剩余汉字补 unigram/bigram。支持 Top-K。

### 3.4 Embedding Retriever
对工具描述做向量、对查询做向量、余弦相似度、Top-K。  
`EmbeddingProvider` 可替换。当前环境没有真实 embedding API/模型，默认 `hashing-standin-v1`。README、CLI 和实验报告都标明这是 stand-in，分数不是真实向量模型成绩。

### 3.5 Hybrid Retriever
BM25 与 Embedding 分别取候选，RRF 融合，按 `tool_name` 去重。

### 3.6 Recall Protection
- Mandatory Tool Injection：按意图把必召工具放入候选，记录 reason
- Capability Mapping：能力落到工具
- Dependency Expansion：补依赖
- Permission Filtering：只看权限集合，不看语义分数

### 3.7 Reranker & Tool Selector
默认可替换 `rule-score-v1`：意图匹配、能力重叠、别名、只读偏好、必填参数是否齐。  
Selector 给出适用工具和组合建议，并记录缺失参数。默认不是 LLM。

### 3.8 Provider
`ToolProvider.call(tool_name, arguments)`。本地适配器读取与既有 CRM mock 一致的 CUST-001/002/003 档案、订单、商机，并补充联系人与跟进。检索模块不 import 执行细节。

---

## 4. 对比实验

| 组 | 能力 |
|----|------|
| A | Original Query + Embedding |
| B | Query Rewrite + Embedding |
| C | Query Rewrite + BM25 + Embedding + RRF |
| D | Hybrid Retrieval + Mandatory Injection + Reranker |

指标：Recall@K、Required Tool Coverage、Precision@K、Tool Selection Accuracy、Token Consumption（估算）、Retrieval Latency、End-to-End Task Success。  
数字只来自实际运行。E2E 成功定义为：必召工具均被选中，且这些工具在本地 mock adapter 上执行无错误。空列表算成功。

本周题库：`2026-12-30.crm-retrieval.v1`，不少于 100 题。不修改 `2026-03-14.agentbench.v1`。

---

## 5. 目录

```text
demos/04-crm-tool-retrieval/
  config/                 # retrieval.yaml, keywords.yaml
  fixtures/benchmark/     # 本周检索题库
  src/crm_tool_retrieval/
  tests/
  docs/
  artifacts/
```

与 `demos/01` / `02` 一样自带 README、依赖和运行说明。不新增 Web 页，不 republish crm-ahe-lab。
