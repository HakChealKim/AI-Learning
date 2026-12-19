# Day 6 — Prompt-only vs Rules Baseline Matrix

独立脚手架（**不改** demo02）。import `crm_eval` / `day4` / `day5`。

同一 12 题（含故障）对比两条基线：

1. **Prompt-only**：本地 stand-in（无 API key 也可跑），只靠提示词习惯选工具，不做规则门控与证据闸。
2. **Rules + Verifier**：demo02 `ReactivePolicy` + Day5 claim↔`record_ids` 验证。

`sft` / `rl` 仅预留接口，本周不训练。

## Quick start

```bash
cd demos/day6-baseline-matrix
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e ../day4-trace-reward -q
python3 -m pip install -e ../day5-evidence-verifier -q
python3 -m pip install -e . -q

python3 -m day6_baseline_matrix
python3 -m day6_baseline_matrix --policy rules --task E017
python3 -m day6_baseline_matrix --policy sft   # 预留，打印未实现说明
```

改 Prompt 后用同一 `TASK_IDS` 回归：编辑 `policies.py` 的 `PROMPT_ONLY_SYSTEM` / `PromptOnlyPolicy`，再跑矩阵。

## 指标

Task Success · Tool Selection · Parameter Accuracy · Evidence Coverage · Avg Tool Calls

报告能区分三层：工具调用正确、业务任务完成、结论有证据。

## 输出

- `artifacts/reports/day6_baseline_matrix.json`
- `artifacts/reports/day6_baseline_matrix.md`

## 何时才上 RL

先做好契约、权限、日志、评测、验证。本阶段轨迹优先用于回归与未来 SFT，而非立刻 RL。
