# 第三阶段实施计划

> 规格 §9：Phase 3 = Observation Processor、Context Manager、Memory。  
> 本文只排 Phase 3。Phase 4–6 保留设计，**不作为本阶段代码任务**。  
> **当前仍停在确认前：本文不是开工许可。** 未确认第 8 节决策前不写应用代码。

对照：

- 规格：`/cursor/stores/bc-858035cd-78a6-4f7e-8733-1ccee76fba0f/internal/week3-agent-system-lab-spec.md` §3.7–§3.8、§9
- 架构： [01-architecture.md](01-architecture.md) §6.6
- 接口草案： [04-core-interfaces.md](04-core-interfaces.md) Observation / Context / Memory `[P3]`
- 表设计： [03-database-design.md](03-database-design.md) `tool_raw_results`、`memory_items`
- 已落地代码：Phase 1 Session / Intent / Registry / Executor / Trace；Phase 2 Planner / Planning Tree

---

## 1. Phase 3 目标

在 Phase 2 可运行切片上，补一条**可测、无 LLM key 也能跑**的上下文管道：

1. 工具原始结果先落 `tool_raw_results`，上下文和报告只引用 `result_id` / `record_ids`
2. Observation Processor 把 `ToolResult` 压成简洁 Observation，压缩后仍能还原 claim 所需的 `record_ids`
3. Context Manager 组装四层上下文：System / Task / Recent / Long-term
4. 执行 Token Budget、历史压缩、观察摘要、重复结果过滤；禁止把完整工具原文无限追加进会话
5. Memory 落地 `memory_items`，并解析现在恒为 `None` 的 `sessions.memory_reference`
6. Trace 增加 `OBSERVE`、`CONTEXT`；JSONL 的 `observation` 改为压缩后的 Observation，原文用 `evidence_id` 回指
7. 至少 10 条 Phase 3 自动化测试；Phase 1 / Phase 2 既有测试继续通过

验收时 Demo 必须能在无外网、无真实 CRM、默认可无 LLM key 的条件下跑通。默认路径仍是规则 Intent + 规则 Planner，不把 Context 绑到某个模型 SDK。

当前缺口（Phase 2 代码事实，不是新指标）：

- `PlanRunner` 把完整 `ToolResult.model_dump()` 写入 Trace 行和 `plan_nodes.execution_result`
- `SessionManager.update_after_turn` 只把 `session_summary` 写成上一轮 `conclusion`
- `conversation_history` 只追加，没有窗口、没有预算
- `memory_reference` 字段存在，运行时从不写入
- 设计中的 `tool_raw_results` 表尚未建；`evidence_id` 只出现在 Trace 事件上

---

## 2. 复用已有阶段，而不是重做

| 复用 | 做法 |
|------|------|
| Phase 2 Runtime / Planner / Planning Tree / PlanRunner | 工具执行顺序不变；在 `TOOL_RESULT` 之后插入 Observation → Context |
| 三工具 mock MCP 与 CUST/ORD/OPP 数据 | 继续只读依赖 `crm_eval`；不改 demo02 |
| `ToolResult.evidence_id` | 作为 `tool_raw_results.result_id`；没有则由 Processor 生成 `EVD-` id 并回填 |
| Day5 报告形状 | 最终报告仍由现有 `_build_report` 从**原始** `ToolResult` 组装，避免压缩误伤 `record_ids` |
| Day4 Trace 行字段 | 保留；`observation` 改为压缩对象，并带 `raw_result_id` |
| SQLite stand-in | 继续用 `artifacts/sessions/phase1.sqlite`；新表按 PostgreSQL 设计、SQLite 映射 |
| 租户隔离 | Memory / raw results 的读写必须带 `tenant_id` |

不复用为 Phase 3 交付：

- 不把 Day5 verifier 接成闸，也不因 Context 超预算而 Replan
- 不重跑、不改写 demo02 全量 32 题评分
- 不把 Day6 的 41.7% / 100% 写成 Week 3 新结果
- 不修改 `demos/01`、`demos/02`、`day4`–`day6` 源码

---

## 3. 本阶段明确不做

