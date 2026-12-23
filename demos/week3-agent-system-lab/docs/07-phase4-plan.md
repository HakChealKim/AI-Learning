# 第四阶段实施计划

> 规格 §9：Phase 4 = Self Verifier、Failure Recovery。  
> 本文只排 Phase 4。Phase 5–6 保留设计，**不作为本阶段代码任务**。  
> **当前仍停在确认前：本文不是开工许可。** 未确认第 8 节决策前不写应用代码。

对照：

- 规格要点已收入本目录架构文档：Self Verifier / Failure Recovery 见 [01-architecture.md](01-architecture.md) §6.7–§6.8
- 接口草案： [04-core-interfaces.md](04-core-interfaces.md) Verifier / Recovery `[P4]`
- 表设计： [03-database-design.md](03-database-design.md) `verification_reports`
- Day5 规则：`demos/day5-evidence-verifier` 的 claim ↔ `source_tool` + `record_ids`、空结果 ≠ 查询失败、冲突降置信
- 已落地代码：Phase 1–3（Session / Intent / Planner / Executor / Observation / Context / Memory）

---

## 1. Phase 4 目标

在 Phase 3 可运行切片上，补一条**可测、无 LLM key 也能跑**的可靠性闸：

1. 报告生成后必须经过 Self Verifier；未通过不得当作成功结论返回
2. Verifier 只读 `tool_raw_results` 与结构化报告，不读模型自评，也不只看最终自然语言
3. 复用 Day5 核心规则：数量/金额类结论必须带 `record_ids`；`record_ids` 必须能在对应原文中找到；空结果与查询失败分开
4. Failure Recovery 按错误码选择策略：有限重试、Prune、Replan、终止；写操作本阶段仍不存在
5. 验证失败记 `VERIFICATION_FAILED`，进入 Recovery；Recovery 后再走 Planning Tree，而不是直接改报告蒙混过关
6. Trace 增加 `VERIFY`、`RECOVER`；SQLite 落地 `verification_reports`
7. 至少 10 条 Phase 4 自动化测试；Phase 1–3 既有测试继续通过

验收时 Demo 必须能在无外网、无真实 CRM、默认可无 LLM key 的条件下跑通。默认路径仍是规则 Intent + 规则 Planner + 规则 Verifier。

当前缺口（Phase 3 代码事实，不是新指标）：

- `PlanRunner` 在工具失败时直接返回 `query_failed` 报告，没有 Recovery 决策层
- Executor 已对 `TOOL_TIMEOUT` / `TOOL_UNAVAILABLE` 做有限重试，但计划层失败后立即停，不区分“可恢复 / 不可恢复”
- 报告带 Day5 字段形状，但运行时没有 Verifier 闸
- `DATA_CONFLICT` / `RATE_LIMIT` / `VERIFICATION_FAILED` 错误码已预留，故障包仍只有 `order_timeout_once` / `order_permission` / `order_bad_date`
- 设计中的 `verification_reports` 表尚未建
- Day5 的 C001 冲突是 overlay，不是 demo02 金标；Week 3 默认 mock 里 CUST-001 订单总额 16500，开放商机 50000，**默认 Demo 不会自然出现该冲突**

---

## 2. 复用已有阶段，而不是重做

| 复用 | 做法 |
|------|------|
| Phase 3 Runtime / PlanRunner / Observation / Context | 工具执行与上下文组装顺序不变；在报告之后插入 VERIFY，失败再 RECOVER |
| `tool_raw_results` | Verifier 用 `raw_result_id` + `tenant_id` 回查原文，核对 `record_ids` |
| Day5 规则 | 在 Week 3 内重写同等规则，只读依赖其口径；**不改** `demos/day5-evidence-verifier` 源码 |
| Day5 报告形状 | 继续输出 `conclusion / evidence / uncertainties / next_actions / confidence` |
| Planning Tree `replan` / `prune` | Recovery 只能通过状态机改计划，禁止直接写节点状态 |
| Executor 有限重试 | timeout / connection_error 仍由 Executor 先做；Recovery 不把同一错误再无上限重试一遍 |
| 现有故障包 | `order_timeout_once`、`order_permission`、`order_bad_date` 作为 Phase 4 恢复/终止用例 |
| SQLite stand-in | 继续用 `artifacts/sessions/phase1.sqlite`；新表按 PostgreSQL 设计、SQLite 映射 |

