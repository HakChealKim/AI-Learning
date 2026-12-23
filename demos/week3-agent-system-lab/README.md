# Week 3 — AI Agent System Engineering Lab

Phase 4 可运行切片：在 Phase 3 的 Observation / Context / Memory 之上，报告生成后必须经过 Self Verifier。Verifier 只读原始 `ToolResult` / `tool_raw_results`，核对 claim 与 `source_tool` + `record_ids`。未通过不得当作成功结论返回。Failure Recovery 按错误码终止、披露空结果或冲突，或在缺可补查工具时最多 replan 一次。

架构文档见 [docs/](docs/README.md)。已确认并继续有效的边界：

- PostgreSQL 只保留设计；会话、计划、原文、记忆和验证记录用 SQLite，单测用内存
- 默认规则 Intent；LLM 仅为抽象接口，不能直接改任务状态
- CLI 先行，无 FastAPI
- 只复用上周三工具；缺沟通/跟进/风险数据写入 `uncertainties`
- 只读依赖 demo02，不复制金标题库
- Day5 规则在 Week 3 内重写，不修改、不绑定 `demos/day5-evidence-verifier` 运行时
- timeout / connection_error 仍由 Executor 有限重试；Recovery 不再套第二套重试
- `INVALID_ARGUMENT` 与 `PERMISSION_DENIED` 一律终止，不改写日期、不绕过权限
- 空结果披露后可成功结束；冲突披露并降置信，不自动改数字
- 本阶段识别 `RATE_LIMIT` 并终止；不新增 429 / 格式异常故障包
- 不实现四组评测、RAG SEO
- 单次 Demo 的 `verification.evidence_coverage` 只描述这一次运行，不是 suite 分数

Phase 2 已实现：子任务拆分、依赖、并行组、计划状态机与恢复。  
Phase 3 已实现：Observation 压缩、重复过滤、历史窗口、超预算降级、Memory 引用与租户隔离。  
Phase 4 已实现：Self Verifier 闸、Failure Recovery、`verification_reports`、Trace `VERIFY` / `RECOVER`。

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
python3 -m agent_system_lab export-suite
```

默认综合分析 `CUST-001`。产物：

- `artifacts/reports/week3_phase1_demo.json`
- `artifacts/reports/week3_phase1_suite.json`
- `artifacts/reports/week3_phase1_suite.md`
- `artifacts/traces/TRACE-*.jsonl`
- `artifacts/sessions/phase1.sqlite` 中的会话、计划、原文、记忆和验证记录

`CUST-001` 成功路径必须 `verification.passed=true`，`record_ids` 仍含 `ORD-*` / `OPP-*`。  
`CUST-003` 在读档后 prune 订单和商机节点，Verifier 不因缺少订单/商机证据而失败。  
权限拒绝、反转日期必须失败且不编造、不改写日期窗。  
timeout 一次后仍由 Executor 恢复。`RAG_SEARCH` 仍返回 `NOT_IMPLEMENTED`，Verifier 记 `skipped`。

Demo JSON 额外包含 `verification` 与 `recovery`。无恢复时 `recovery` 为 `null`。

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
- 本文不含新的评测百分比，也不把单次 evidence coverage 写成 suite 分数
