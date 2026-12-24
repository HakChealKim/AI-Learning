# Week 3 — AI Agent System Engineering Lab

Phase 6 可运行切片：在 Phase 5 的 32 题评测之上，补一条无 LLM key、无外网也能跑的 mock RAG / SEO 路径。检索是本地关键词重叠 stand-in，不是真实网站、真实搜索引擎或真实排名。报告只记录本次实测，不预填命中率或 SEO 分数。

架构文档见 [docs/](docs/README.md)。已确认并继续有效的边界：

- PostgreSQL 只保留设计；会话、计划、原文、记忆、验证记录和评测结果用 SQLite，单测用内存
- 默认规则 Intent；LLM 仅为抽象接口，不能直接改任务状态
- CLI 先行，无 FastAPI
- CRM 仍只用上周三工具；缺沟通/跟进/风险数据写入 `uncertainties`
- 只读依赖 demo02，不复制、不改写金标题库
- Day5 规则在 Week 3 内重写，不修改、不绑定 `demos/day5-evidence-verifier` 运行时
- A 组复用 demo02 `ReactivePolicy`，标明不是 LLM ReAct
- B/C/D 用 Runtime 开关切换，不复制三套业务代码
- 金标对不上就记失败，不为抬分改产品默认路径
- 无 LLM key；Cost 记录 tool calls 与 estimated_tokens，不是模型账单
- RAG / SEO 只用仓库内 mock 文档、页面快照和关键词表
- 单次 Demo 的 `verification.evidence_coverage` 只描述这一次运行，不是 suite 分数

Phase 2 已实现：子任务拆分、依赖、并行组、计划状态机与恢复。  
Phase 3 已实现：Observation 压缩、重复过滤、历史窗口、超预算降级、Memory 引用与租户隔离。  
Phase 4 已实现：Self Verifier 闸、Failure Recovery、`verification_reports`、Trace `VERIFY` / `RECOVER`。  
Phase 5 已实现：32 题适配、A/B/C/D 评测、`eval_runs` / `eval_task_scores`。  
Phase 6 已实现：`rag.search`、`seo.analyze_page`、`seo.keyword_research`，以及 RAG / SEO Demo 与 `eval-ragseo`。

## 安装

```bash
cd demos/week3-agent-system-lab
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e ".[dev]" -q
```

## 跑 Demo

```bash
python3 -m agent_system_lab demo
python3 -m agent_system_lab demo --query "请综合分析客户 CUST-003 的档案、订单和商机"
python3 -m agent_system_lab demo --fault-pack order_timeout_once
python3 -m agent_system_lab demo --fault-pack order_permission --query "查询客户 CUST-001 的订单"
python3 -m agent_system_lab demo --query "查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01"
python3 -m agent_system_lab demo --query "请检索文档：退货政策"
python3 -m agent_system_lab demo --query "请分析网站内容 PAGE-001"
python3 -m agent_system_lab export-suite
```

默认综合分析 `CUST-001`。产物：

- `artifacts/reports/week3_phase1_demo.json`
- `artifacts/reports/week3_phase6_rag_demo.json`
- `artifacts/reports/week3_phase6_seo_demo.json`
- `artifacts/reports/week3_phase1_suite.json`
- `artifacts/reports/week3_phase1_suite.md`
- `artifacts/traces/TRACE-*.jsonl`
- `artifacts/sessions/phase1.sqlite` 中的会话、计划、原文、记忆和验证记录

## 跑评测

```bash
python3 -m agent_system_lab eval --variant D
python3 -m agent_system_lab eval --all
python3 -m agent_system_lab eval-ragseo
```

产物：

- `artifacts/evaluations/week3_phase5_{A,B,C,D}.json`
- `artifacts/reports/week3_phase5_matrix.md`
- `artifacts/reports/week3_phase6_ragseo_eval.json`

A 组是上周规则基线，不是 LLM。B 组无 Planning Tree / Verifier 闸。C 组有 Planning Tree，无 Verifier / Recovery。D 组是当前完整 Runtime。CRM 金标保持 `2026-03-14.agentbench.v1`。RAG / SEO 小题集是 `2026-12-24.ragseo.v1`，不替代 32 题。Week 3 默认先读档、E026 高价值门槛未实现，这些差异会反映在失败分类里。Recovery 分子要求该题达到成功条件，所以 E032 若因先读档对不上金标，即使 timeout 已重试成功也会记 0。

## 测试

```bash
pytest
```

pytest 只覆盖代表题、适配器、指标聚合和开关，不把某次实测百分比写成门槛。全量 32 题 × 四组走 CLI。

## 复用与边界

- CRM 工具执行走 `demos/02-crm-multi-tool-eval` 的 mock MCP 与故障包
- RAG / SEO 工具只读本地 fixture，空检索不是 `NOT_FOUND`，未知页面或关键词 ID 才是 `NOT_FOUND`
- 计划状态只能经状态机变更
- Trace JSONL 对齐 Day4 字段；工具行的 `observation` 为压缩结果，全文用 `raw_result_id` 回查
- `reward` 固定 `0.0`，`reward_source=disabled_phase1`
- 静态展示页仍是此前的 Phase 1 快照；本次不 republish
- 评测报告中的数字只来自本次运行，不抄 Day6 的 41.7% / 100%，也不把 stand-in 写成模型分
