# Demo 02 — CRM Multi-Tool Agent Evaluation

AgentBench / AgentRL 风格的多 MCP 客户分析 Agent 评测实验（固定 32 题）。

**不修改** `demos/01-crm-agent-ahe` 生产代码；本目录为独立周实验。

## Quick start

```bash
cd demos/02-crm-multi-tool-eval
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 单题
python -m crm_eval.cli --task E017 --json

# 全量评测 + 实验报告
python -m crm_eval.evaluation.runner --name baseline

pytest
```

## 六项指标

- Tool Selection Accuracy
- Parameter Accuracy
- Task Success Rate
- Evidence Coverage
- Average Tool Calls
- Average Latency

输出：`artifacts/evaluations/`、`artifacts/reports/`、`artifacts/traces/`

## 结构

- `agent/`：Tool Selection（ReactivePolicy）+ 多轮 Loop（max_steps）
- `tools/`：三个模拟 MCP + JSON Schema
- `verifier/`：事实提取 / Evidence Mapping / 金额与商机校验
- `evaluation/`：32 固定任务与阅卷
