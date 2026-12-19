# Day 5 — Evidence Mapping Verifier

独立脚手架（**不改** demo02 主代码）。通过 `sys.path` import `crm_eval` 与 `day4_trace_reward`。

Agent 最终输出强制为结构化报告；Verifier 把每条 claim 绑定到 `source_tool` + `record_ids`。缺证据、空结果、冲突、越权分开处理。

## 为何不能「调用成功就下结论」

专题 §6 第一条失败：不验证就下结论。Day2 已看到：

- E001 只查档案，verifier 仍可能空通过；
- E017 `evidence_map` 只到工具名，不到 `ORD-*` / 结论句。

Day5 要求：

```json
{
  "conclusion": "...",
  "evidence": [{"claim": "...", "source_tool": "order.list", "record_ids": ["ORD-1001"]}],
  "uncertainties": [],
  "next_actions": []
}
```

规则：

- 「有 N 笔订单」类结论没有 `record_ids` → Verifier 失败
- 空订单 ≠ 查询失败（E008 vs E031）
- 越权（E029）停止且不编造
- 订单总额与商机金额冲突（C001 overlay）→ 显式披露并降置信

## Quick start

```bash
cd demos/day5-evidence-verifier
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e ../day4-trace-reward -q
python3 -m pip install -e . -q

# 默认套件：E001 E017 E008 E028 E031 E029 C001 + 两个负例
python3 -m day5_evidence_verifier --suite

# 单题
python3 -m day5_evidence_verifier --task E017

# 负例：去掉 record_ids，应失败
python3 -m day5_evidence_verifier --task E017 --negative missing_record_ids
```

## 输出

- 报告：`artifacts/reports/{task}_{trace_id}.json`
- 轨迹（Day4 字段兼容，同一 `trace_id` 挂 evidence）：`artifacts/traces/{task}_{trace_id}.jsonl`
- 套件索引：`artifacts/day5_suite.json`

Evidence Coverage = 有证据支撑的关键结论数 / 关键结论总数。该分数写回 Day4 奖励的 `evidence_completeness`（替换 stub）。

## 检查点

- [x] 无 `record_ids` 的订单类结论 Verifier 失败
- [x] 空订单与查询失败文案可区分
- [x] 越权客户拒绝且不编造
- [x] 与 Day4 trace 字段兼容（同一 `trace_id`）
