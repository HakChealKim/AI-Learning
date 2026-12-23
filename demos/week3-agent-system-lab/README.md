# Week 3 — AI Agent System Engineering Lab

Phase 3 可运行切片：在 Phase 2 的 Planner / Planning Tree 之上，工具结果先落入 `tool_raw_results`，再压成 Observation，并由 Context Manager 组装 System / Task / Recent / Long-term 四层上下文。Memory 按 `tenant_id + user_id` 保存结构化条目。

架构文档见 [docs/](docs/README.md)。已确认并继续有效的边界：

- PostgreSQL 只保留设计；会话、计划、原文和记忆用 SQLite，单测用内存
- 默认规则 Intent；LLM 仅为抽象接口，不能直接改任务状态
- CLI 先行，无 FastAPI
- 只复用上周三工具；缺沟通/跟进/风险数据写入 `uncertainties`
- 只读依赖 demo02，不复制金标题库
- 不把 Day5 verifier 接成 replan 闸
- Token 预算使用确定性估算，默认 `max_tokens=1200`，不是某个模型的真实计费 token
- 最终报告仍从原始 `ToolResult` 生成；Context 只消费 Observation
- 不实现四组评测、RAG SEO

Phase 2 已实现：子任务拆分、依赖、并行组、计划状态机与恢复。  
Phase 3 已实现：Observation 压缩、重复过滤、历史窗口、超预算降级、Memory 引用与租户隔离。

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
python3 -m agent_system_lab export-suite
```

默认综合分析 `CUST-001`。产物：

- `artifacts/reports/week3_phase1_demo.json`
- `artifacts/reports/week3_phase1_suite.json`
- `artifacts/reports/week3_phase1_suite.md`
- `artifacts/traces/TRACE-*.jsonl`
- `artifacts/sessions/phase1.sqlite` 中的会话、计划、原文和记忆

`CUST-003` 在读档后 prune 订单和商机节点。反转日期仍返回 `INVALID_ARGUMENT`，不会改写日期窗。`RAG_SEARCH` 仍返回 `NOT_IMPLEMENTED`，不建计划、不调工具，但仍组装 Context。

Demo JSON 额外包含 `observations`、`context`、`memory_reference`。报告里的 `evidence.record_ids` 仍须能追溯到原始工具结果。

## 测试

```bash
pytest
```

## 复用与边界

- 工具执行走 `demos/02-crm-multi-tool-eval` 的 mock MCP 与故障包
- 计划状态只能经状态机变更
- Trace JSONL 对齐 Day4 字段；工具行的 `observation` 为压缩结果，全文用 `raw_result_id` 回查
- `reward` 固定 `0.0`，`reward_source=disabled_phase1`
- 静态展示页仍是此前的 Phase 1 快照；本次不 republish
- 本文不含新的评测百分比，也不宣称节省了多少 token