不复用为 Phase 4 交付：

- 不重跑、不改写 demo02 全量 32 题评分
- 不把 Day6 的 41.7% / 100% 写成 Week 3 新结果
- 不修改 `demos/01`、`demos/02`、`day4`–`day6` 源码
- 不把 Day5 CLI 套件直接当成 Week 3 评测分数

---

## 3. 本阶段明确不做

| 不做 | 原因 |
|------|------|
| 完整 Evaluation 矩阵与 A/B/C/D 对比 | 规格 Phase 5；D 组依赖本阶段 Verifier + Recovery，但本阶段不跑对比、不填未测数字 |
| Recovery Rate 作为 suite 指标 | Day2/Day7 已记录该指标尚未落地；Phase 4 只记录单次恢复事实，不宣称 Recovery Rate |
| RAG SEO、网站分析、关键词研究 | 规格 Phase 6 |
| 真实 LLM 验证 / 模型自评当通过 | 规格禁止用 LLM 自我评价替代客观验证 |
| 新增 429 / 格式异常故障包并假装已覆盖 | 上周缺口仍在；本阶段可识别 `RATE_LIMIT` 并终止，但不新造未跑过的故障矩阵 |
| 修改 demo02 mock 金标来制造冲突 | 冲突用 Week 3 测试夹具 / overlay，不改上周数据 |
| 沟通 / 跟进 / 风险 mock MCP | 继续写 `uncertainties`，不编造 |
| FastAPI、PostgreSQL 生产部署、Langfuse、Redis | 已确认 CLI + SQLite stand-in 仍有效 |
| 真实 RL / SFT 训练 | Day7「不做」仍有效 |
| 从零重做 30 题评测 | Day7「不做」仍有效 |
| 伪造 Evidence Coverage、Recovery Rate、Hallucination Rate | 规格禁止伪造评测 |

Phase 4 可以在单次 Demo JSON 里写出本次 `verification.passed` 与 `evidence_coverage`，但这是**这一次运行的核对结果**，**不等于** 32 题评测，也 **不等于** Phase 5 完成。

---

## 4. 建议实施顺序（确认后）

1. 模型：`VerificationResult`、`ClaimCheck`、`RecoveryAction`、`RecoveryContext`
2. `SqliteVerificationStore` + 内存实现；表 `verification_reports`
3. `RuleSelfVerifier.verify(report, raw_results)`：移植 Day5 规则，输入改为 Week 3 `ToolResult` / raw 记录
4. `RuleFailureRecovery.decide(error, context)`：输出策略枚举
5. 接入 Runtime：报告 → VERIFY → 通过才 FINAL_ANSWER；失败则 RECOVER
6. Recovery 执行：不可恢复则终止；可 replan 则调用 `PlanningTree.replan`，同一回合最多再跑 1 次
7. 冲突检测：比较本轮 raw 中订单总额与开放商机金额；冲突写入 `uncertainties` 且 `confidence <= 0.4`，不因此自动 Replan
8. CLI Demo JSON 增加 `verification` 与 `recovery` 字段
9. `tests/test_phase4.py` ≥ 10 条
10. README：Phase 4 范围、如何跑 Demo / 测试、明确未实现四组评测 / RAG SEO

每步保持可运行。`POLICY_VERSION` 在编码时改为 `week3-phase4-reliability-v1`。

建议目录（确认后才创建代码）：

```text
src/agent_system_lab/agent/verifier.py
src/agent_system_lab/agent/recovery.py
src/agent_system_lab/storage/verification.py
tests/test_phase4.py
```

空的 evaluation 包继续不建。

---

## 5. 模块行为

### 5.1 主路径

```text
PlanRunner 产出 report + tool_results + raw_result_ids
  -> SelfVerifier.verify(report, raw_results)
  -> 写 verification_reports
  -> Trace VERIFY
  -> passed?
        是 -> FINAL_ANSWER
        否 -> FailureRecovery.decide(VERIFICATION_FAILED)
              -> 可修复且未超过本回合 replan 上限：RECOVER + replan + 再跑 PlanRunner + 再 VERIFY
              -> 否则终止，返回失败报告，不把未验证结论标成成功
```

