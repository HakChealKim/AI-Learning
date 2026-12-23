# 第五阶段实施计划

> 规格 §9：Phase 5 = Evaluation。  
> 本文只排 Phase 5。Phase 6 保留设计，**不作为本阶段代码任务**。  
> **当前仍停在确认前：本文不是开工许可。** 未确认第 8 节决策前不写应用代码。

对照：

- 规格要点已收入本目录架构文档：Evaluation 见 [01-architecture.md](01-architecture.md) §3.3、§6.9
- 接口草案： [04-core-interfaces.md](04-core-interfaces.md) Evaluation `[P5]`
- 表设计： [03-database-design.md](03-database-design.md) `eval_runs` / `eval_task_scores`
- 固定题集：`demos/02-crm-multi-tool-eval` 的 `2026-03-14.agentbench.v1`，共 32 题
- Day6 方法参考：`demos/day6-baseline-matrix` 的 12 题对比；其 Prompt-only 是 `prompt-only-local-v1`，**不是真实 LLM 成绩**
- 已落地代码：Phase 1–4（Session / Intent / Planner / Context / Verifier / Recovery）

---

## 1. Phase 5 目标

在 Phase 4 可运行切片上，补一条**可测、无 LLM key 也能跑**的评测闸：

1. 复用 demo02 的 32 题，不新造平行题库，不改金标
2. 同一数据集、同一 mock 工具、同一规则策略版本下，跑 A/B/C/D 四组
3. D 组 = 当前完整 Runtime：Planning Tree + Context + Self Verifier + Failure Recovery
4. 继续计算 demo02 六项指标：Tool Selection、Parameter Accuracy、Task Success、Evidence Coverage、Avg Tool Calls、Avg Latency
5. 补规格新增指标：Intent Accuracy、Execution Success Rate、Recovery Success Rate、Hallucination Rate、Cost per Task
6. 结果写入 `eval_runs` / `eval_task_scores`；报告只记录**这一次实测**，不预填百分比
7. 至少 10 条 Phase 5 自动化测试；Phase 1–4 既有测试继续通过

验收时评测必须能在无外网、无真实 CRM、默认可无 LLM key 的条件下跑通。默认路径仍是规则 Intent + 规则 Planner + 规则 Verifier。

当前缺口（Phase 4 代码事实，不是新指标）：

- 没有 Eval Harness，CLI 只有 `demo` / `export-suite`，`export-suite` 只跑 4 条手工用例
- Week 3 Runtime 吃自然语言 query；32 题金标是结构化字段：`intent`、日期窗、`opportunity_status`、`fault_pack`、`min_order_total_for_opps`
- 规则 Intent **不抽取** `closed` / `all` 商机状态，E016 / E021 现在对不上金标参数
- Week 3 的 `CUSTOMER_PURCHASE` / `CUSTOMER_OPPORTUNITY` **总是先读档**；demo02 的 `orders` / `opportunities` 金标可以不调用 `customer.get_profile`（如 E002、E003、E008、E029）
- 动态题 E025 / E026 的高价值门槛 `min_order_total_for_opps` 在 Week 3 Planner 中不存在
- A/B/C 三组还没有可切换的 Runtime 变体；当前只有接近 D 的完整链路
- `eval_runs` / `eval_task_scores` 表尚未建
- Recovery Rate 在 Day2 / Day7 仍不是 suite 指标；Phase 4 只记录了单次恢复事实

---

## 2. 复用已有阶段，而不是重做

| 复用 | 做法 |
|------|------|
| demo02 32 题与 mock MCP | 只读 import `EVAL_DATASET` / `DATASET_VERSION` / 故障包；不复制金标 JSON，不改 `demos/02` 源码 |
| demo02 六项指标口径 | Tool Selection 仍按金标调用序列（顺序敏感）；失败题按 `success_on_expected_failure` |
| Phase 4 Runtime | D 组直接跑当前 `AgentRuntime.handle` |
| Day5 / Phase 4 Verifier | Hallucination / Evidence 以 claim ↔ `source_tool` + `record_ids` 为准，不用模型自评 |
| Day6 对比方法 | 同一题集、控制变量、失败分类；**不**把 Day6 的 41.7% / 100% 写成 Week 3 新结果 |
| SQLite stand-in | 继续用 `artifacts/sessions/phase1.sqlite`；新表按 PostgreSQL 设计、SQLite 映射 |
| Trace | 用已有 `VERIFY` / `RECOVER` / `RETRY` 事件计算 Recovery，不另造日志格式 |