| 不做 | 原因 |
|------|------|
| Self Verifier 闸与 Failure Recovery / Replanning | 规格 Phase 4 |
| 完整 Evaluation 矩阵与 A/B/C/D 对比 | 规格 Phase 5；B 组依赖本阶段 Context，但本阶段不跑对比、不填未测数字 |
| RAG SEO、网站分析、关键词研究 | 规格 Phase 6 |
| 真实 LLM 摘要 / 真实 tokenizer | 默认无 key；预算用确定性估算，见 D2 |
| 向量库、embedding 检索、跨会话语义记忆 | 超出最小切片；Memory 先做结构化条目 |
| 把沟通 / 跟进 / 风险 mock MCP 补进来 | 继续写 `uncertainties`，不编造 |
| FastAPI、PostgreSQL 生产部署、Langfuse、Redis | 已确认 CLI + SQLite stand-in 仍有效 |
| 真实 RL / SFT 训练 | Day7「不做」仍有效 |
| 从零重做 30 题评测 | Day7「不做」仍有效 |
| 伪造压缩率、Token 节省百分比、Intent Accuracy 等新数字 | 规格禁止伪造评测 |

Phase 3 的 Observation **可以**比原文短，但这只是工程压缩，**不等于**已测得上下文收益，也 **不等于** 已实现 Phase 4 Verifier。

---

## 4. 建议实施顺序（确认后）

1. 模型：`Observation`、`TokenBudget`、`TaskContext`、`ContextBundle`、`MemoryItem`
2. `RawResultStore`：SQLite + 内存；Executor 成功或失败后写入 `tool_raw_results`
3. `ObservationProcessor`：三工具字段白名单 + 失败/空结果分支；输出必须含 `record_ids` 与 `raw_result_id`
4. `MemoryStore`：`memory_items`；`memory_reference` 写成 `MEM-{tenant_id}-{user_id}`
5. `ContextManager.build`：四层组装、去重、超预算压缩
6. 接入 `PlanRunner` / `AgentRuntime`：每步工具后 `OBSERVE`，出报告前 `CONTEXT`；Trace 行改写压缩观察
7. 回合结束：更新 `session_summary`（规则拼接，不是模型摘要）；写入本轮 Memory；Recent 窗口裁剪只作用于 Context，不删 Session 权威历史
8. CLI Demo JSON 增加 `observations` 与 `context` 摘要字段（不含 raw payload）
9. `tests/test_phase3.py` ≥ 10 条
10. README：Phase 3 范围、如何跑 Demo / 测试、明确未实现 Verifier / 四组评测 / RAG SEO

每步保持可运行；不先铺 Phase 4 空实现。`POLICY_VERSION` 在编码时改为 `week3-phase3-context-v1`。

建议目录（确认后才创建代码）：

```text
src/agent_system_lab/agent/observation.py
src/agent_system_lab/agent/context.py
src/agent_system_lab/memory/store.py
src/agent_system_lab/memory/__init__.py
tests/test_phase3.py
```

空的 verifier / recovery / evaluation 包继续不建。

---

## 5. 模块行为

### 5.1 原文与压缩分离

```text
Executor 返回 ToolResult
  -> RawResultStore.put(result)          # 全文，含 data / error
  -> ObservationProcessor.process(raw)  # 短观察 + record_ids + raw_result_id
  -> PlanRunner 用原始 ToolResult 做 inactive / 失败判断和最终报告
  -> ContextManager 只吃 Observation，不吃 raw data
```

报告生成继续读原始 `ToolResult`。这样压缩规则写错时，Demo 结论和 `evidence.record_ids` 仍可与 Phase 2 对照；Context 测试单独断言压缩结果。

`tool_raw_results` 列对齐现有设计：`result_id, trace_id, tenant_id, tool_name, success, record_count, source, data, error, created_at`。`result_id` 优先用已有 `evidence_id`。

### 5.2 Observation Processor

输入：一条 `ToolResult`。输出建议字段：

| 字段 | 含义 |
|------|------|
| `tool` | 工具名 |
| `success` | 是否成功 |
| `empty_result` | 成功但 0 条；与失败分开 |
| `record_count` | 原计数 |
| `record_ids` | 从原文抽出的 `CUST-*` / `ORD-*` / `OPP-*` |
| `summary` | 规则短句，例如客户状态、订单笔数与金额合计 |
| `fields` | 白名单后的业务字段，不含无关包装 |
| `raw_result_id` | 回指原文 |
| `error_code` | 失败时的 Week 3 错误码 |
| `duplicate_of` | 若本轮已有相同工具+相同 record_ids，指向先前 Observation |