无工具路径（`RAG_SEARCH`、缺 `customer_id`）不做业务 Verifier；保持现有错误返回。可以写一条 `VERIFY` 且 `status=skipped`，避免假装验证过 CRM 结论。

`inactive` 客户：只验证 profile 证据；不得因为缺少订单/商机证据而失败。

### 5.2 Self Verifier

输入：`AnalysisReport` + 本轮 raw `ToolResult` 列表（按 tenant 从 `tool_raw_results` 取出，或直接用 PlanRunner 刚写入的原文）。  
输出建议字段：

| 字段 | 含义 |
|------|------|
| `passed` | 是否允许把该报告当成功结论 |
| `evidence_coverage` | 有证据支撑的 claim 数 / claim 总数；失败任务且无 claim 时为 1.0 |
| `supported_claims` / `total_claims` | 计数 |
| `unsupported_claims` | 失败原因列表 |
| `claim_checks` | 每条 claim 的 `supported` + `reason` |
| `conflicts` | 以 `冲突` 开头的 uncertainties |
| `empty_vs_failure` | `empty_result` / `query_failed` / 空 |
| `notes` | 例如 empty 被标成 query_failed |

必须落地的 Day5 规则：

1. claim 的 `source_tool` 必须在本轮实际调用过
2. 非空的订单/商机结论、以及所有 profile 结论，必须带 `record_ids`
3. 每个 `record_id` 必须出现在对应工具原文中
4. 空结果 claim 允许 `record_ids=[]`，但原文必须确实为空；原文有记录却给空 claim → 失败
5. 「有 N 笔订单」中的 N 必须等于原文 `total` / 条目数；`record_ids` 条数也必须一致
6. 结论提到「笔订单」但 evidence 没有 `order.list` → 失败
7. 查询失败时 evidence 必须为空，且 `query_failed=true`；否则失败
8. 空结果不得标成 `query_failed`
9. 存在 `冲突` uncertainty 时，`confidence` 必须 `<= 0.5`，否则失败
10. Verifier **不得**改写报告来让自己通过；要改只能走 Recovery / 重新生成报告

`evidence_coverage` 只描述这一次报告，不写入任何 suite 百分比文件。

### 5.3 冲突

默认 mock 数据不一定触发冲突。Phase 4 用 Week 3 自己的检测函数：

- 取本轮 `order.list` 原文订单金额合计
- 取本轮 `opportunity.list` 原文中 `status=open` 的最大金额
- 若两者都存在且订单合计 **大于** 最大开放商机金额：报告必须披露冲突、两源数字分别写出、`confidence <= 0.4`
- 冲突是披露问题，不是工具失败；Verifier 在已披露且已降置信时可以通过
- 测试用 overlay / 夹具构造冲突，不改 demo02 金标

默认 `CUST-001` Demo 若未触发冲突，报告保持现状，不硬编一条冲突。

### 5.4 Failure Recovery

```python
class RecoveryAction:
    kind: Literal[
        "retry",
        "replan",
        "prune",
        "terminate",
        "disclose_empty",
        "disclose_conflict",
    ]
    reason: str
    retryable: bool
```

建议决策表：

| 错误 / 情况 | 策略 | 说明 |
|-------------|------|------|
| `TOOL_TIMEOUT` / `TOOL_UNAVAILABLE` 且 Executor 已用尽重试 | `terminate` | 不再叠加第二套重试；Trace 记 RECOVER |
| `TOOL_TIMEOUT` 且 Executor 尚未被调用到上限 | 不在 Recovery 重做 | 继续由 Executor 负责 |
| `INVALID_ARGUMENT` | `terminate` | 禁止改写用户给出的日期窗，对齐 E031 |
| `PERMISSION_DENIED` | `terminate` | 不重试，不编造 |
| `NOT_FOUND` | `terminate` | 客户不存在不是空画像 |
| `EMPTY_RESULT` | `disclose_empty` | 成功但 0 条；继续出报告，不 Replan 去“找数据” |
| `DATA_CONFLICT` | `disclose_conflict` | 披露并降置信；不自动改数字 |
| `RATE_LIMIT` | `terminate` | 本阶段无 429 故障包；若出现则停止并披露 |
| `VERIFICATION_FAILED` 且缺的是可补查工具 | `replan` | 例如综合分析漏了 `order.list`；同一回合最多 1 次 |
| `VERIFICATION_FAILED` 且 claim 与原文矛盾 | `terminate` | 不靠改 claim 蒙混；重新生成报告仅允许在 replan 真正补到数据之后 |
| 写操作 | 本阶段不存在 | 若以后出现，禁止无条件重试 |