不复用为 Phase 5 交付：

- 不重跑、不改写 demo02 自己的 `baseline.json` 来冒充 Week 3 分数
- 不把 Day6 12 题切片当成 32 题全量结果
- 不修改 `demos/01`、`demos/02`、`day4`–`day6` 源码
- 不把单次 Demo 的 `verification.evidence_coverage` 写成 suite 分数

---

## 3. 本阶段明确不做

| 不做 | 原因 |
|------|------|
| RAG SEO、网站分析、关键词研究 | 规格 Phase 6 |
| 真实 LLM 评测 / 把 stand-in 写成模型成绩 | 默认无 LLM key；Day6 已限定 Prompt-only 不是模型分 |
| 新建平行 30 题或改 32 题金标来抬分 | Day7「不从零重做 30 题」；金标保持 `2026-03-14.agentbench.v1` |
| 为迁就金标而改 Week 3 默认「先读档」产品行为 | 评测应测量真实 Runtime；差异写进报告，不偷偷改产品 |
| 实现 E025 / E026 高价值门槛并假装 Planner 早已支持 | 这是产品能力缺口；本阶段记录失败原因，不在评测里特判放行 |
| 伪造任何 suite 百分比 | 规格禁止伪造评测 |
| FastAPI、PostgreSQL 生产部署、Langfuse、Redis | 已确认 CLI + SQLite stand-in 仍有效 |
| 真实 RL / SFT 训练 | Day7「不做」仍有效 |
| 新增 429 / 格式异常故障包 | Phase 4 已确认本阶段不补；32 题里本来也没有这两类 |

---

## 4. 建议实施顺序（确认后）

1. 模型：`EvalRun`、`EvalTaskScore`、`EvalMetrics`、`AgentVariant`
2. `SqliteEvalStore` + 内存实现；表 `eval_runs`、`eval_task_scores`
3. 题集适配器：只读加载 demo02 32 题，把结构化字段转成 Week 3 `UserTurnRequest`（query + 日期 + 故障包 + 商机状态）
4. 四组可切换 Runtime：A / B / C / D，控制变量只改架构开关
5. 阅卷：复用 demo02 六项口径，并计算五项新指标
6. CLI：`python3 -m agent_system_lab eval --variant D` 与 `--all`
7. 写实测产物：JSON + Markdown；数字只来自本次运行
8. `tests/test_phase5.py` ≥ 10 条
9. README：Phase 5 范围、如何跑评测、明确未实现 RAG SEO、stand-in 不是模型分

每步保持可运行。`POLICY_VERSION` 在编码时改为 `week3-phase5-eval-v1`。

建议目录（确认后才创建代码）：

```text
src/agent_system_lab/evaluation/dataset.py
src/agent_system_lab/evaluation/adapter.py
src/agent_system_lab/evaluation/variants.py
src/agent_system_lab/evaluation/metrics.py
src/agent_system_lab/evaluation/harness.py
src/agent_system_lab/storage/eval_store.py
tests/test_phase5.py
```

---

## 5. 模块行为

### 5.1 题集适配

只读加载：

```python
from crm_eval.evaluation.dataset import DATASET_VERSION, EVAL_DATASET
```

每题生成一条 Week 3 请求，至少带上：

| 金标字段 | Week 3 用法 |
|----------|-------------|
| `task_id` | `UserTurnRequest.task_id` |
| `customer_id` | 写入 query，供 Intent 抽取 |
| `intent` | 映射成中文 query，见下表 |
| `order_start` / `order_end` | 写入 query 日期；默认窗也要显式写出，避免和金标窗不一致 |
| `opportunity_status` | 评测适配器写入 `intent.entities`；**建议同时**让规则 Intent 能从「已关闭 / 全部商机」抽取 |
| `fault_pack` | `UserTurnRequest.fault_pack` |
| `min_order_total_for_opps` | 本阶段不注入 Planner；E025 / E026 按真实 Runtime 行为评分 |

