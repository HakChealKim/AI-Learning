# Week 3 — AI Agent System Engineering Lab

Phase 1 可运行切片：Session、规则 Intent、MCP Tool Registry、Tool Executor、CRM 客户分析 CLI、基础 Trace。

架构文档见 [docs/](docs/README.md)。用户已确认 D1–D7：

- PostgreSQL 只保留设计；Phase 1 用 SQLite，单测用内存
- 默认规则 Intent；LLM 仅为抽象接口
- CLI 先行，无 FastAPI
- 代码在本目录
- 只复用上周三工具；缺沟通/跟进/风险数据写入 `uncertainties`
- 只读依赖 demo02，不复制金标题库
- 不把 Day5 verifier 接成 replan 闸；报告可含 `record_ids`

本阶段**没有**实现 Planning Tree、完整评测矩阵、RAG SEO、真实多 MCP。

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
python3 -m agent_system_lab export-suite --copy-web
```

默认综合分析 `CUST-001`。产物：

- `artifacts/reports/week3_phase1_demo.json`
- `artifacts/reports/week3_phase1_suite.json`
- `artifacts/reports/week3_phase1_suite.md`
- `artifacts/traces/TRACE-*.jsonl`

## 测试

```bash
pytest
```

## 复用与边界

- 工具执行走 `demos/02-crm-multi-tool-eval` 的 mock MCP 与故障包
- Trace JSONL 对齐 Day4 字段；Phase 1 `reward` 固定 `0.0`，`reward_source=disabled_phase1`
- 报告形状对齐 Day5，但验证失败不会触发 Replan
- 静态展示页在 `demos/01-crm-agent-ahe/web`，需另行 republish 才会出现在已发布站点