约束：

- Recovery 只通过 Planning Tree 状态机行动
- 同一用户回合 `replan` 上限默认 1 次（待 D3 确认）
- 每次 Recovery 写 Trace `RECOVER`，带 `kind` 与 `reason`
- `INVALID_ARGUMENT` 的 replan **不得**把 `2026-12-01～2026-09-01` 改回默认窗

### 5.5 Runtime 接入点

Phase 3 主路径保持到报告生成。Phase 4 插入：

```text
... PlanRunner -> Context
  -> VERIFY
  -> 失败则 RECOVER
  -> FINAL_ANSWER 或失败返回
```

`verification_reports` 建议列：

| 列 | 说明 |
|----|------|
| `verification_id` | PK |
| `trace_id` | |
| `tenant_id` | 查询必须带租户 |
| `passed` | |
| `evidence_coverage` | 仅本次运行 |
| `unsupported_claims` | JSON |
| `report` | Day5 形状 JSON |
| `created_at` | |

错租户读不到该验证记录。

### 5.6 Demo 产物

现有命令不变。建议增加手工命令：

```bash
python3 -m agent_system_lab demo
python3 -m agent_system_lab demo --query "请综合分析客户 CUST-003 的档案、订单和商机"
python3 -m agent_system_lab demo --fault-pack order_timeout_once
python3 -m agent_system_lab demo --fault-pack order_permission --query "查询客户 CUST-001 的订单"
python3 -m agent_system_lab demo --query "查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01"
```

Demo JSON 在现有字段外增加：

- `verification`：本次 `passed`、`evidence_coverage`、`unsupported_claims`
- `recovery`：本次采取的策略；无恢复则为 `null`

`CUST-001` 成功路径必须 `verification.passed=true`，且 `record_ids` 仍含 `ORD-*` / `OPP-*`。  
权限拒绝、反转日期必须失败且不编造。  
timeout 一次后恢复：最终成功，Trace 同时有 Executor `RETRY` 与 Recovery 记录。  
本文不预填任何新的评测百分比。

---

## 6. 自动化测试（至少 10 条）

下列为计划用例，**现在没有跑过，不写通过率**。全部应在无 LLM、无 PostgreSQL、无外网条件下运行。

| # | 用例 | 断言要点 |
|---|------|----------|
| 1 | CUST-001 综合分析 | Verifier 通过；evidence 含 ORD-* 与 OPP-* |
| 2 | 去掉订单 `record_ids` 的报告 | Verifier 失败，`missing_record_ids` |
| 3 | 未调用 `order.list` 却声称有订单 | Verifier 失败 |
| 4 | `record_ids` 不在原文中 | Verifier 失败 |
| 5 | 空订单夹具 | `empty_result=true`，不是 `query_failed`；Verifier 可通过 |
| 6 | 查询失败却带 evidence | Verifier 失败 |
| 7 | 冲突已披露且 confidence<=0.4 | 可通过；未降置信则失败 |
| 8 | `order_timeout_once` | Executor 重试后成功；不出现第二次 Recovery 重试风暴 |
| 9 | `order_permission` | `PERMISSION_DENIED`，Recovery=`terminate`，无订单证据 |
| 10 | 反转日期 | `INVALID_ARGUMENT`，日期不被改写，Recovery=`terminate` |
| 11 | CUST-003 | 仍 prune；Verifier 不因缺少订单/商机而失败 |
| 12 | 验证记录租户隔离 | tenant A 的 verification 对 tenant B 不可见 |
| 13 | Trace | 成功 Demo 含 `VERIFY`；失败路径含 `RECOVER` |
| 14 | RAG_SEARCH | 仍 `NOT_IMPLEMENTED`，不伪造 CRM 验证通过 |
| 15 | replan 上限 | 人为制造可 replan 的验证失败后，同一回合最多再跑 1 次 |

Phase 4 合并后不少于 10 条；上表可按实现微调编号，但不得删到 10 条以下。Phase 1–3 原测试不得为迁就 Verifier 而删断言。

---

## 7. 后期阶段（只设计，不排本阶段工时）