建议 query 映射（确认后可微调措辞，但必须能抽出 `customer_id` 和日期）：

| demo02 intent | 建议 query 要点 |
|---------------|-----------------|
| `profile` | 查看客户档案 |
| `orders` | 查询订单 + 日期窗 |
| `opportunities` | 查询商机 + 状态 |
| `profile_orders` | 档案和订单 |
| `profile_opps` | 档案和商机 |
| `orders_opps` | 订单和商机 |
| `summary` / `analyze` | 综合分析档案、订单和商机 |
| `dynamic_active_pipeline` | 综合分析；inactive 应短路 |
| `dynamic_high_value` | 综合分析；高价值门槛本阶段不实现 |

Intent Accuracy：预测的 Week 3 Intent 是否落在该题允许的标签集合内。例如 `orders` 允许 `CUSTOMER_PURCHASE`；`summary` 允许 `CUSTOMER_COMPREHENSIVE`。映射表写入代码，不靠人工事后改分。

### 5.2 四组变体

控制变量：同一 32 题、同一 mock 工具、同一规则策略、同一数据集版本。无 LLM key。

| 组 | 建议实现 | 说明 |
|----|----------|------|
| A Baseline | 只读调用 demo02 `ReactivePolicy` 循环 | 对齐架构「简单 ReAct 直接调 MCP」；这是上周规则基线，不是新 LLM |
| B | Week 3：规则 Intent + 固定工具顺序 + Context / Memory，无 Planning Tree，无 Verifier 闸 | 对应「+ Context Manager」 |
| C | Week 3：Planner + Planning Tree + Context，无 Verifier 闸、无 Recovery 决策层 | 对应「+ Planning Tree」 |
| D Full | 当前 Phase 4 Runtime | Planning + Context + Verifier + Recovery |

B/C 通过 Runtime 开关关闭模块，不复制三套业务代码。A 组复用 demo02 循环，不改 demo02 源码。

若某组在某题上失败，记录失败分类，不改金标、不重跑到全绿为止。

### 5.3 指标

demo02 六项，按 32 题实测后计算：

| 指标 | 口径 |
|------|------|
| Tool Selection Accuracy | 实际工具序列 vs 金标，顺序敏感；dynamic 题允许金标前缀 |
| Parameter Accuracy | 金标 `required_args` 全匹配 |
| Task Success Rate | 成功题：完成且工具/参数正确；失败题：错误码匹配且不编造 |
| Evidence Coverage | 成功工具中有证据引用的比例；失败且无 claim 时为 1.0 |
| Average Tool Calls | 每题实际调用次数均值 |
| Average Latency | 每题墙钟毫秒均值；mock 环境只作相对比较 |

规格新增五项：

| 指标 | 建议口径 |
|------|----------|
| Intent Accuracy | 预测 Intent 落在该题允许集合的比例 |
| Execution Success Rate | 工具执行层成功：该停则停、该失败则失败、timeout 一次后恢复算成功 |
| Recovery Success Rate | 分母 = 出现可恢复事件的题（至少 E032 timeout 一次；D 组另计实际 `RECOVER` 且 `kind=replan` 的题）；分子 = 最终仍达到该题成功条件。分母为 0 时记 `null`，不写 0% 或 100% |
| Hallucination Rate | 有报告的题中，Verifier `unsupported_claims` 非空，或失败题仍给出业务 `record_ids` 的比例 |
| Cost per Task | 无 LLM 时不计 token 费用；记录每题 tool calls + 确定性 Context `estimated_tokens`，并标明 **不是模型账单** |

Evidence Coverage 在 Week 3 改为 claim 级：有 `record_ids` 且能在原文找到，才算覆盖。这与 Day5 一致，也和 demo02 的「工具级 evidence_id」不同。报告里两套口径分开写，不混成一个数。

### 5.4 已知会暴露、但不靠改金标消化的差异

这些是当前代码事实，Phase 5 应让评测把它们打出来：