三工具保留字段（压缩时不得丢掉）：

| 工具 | 必须保留 |
|------|----------|
| `customer.get_profile` | `customer_id, customer_name, industry, country, status` |
| `order.list` | 每条 `order_id, amount, currency, status, created_at`；以及 `total` |
| `opportunity.list` | 每条 `opportunity_id, name, amount, currency, stage, status`；以及 `total` |

规则：

- 成功有数据：抽出全部 `record_ids`，一条都不能在压缩中消失
- 成功空列表：`empty_result=true`，`record_ids=[]`，不得写成查询失败
- 失败：不编造 `fields`；保留 `error_code` / `message`
- 不把 raw `data` 再复制进 Observation

当前 mock 字段本来就短。Phase 3 仍要做白名单和 `raw_result_id` 分离，这样以后工具变胖时 Context 不会跟着膨胀。测试用「原文含额外噪声字段的假 ToolResult」证明噪声进不了 Observation。

### 5.3 Context Manager

`build(session, task, budget) -> ContextBundle`

四层：

| 层 | 来源 | 内容上限（建议默认，待 D3 确认） |
|----|------|----------------------------------|
| System | 固定规则文本 | 平台约束：只读 mock、结论必须带证据、禁止编造沟通/跟进/风险 |
| Task | 当前 intent、entities、plan_id、本轮 Observation 列表 | 本轮全部 Observation；这是当前任务，不因预算先删 `record_ids` |
| Recent | `conversation_history` 最近窗口 | 默认最近 6 条消息（约 3 轮）；更早的只留在 Session 存储 |
| Long-term | `memory_reference` 解析出的 `memory_items` | 默认最多 5 条，按 `created_at` 新到旧 |

`ContextBundle` 至少包含：四层正文或结构化块、估算 token 数、是否发生压缩、被丢掉的 recent 条数、引用的 `raw_result_id` 列表。

规格要求的动作，Phase 3 用规则实现：

1. **Token Budget**：默认 `max_tokens=1200`。估算函数见 D2，不调用模型。
2. **History Compression**：Recent 超出窗口的消息不进入 bundle；需要时把更早轮次收成一条 `session_summary` 引用，不把全文再塞回去。
3. **Observation Summarization**：Task 层使用 Observation.`summary` + `record_ids`，不使用 raw payload。
4. **Duplicate Result Filtering**：同一 `tool + record_ids` 只保留最新一条 Observation，旧条目标 `duplicate_of`。
5. **Context Reconstruction**：进程重启后，用 Session + Memory + 本轮 Observation 重建 bundle；不依赖内存里的上一轮对象。

超预算时的丢弃顺序（先丢最不可惜的）：

1. 缩短 Long-term 到更少条目
2. 缩短 Recent 窗口
3. Task 层 Observation 的 `fields` 可再收成只留 `summary + record_ids`
4. **禁止**丢掉本轮任何 `record_ids` 或 `raw_result_id`
5. 若做到第 3 步仍超预算：仍返回 bundle，标记 `over_budget=true`，Trace `CONTEXT` 记 `status=truncated`；不因此失败任务，也不假装已经塞进预算

System 层文本保持短且固定，避免把 README 全文灌进上下文。

### 5.4 Memory

表 `memory_items`：`memory_id, tenant_id, user_id, kind, content, source_trace_id, created_at`。

Phase 3 只写结构化 `kind`：

| kind | 何时写 | content 最少字段 |
|------|--------|------------------|
| `customer_focus` | 本轮识别到 `customer_id` | `customer_id` |
| `last_report` | 本轮有成功报告 | `conclusion` 短文本、`record_ids`、`intent` |
| `inactive_stop` | CUST-003 一类读档后 prune | `customer_id`、`status=inactive` |

约束：

- 读写必须带 `tenant_id`；跨租户 `list` 得到空
- `sessions.memory_reference` = `MEM-{tenant_id}-{user_id}`，同一用户跨 session 可共享长期记忆
- 不写 raw 工具全文；需要原文时用 `source_trace_id` + `raw_result_id` 回查
- 不根据模型自由发挥写记忆；没有对应事实就不写
- 单测用内存实现；Demo 用 SQLite

