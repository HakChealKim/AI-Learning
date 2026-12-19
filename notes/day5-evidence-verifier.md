# Day 5｜Self-Verification 与 Evidence Mapping

> 代码：`demos/day5-evidence-verifier/`  
> 对照：专题 §4.4、§7.2、§6；计划 Day 5

## 怎么跑

```bash
cd demos/day5-evidence-verifier
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e ../day4-trace-reward -q
python3 -m pip install -e . -q
python3 -m day5_evidence_verifier --suite
```

## 本 demo 做什么

1. 跑 demo02 Agent（mock MCP，有界多轮）。
2. 产出结构化 `conclusion / evidence / uncertainties / next_actions`。
3. Verifier 核对 claim ↔ `source_tool` + `record_ids`。
4. 用 Day5 coverage **替换** Day4 证据 stub，重算合成 reward。

## 任务覆盖

| 题号 | 看什么 |
|------|--------|
| E001 | 单工具，claim 绑 CUST-001 |
| E017 | 三工具，绑 ORD-* / OPP-* |
| E008 | 空订单，不是查询失败 |
| E028 | 客户不存在 |
| E031 | 日期非法，查询失败不编造 |
| E029 | 权限拒绝 |
| C001 | 订单 vs 商机金额冲突，降置信 |

负例：`missing_record_ids`、`unsupported`（未调 order.list 却声称有订单）。

## 示例路径

跑通后 `trace_id` 会变。本次验证样例：

- `demos/day5-evidence-verifier/artifacts/day5_suite.json`
- `demos/day5-evidence-verifier/artifacts/reports/E017_TRACE-14221DDC.json`
- `demos/day5-evidence-verifier/artifacts/traces/E017_TRACE-14221DDC.jsonl`
- `demos/day5-evidence-verifier/artifacts/reports/E008_TRACE-DA28D88F.json`（空订单）
- `demos/day5-evidence-verifier/artifacts/reports/E031_TRACE-133CF079.json`（查询失败）
- `demos/day5-evidence-verifier/artifacts/reports/C001_TRACE-40A8763E.json`（冲突降置信）
- `demos/day5-evidence-verifier/artifacts/reports/E017_TRACE-8B273FEC_missing_record_ids.json`（负例，Verifier 失败）

## 检查点

- [x] 无 record_ids 的「N 笔订单」Verifier 失败
- [x] 空订单 ≠ 查询失败
- [x] 越权停止、不编造
- [x] 与 Day4 同一套 trace 字段