1. **先读档**：E002 / E003 / E008 / E029 等 orders-only / opps-only 金标不含 `customer.get_profile`，Week 3 默认会先读档，Tool Selection 可能失败
2. **商机状态**：Intent 不抽取 `closed` / `all`，E016 / E021 参数会对不上
3. **高价值门槛**：E025 / E026 的动态停机 Week 3 没有
4. **E011**：描述是 Orders+Opps，但金标含 profile；Week 3 comprehensive 路径反而更接近金标
5. **A 组与 D 组不是同一套策略**：A 是 demo02 ReactivePolicy，D 是 Week 3 Runtime；对比的是架构，不是同一 planner 加减模块

报告必须列出失败题号和原因。不允许为了 Task Success 去改金标或给 D 组开后门。

### 5.5 持久化与产物

`eval_runs` 建议列：`run_id`、`dataset_version`、`variant`、`policy_version`、`metrics_json`、`created_at`  
`eval_task_scores` 建议列：`run_id`、`task_id`、`variant`、`passed`、各项分数、`failure_category`、`trace_id`

建议命令：

```bash
python3 -m agent_system_lab eval --variant D
python3 -m agent_system_lab eval --all
```

建议产物：

- `artifacts/evaluations/week3_phase5_{A,B,C,D}.json`
- `artifacts/reports/week3_phase5_matrix.md`

Markdown 只写本次实测数字、失败题、口径说明。本文不预填任何百分比。

### 5.6 和选题 A 的关系

Day7 选题 A 的验收（30 任务可跑、Evidence Coverage 可算、冲突/空结果全绿）要等 Phase 5 用固定题集跑完才能谈。即使 32 题都能启动，也不等于 32 题全绿。冲突 overlay C001 不在 32 题金标内；空结果看 E008，查询失败看 E031。

---

## 6. 自动化测试（至少 10 条）

下列为计划用例，**现在没有跑过，不写通过率**。全部应在无 LLM、无 PostgreSQL、无外网条件下运行。

| # | 用例 | 断言要点 |
|---|------|----------|
| 1 | 加载题集 | `DATASET_VERSION=2026-03-14.agentbench.v1`，题数 32，含 E001–E032 |
| 2 | 适配 E017 | query 含 `CUST-001`，fault_pack 为空，日期为默认窗 |
| 3 | 适配 E031 | 日期保持 `2026-12-01`～`2026-09-01`，不被改写 |
| 4 | 适配 E029 | `fault_pack=order_permission` |
| 5 | D 组 E017 | 能跑完；报告含 `ORD-*` / `OPP-*`；有 verification |
| 6 | D 组 E008 | 空订单不是 query_failed |
| 7 | D 组 E032 | timeout 一次后成功；Trace 含 `RETRY` |
| 8 | A 组可跑 | 调用 demo02 循环，不改 demo02 源码 |
| 9 | B/C/D 开关 | C 有 plan；B 无 plan；D 有 verification |
| 10 | 指标聚合 | 对固定小夹具算出六项 + 五项；分母为 0 的 Recovery 为 `null` |
| 11 | 租户隔离 | eval run 按 tenant 回查 |
| 12 | 不改金标 | 测试前后 `EVAL_DATASET` 内容不变 |
| 13 | CLI `--variant D` | 写出 JSON，字段含 `dataset_version` 与 `metrics` |
| 14 | 失败分类 | E031 失败原因是日期/参数，不是空结果 |
| 15 | Phase 1–4 回归 | 原 53 条测试仍通过 |

Phase 5 合并后不少于 10 条。Phase 1–4 原测试不得为迁就评测而删断言。

单测可以只跑少量代表题；**全量 32 题 × 四组**放在 CLI 评测命令，不把全量跑分写进单测断言，避免把某次实测百分比固化成测试门槛。

---

## 7. 后期阶段（只设计，不排本阶段工时）

| 阶段 | 内容 | 依赖 |
|------|------|------|
| Phase 6 | RAG SEO | 新工具与新数据集，另开确认 |

---

## 8. 请用户确认的决策

请逐条回复同意或改口。未确认前不写应用代码。Phase 1 的 D1–D7、Phase 3 的 P3-D1–D7、Phase 4 的 P4-D1–D8 继续有效，除非这次改口。

### P5-D1. 持久化（必须确认）