`session_summary` 在回合结束后用规则更新，例如：`最近意图 CUSTOMER_COMPREHENSIVE；客户 CUST-001；结论：...`。这是 Recent 压缩的材料，不是长期记忆的唯一存储。

### 5.5 Runtime 接入点

Phase 2 主路径保持：

```text
Session -> Intent -> Plan -> Tool Select/Execute -> Report
```

Phase 3 插入：

```text
TOOL_RESULT
  -> 存 raw
  -> OBSERVE（Observation）
  -> …计划继续…
报告生成前
  -> CONTEXT（ContextBundle）
FINAL_ANSWER
回合结束写 Memory / session_summary / memory_reference
```

`RAG_SEARCH` / 缺 `customer_id` 等未调工具的路径：可以建只有 System + Recent + Long-term 的 Context，但不伪造 Observation。

`inactive` 客户：profile Observation 必须留下 `status=inactive` 与 `CUST-003`；被 prune 的订单/商机节点不产生假 Observation。

非法日期：失败 Observation 保留 `INVALID_ARGUMENT`，不改写日期窗。

### 5.6 Demo 产物

现有命令不变：

```bash
python3 -m agent_system_lab demo
python3 -m agent_system_lab demo --query "请综合分析客户 CUST-003 的档案、订单和商机"
python3 -m agent_system_lab export-suite
```

`week3_phase1_demo.json` 文件名 Phase 3 可暂留，避免无意义改名；README 写明内容已是 Phase 3。JSON 在现有字段外增加：

- `observations`：本轮压缩观察
- `context`：四层摘要、`estimated_tokens`、`compressed`、`over_budget`
- `memory_reference`

报告里的 `evidence.record_ids` 必须仍能对上 `CUST-001` / `ORD-1001` / `ORD-1002` / `OPP-1001`。本文不预填任何新的评测百分比。

---

## 6. 自动化测试（至少 10 条）

下列为计划用例，**现在没有跑过，不写通过率**。全部应在无 LLM、无 PostgreSQL、无外网条件下运行。

| # | 用例 | 断言要点 |
|---|------|----------|
| 1 | profile 压缩 | Observation 含 `CUST-001` 与 status；不含未允许的噪声字段 |
| 2 | orders 压缩 | `record_ids` 含窗口内全部 `ORD-*`；金额字段仍在 |
| 3 | 空订单 | `empty_result=true`，不是 `query_failed` |
| 4 | 工具失败 | Observation 带错误码，无编造 `record_ids` |
| 5 | raw 可回查 | 用 `raw_result_id` + `tenant_id` 能取回原文；错租户取不到 |
| 6 | 重复过滤 | 同一工具同一 `record_ids` 第二次进入 Context 时被标重复 |
| 7 | Recent 窗口 | 写入超过窗口的多轮后，bundle 的 Recent 不超过上限；Session 存储仍保留全文 |
| 8 | 超预算 | 人为调低 `max_tokens` 后 `compressed=true` 或 `over_budget=true`，本轮 `record_ids` 仍在 |
| 9 | Memory 写入与引用 | 成功 Demo 后 `memory_reference` 非空，能列出 `last_report` |
| 10 | Memory 租户隔离 | tenant A 的记忆对 tenant B 不可见 |
| 11 | 重启重建 | 新 Runtime 实例 restore session 后仍能 build 出含 Long-term 的 Context |
| 12 | Trace | 综合 Demo 的 events 含 `OBSERVE`、`CONTEXT`；JSONL 行含压缩 observation 与 `raw_result_id` |
| 13 | 综合 Demo CUST-001 | 报告 evidence 仍含 `ORD-*` 与 `OPP-*` |
| 14 | CUST-003 | 仍 prune；Observation 只有 profile；无订单假数据 |
| 15 | 反转日期 | 仍 `INVALID_ARGUMENT`，日期不被改写 |
| 16 | RAG_SEARCH | 仍 `NOT_IMPLEMENTED`，无工具 Observation |

Phase 3 合并后不少于 10 条；上表可按实现微调编号，但不得删到 10 条以下。Phase 1 / Phase 2 原测试不得为迁就 Context 而删断言。

---

## 7. 后期阶段（只设计，不排本阶段工时）