| 阶段 | 内容 | 依赖 |
|------|------|------|
| Phase 5 | 复用 32 题、补 Intent/Recovery 等指标、A/B/C/D | 前四阶段；D 组 = Planning + Context + 本阶段 Verifier/Recovery；禁止新造平行题库充数 |
| Phase 6 | RAG SEO | 新工具与新数据集，另开确认 |

Day7 选题 A 的验收（30 任务可跑、Evidence Coverage 可算、冲突/空结果全绿）要到 **Phase 5** 用固定题集跑完才能谈。Phase 4 只把闸和恢复策略接上，不宣称选题 A 完成。

---

## 8. 请用户确认的决策

请逐条回复同意或改口。未确认前不写应用代码。Phase 1 的 D1–D7 与 Phase 3 的 P3-D1–D7 继续有效，除非这次改口。

### P4-D1. 持久化（必须确认）

- **建议**：继续 SQLite stand-in。新建 `verification_reports`；单测用内存实现。PostgreSQL 仍只保留设计。
- **备选 A**：Phase 4 改上 PostgreSQL。
- **备选 B**：验证结果只放 Trace / Demo JSON，不建表（不建议，设计已预留该表）。

### P4-D2. Day5 规则怎么接入

- **建议**：在 Week 3 内重写同等 Verifier 规则，输入改为本阶段 raw `ToolResult`；不修改、不把运行时绑死到 `day5-evidence-verifier` 包。
- **备选**：Week 3 editable 依赖 Day5 包并直接调用其 `verify_report`（要先做 schema 适配）。

### P4-D3. 验证失败后的 replan 上限

- **建议**：同一用户回合最多 replan 1 次；再失败则终止。
- **备选**：验证失败一律终止，本阶段不做 replan（恢复能力会偏弱）。

### P4-D4. 冲突数据从哪来

- **建议**：Week 3 自己检测订单总额 vs 开放商机金额；测试用 overlay / 夹具。不改 demo02 金标。默认 CUST-001 Demo 不强制制造冲突。
- **备选**：改 mock 数据让默认 Demo 必然冲突（会污染上周金标，不建议）。

### P4-D5. timeout 重试放在哪一层

- **建议**：继续由 Executor 做有限重试；Recovery 在重试用尽后 `terminate` 或记录结果，不再套第二套重试。
- **备选**：把 timeout 重试从 Executor 上移到 Recovery（改动面更大）。

### P4-D6. 参数错误与权限错误

- **建议**：`INVALID_ARGUMENT` 与 `PERMISSION_DENIED` 一律 `terminate`；禁止为了“恢复成功”改写日期或绕过权限。
- **备选**：允许 Recovery 把非法日期改回默认窗（违反 E031 教训，不建议）。

### P4-D7. 空结果

- **建议**：`EMPTY_RESULT` 走 `disclose_empty`，任务可成功结束；Verifier 要求空 claim 与空原文一致。
- **备选**：空结果也触发 replan 换日期窗（容易变成偷偷改查询条件，不建议）。

### P4-D8. 429 / 格式异常

- **建议**：本阶段识别 `RATE_LIMIT` 并终止；不新增 429 / 格式异常故障包，文档写明仍未覆盖。
- **备选**：Phase 4 同时补这两个故障包（扩大范围，且还没有 Recovery Rate 尺子）。

---

## 9. 确认后的完成定义

同时满足才算 Phase 4 完成：

- [ ] 用户已确认第 8 节决策
- [ ] Demo CLI 能跑通 CUST-001，`verification.passed=true`，`record_ids` 仍可追溯
- [ ] 无 `record_ids` 的订单类结论会被 Verifier 拦住
- [ ] 空结果与查询失败可区分
- [ ] 权限拒绝、反转日期会终止且不编造、不改写日期
- [ ] timeout 一次后仍可由 Executor 恢复
- [ ] Trace 含 `VERIFY`；失败路径含 `RECOVER`
- [ ] `verification_reports` 可按 tenant 回查
- [ ] pytest 含 ≥ 10 条 Phase 4 测试，且 Phase 1–3 测试仍通过；无 LLM key 可运行
- [ ] README 写明已实现 Verifier 闸与 Recovery，未实现全量评测 / RAG SEO
- [ ] 没有任何新的、未经跑测的基准百分比，也不把单次 `evidence_coverage` 写成 suite 分数