- **建议**：继续 SQLite stand-in。新建 `eval_runs` / `eval_task_scores`；单测用内存实现。PostgreSQL 仍只保留设计。
- **备选 A**：Phase 5 改上 PostgreSQL。
- **备选 B**：评测结果只写 JSON / Markdown，不建表。

### P5-D2. 题集

- **建议**：只读复用 demo02 的 32 题和 `2026-03-14.agentbench.v1`。不复制金标，不改 `demos/02`。
- **备选**：Week 3 自建 30 题（违反 Day7「不从零重做」，不建议）。

### P5-D3. 题集怎么喂给 Week 3

- **建议**：适配器把结构化金标转成自然语言 query，并补上日期、故障包、商机状态。规则 Intent 增补 `closed` / `all` 抽取，否则 E016 / E021 测的是 Intent 缺口，不是架构差异。
- **备选**：评测绕过 Intent，直接注入金标 Intent（测不到 Intent Accuracy）。

### P5-D4. A 组基线是什么

- **建议**：A 组只读复用 demo02 `ReactivePolicy` 循环，作为「简单直接调 MCP」基线。明确它不是 LLM ReAct。
- **备选**：A 组也走 Week 3，但关掉 Planner / Context / Verifier（更像 Week 3 内部消融，和上周基线不可比）。

### P5-D5. B / C 怎么切

- **建议**：B = Week 3 固定工具顺序 + Context，无 Planning Tree、无 Verifier 闸。C = Planner + Planning Tree + Context，无 Verifier / Recovery。D = 当前完整 Runtime。用开关实现，不复制三套代码。
- **备选**：只跑 A 与 D 两组（做不到规格四组对比）。

### P5-D6. 金标对不上时怎么办

- **建议**：金标保持不变。Week 3「先读档」、高价值门槛缺失等差异记为失败或部分指标下降，写进失败分类。不为抬分改产品默认路径，也不给 D 组开后门。
- **备选 A**：评测模式让 Week 3 严格按金标工具序列走（测不到真实 Runtime）。
- **备选 B**：改 32 题金标，给 orders-only 补上 profile（污染上周金标，不建议）。

### P5-D7. Recovery Success Rate

- **建议**：本阶段把它做成 suite 指标，但只统计真实出现的可恢复事件。分母为 0 时记 `null`。E032 是固定分母来源之一。
- **备选**：继续不算 Recovery Rate，只保留 demo02 六项（规格新增指标会缺一项）。

### P5-D8. Cost per Task

- **建议**：无 LLM key 时不计货币成本。记录 tool calls 与 Context `estimated_tokens`，并写明不是模型账单。
- **备选**：本阶段不算 Cost（规格新增指标会缺一项）。

### P5-D9. 无 LLM 时怎么表述

- **建议**：全部标明 rule / stand-in。不把 Day6 的 41.7% / 100% 或 demo02 旧 baseline 抄进 Week 3 报告。
- **备选**：等有 LLM key 再跑 Phase 5（本阶段会停住）。

### P5-D10. 全量评测放在哪

- **建议**：CLI 跑 32 题 × 四组并写产物。pytest 只覆盖代表题、适配器、指标聚合和开关，不把某次实测百分比写成测试门槛。
- **备选**：pytest 里断言全量 Task Success 必须达到某个百分比（会把一次跑分固化成门槛，且现在还没跑过）。

---

## 9. 确认后的完成定义

同时满足才算 Phase 5 完成：

- [ ] 用户已确认第 8 节决策
- [ ] CLI 能在无 LLM key 下跑完 32 题；`--all` 能跑 A/B/C/D
- [ ] 产物含本次实测的六项旧指标和五项新指标；Recovery 分母为 0 时为 `null`
- [ ] 失败题有分类；E008 空结果与 E031 查询失败可区分
- [ ] 金标未被改写；demo02 / day4–day6 源码未被修改
- [ ] `eval_runs` / `eval_task_scores` 可回查
- [ ] pytest 含 ≥ 10 条 Phase 5 测试，且 Phase 1–4 测试仍通过
- [ ] README 写明已实现 Evaluation，未实现 RAG SEO；stand-in 不是模型分
- [ ] 没有任何预填或抄来的基准百分比