| 阶段 | 内容 | 依赖 |
|------|------|------|
| Phase 4 | Day5 Verifier 接入、Recovery、空结果/冲突 | Phase 3 的 raw 引用与 Observation；故障包仍缺 429/冲突/格式 |
| Phase 5 | 复用 32 题、补 Intent/Recovery 等指标、A/B/C/D | 前四阶段；B 组 = 加上本阶段 Context Manager；禁止新造平行题库充数 |
| Phase 6 | RAG SEO | 新工具与新数据集，另开确认 |

Day7 选题 A 的验收（30 任务可跑、Evidence Coverage 可算、冲突/空结果全绿）更接近 **Phase 4–5**。Phase 3 只把上下文管道准备好，不宣称选题 A 完成。

---

## 8. 请用户确认的决策

请逐条回复同意或改口。未确认前不写应用代码。Phase 1 已确认的 D1–D7（SQLite stand-in、规则 Intent、CLI、目录、三工具、只读依赖 demo02、当时不接 Verifier 闸）继续有效，除非这次改口。

### P3-D1. 持久化（必须确认）

- **建议**：继续 SQLite stand-in。新建 `tool_raw_results`、`memory_items`；单测用内存实现。PostgreSQL 仍只保留设计。
- **备选 A**：Phase 3 改上 PostgreSQL。
- **备选 B**：raw / memory 只放内存（无法做重启重建，不建议）。

### P3-D2. Token 估算

- **建议**：确定性估算，不引入 tokenizer 依赖。ASCII 按 4 字符约 1 token，非 ASCII 按 1 字约 1 token。预算默认 `max_tokens=1200`。文档写明这是估算，不是某模型的真实计费 token。
- **备选**：接入指定模型的真实 tokenizer（需提供模型名；无网环境可能失败）。

### P3-D3. 窗口与条数默认值

- **建议**：Recent = 最近 6 条消息；Long-term = 最多 5 条 memory；System 固定短文本。
- **备选**：给出另一组数字。

### P3-D4. Memory 范围

- **建议**：结构化记忆，按 `tenant_id + user_id` 共享；`memory_reference = MEM-{tenant_id}-{user_id}`。只写 `customer_focus` / `last_report` / `inactive_stop`。
- **备选 A**：记忆仅绑定单个 `session_id`，不跨会话。
- **备选 B**：Phase 3 只做 Observation + Context，Memory 表建了但 Demo 不写（不建议，规格把 Memory 放在 Phase 3）。

### P3-D5. 报告是否改走 Observation

- **建议**：最终 `AnalysisReport` 仍从原始 `ToolResult` 生成；Context 只消费 Observation。两条路径用测试锁住 `record_ids` 一致。
- **备选**：报告也改为只读 Observation（更贴近未来 LLM 路径，但压缩 bug 会直接污染 Demo 结论）。

### P3-D6. Trace 行里的 observation

- **建议**：JSONL `observation` 改为压缩 Observation，并带 `raw_result_id`；全文只在 `tool_raw_results`。
- **备选**：Trace 行继续存全文（不利于“上下文不膨胀”，也和 raw 表重复）。

### P3-D7. 无工具路径是否仍 build Context

- **建议**：要。`RAG_SEARCH` 与缺 `customer_id` 也产出 System / Recent / Long-term，便于以后统一入口。
- **备选**：只有实际调用了工具才 build Context。

---

## 9. 确认后的完成定义

同时满足才算 Phase 3 完成：

- [ ] 用户已确认第 8 节决策
- [ ] Demo CLI 能跑通 CUST-001，报告 `record_ids` 仍可追溯，JSON 含 observations 与 context
- [ ] 工具原文可按 `raw_result_id` + tenant 回查
- [ ] `memory_reference` 可解析，跨租户不可见
- [ ] Trace 含 `OBSERVE`、`CONTEXT`
- [ ] 超预算时不丢本轮 `record_ids`
- [ ] pytest 含 ≥ 10 条 Phase 3 测试，且 Phase 1 / Phase 2 测试仍通过；无 LLM key 可运行
- [ ] README 写明已实现 Observation / Context / Memory，未实现 Verifier 闸 / 全量评测 / RAG SEO
- [ ] 没有任何新的、未经跑测的基准百分比或“节省了百分之多少 token”的宣称
