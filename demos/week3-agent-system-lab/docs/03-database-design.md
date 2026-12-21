# 数据库设计

> 目标库：PostgreSQL（规格要求 Session 可持久化、重启恢复）。  
> **Phase 1 决策（待确认）**：实现同一套 `SessionPersistence` 接口；默认落地可用 SQLite 文件库作为 stand-in，单测可用内存库。表结构按 PostgreSQL 类型书写；SQLite 映射时 `JSONB`→`TEXT`，`TIMESTAMPTZ`→`TEXT` ISO-8601。  
> 未确认前不创建数据库、不写迁移脚本。

---

## 1. 设计原则

1. LLM 与 Agent 循环 **不得** 直接 `UPDATE` 业务状态；只通过 Session /（后期）Plan 状态机服务写入。
2. 所有业务表带 `tenant_id`，查询必须带租户条件。
3. Trace 与原始工具结果分开存：上下文只保留引用，避免把大 payload 当会话历史无限追加。
4. 规划树、评测、记忆表 **先设计、Phase 1 不建**（或建空迁移但不接入运行时——推荐 Phase 1 只建下列“Phase 1 表”）。
5. 密钥、token 不入库明文；工具参数入库前走与 Day4 相同的脱敏键：`token, password, secret, api_key, authorization, access_key`。

---

## 2. Phase 1 表

### 2.1 `sessions`

会话主表。对应规格 Session Manager 字段。

| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| session_id | UUID | PK | |
| user_id | TEXT | NOT NULL | |
| tenant_id | TEXT | NOT NULL | 租户隔离 |
| status | TEXT | NOT NULL | `active` / `closed` / `expired` |
| conversation_history | JSONB | NOT NULL DEFAULT `[]` | 消息列表；完整工具原文不放这里 |
| current_task | JSONB | NULL | Phase 1：当前意图与 customer_id 摘要 |
| current_plan | JSONB | NULL | Phase 1 恒为 NULL；列预留给 Phase 2 |
| session_summary | TEXT | NULL | Phase 1 可空 |
| memory_reference | TEXT | NULL | 记忆句柄；Phase 3 才解析 |
| last_intent | JSONB | NULL | 上一轮 IntentResult，供多轮继承 |
| created_at | TIMESTAMPTZ | NOT NULL | |
| updated_at | TIMESTAMPTZ | NOT NULL | |
| version | INT | NOT NULL DEFAULT 1 | 乐观锁，防止并发覆盖 |

索引：`(tenant_id, user_id)`，`(tenant_id, updated_at DESC)`。

重启恢复：按 `session_id + tenant_id` 读回；`status=active` 的会话可继续追加消息。Phase 1 不恢复 Planning Tree（尚未实现）。

### 2.2 `session_messages`

把对话从大 JSON 拆出，便于追加与审计。`sessions.conversation_history` 可保留最近 N 条缓存，权威数据以本表为准。Phase 1 若求简，可只写 JSONB，但接口仍按“追加消息”定义，避免后期改 API。

| 列 | 类型 | 约束 |
|----|------|------|
| message_id | UUID | PK |
| session_id | UUID | FK → sessions |
| tenant_id | TEXT | NOT NULL |
| turn_index | INT | NOT NULL |
| role | TEXT | NOT NULL | `user` / `assistant` / `system` |
| content | TEXT | NOT NULL |
| intent_snapshot | JSONB | NULL |
| trace_id | TEXT | NULL |
| created_at | TIMESTAMPTZ | NOT NULL |

唯一约束：`(session_id, turn_index)`。

### 2.3 `agent_traces`

一次用户请求对应一条 trace 头。

| 列 | 类型 | 说明 |
|----|------|------|
| trace_id | TEXT | PK，如 `TRACE-` + hex |
| session_id | UUID | FK |
| tenant_id | TEXT | |
| task_id | TEXT | Demo 可用 `CRM-DEMO-COMPREHENSIVE` 或复用 `E017` 语义时写 `E017` |
| policy_version | TEXT | Phase 1 固定如 `week3-phase1-orchestrator-v1` |
| intent | TEXT | |
| status | TEXT | `running` / `success` / `failed` / `stopped` |
| termination_reason | TEXT | 对齐 Day4 |
| started_at | TIMESTAMPTZ | |
| ended_at | TIMESTAMPTZ | NULL 直到结束 |

### 2.4 `agent_trace_events`

事件级 Trace，兼容 demo02 事件名，并补 Week 3 环节。

| 列 | 类型 | 说明 |
|----|------|------|
| event_id | UUID | PK |
| trace_id | TEXT | FK |
| tenant_id | TEXT | |
| step | INT | |
| turn_index | INT | 对齐 Day4 |
| event_type | TEXT | 见下 |
| tool_name | TEXT | NULL |
| args_summary | JSONB | 已脱敏 |
| status | TEXT | |
| error_type | TEXT | Week 3 错误码 |
| error_message | TEXT | |
| latency_ms | INT | |
| attempt | INT | |
| evidence_id | TEXT | 原始结果引用，不是全文 |
| payload_ref | TEXT | 指向 `tool_raw_results.result_id` |
| created_at | TIMESTAMPTZ | |

Phase 1 最少事件：`SESSION_LOAD` `INTENT` `TOOL_SELECTED` `TOOL_CALL` `VALIDATION` `TOOL_RESULT` `RETRY` `FINAL_ANSWER` `TASK_END`。  
后期再加：`PLAN` `PRUNE` `OBSERVE` `CONTEXT` `VERIFY` `RECOVER`。

另：JSONL 文件仍作为可复制产物，字段对齐 Day4 行 schema，便于和上周轨迹对照。库表与 JSONL 双写；JSONL 不是唯一持久化。

### 2.5 `tool_raw_results`

Observation 压缩前的原文。Phase 1 先存，压缩器 Phase 3 再做。

| 列 | 类型 | 说明 |
|----|------|------|
| result_id | TEXT | PK，如 `EVD-` |
| trace_id | TEXT | |
| tenant_id | TEXT | |
| tool_name | TEXT | |
| success | BOOLEAN | |
| record_count | INT | |
| source | TEXT | Phase 1 固定 `crm-mock-v1` |
| data | JSONB | 工具原始输出 |
| error | JSONB | 失败时 |
| created_at | TIMESTAMPTZ | |

上下文与最终报告只引用 `result_id` / `record_ids`（`CUST-*` `ORD-*` `OPP-*`）。

### 2.6 `tool_registry_entries`

工具注册。Phase 1 可用启动时种子数据写入，不必做管理 UI。

| 列 | 类型 | 说明 |
|----|------|------|
| tool_name | TEXT | PK 之一 |
| server_id | TEXT | PK 之一；Phase 1 = `crm-mock-v1` |
| description | TEXT | |
| input_schema | JSONB | |
| output_schema | JSONB | |
| permission | TEXT | 如 `crm.read` |
| tenant_scope | TEXT | `tenant` / `global_mock` |
| timeout_ms | INT | |
| retry_policy | JSONB | `{max_retries, retryable_errors}` |
| idempotency | TEXT | `read_only` / `idempotent` / `non_idempotent` |
| risk_level | TEXT | `low` / `medium` / `high` |
| enabled | BOOLEAN | |

Phase 1 三工具均为 `read_only` + `low` + `crm.read`。

---

## 3. 后期表（只设计，不排进 Phase 1 编码）

### 3.1 `plans` / `plan_nodes`（Phase 2）

`plan_nodes` 对齐规格：`plan_id, parent_plan_id, intent, description, status, dependencies, execution_result, failure_reason, created_at, updated_at`。  
状态变更必须带 `from_status` 校验；非法迁移拒绝。

建议状态机：

```text
PENDING -> RUNNING -> COMPLETED
                 \-> FAILED -> RETRYING -> RUNNING
                 \-> SKIPPED
PENDING -> SKIPPED   # prune
FAILED  -> PENDING   # replan 生成的新节点，旧节点保持 FAILED
```

### 3.2 `memory_items`（Phase 3）

长期记忆：`memory_id, tenant_id, user_id, kind, content, source_trace_id, created_at`。  
`sessions.memory_reference` 指向集合句柄。

### 3.3 `verification_reports`（Phase 4）

存 Day5 形状报告 + `passed` + `unsupported_claims`。Verifier 只读 `tool_raw_results`，不读模型自评。

### 3.4 `eval_runs` / `eval_task_scores`（Phase 5）

记录：数据集版本、模型/Prompt/工具版本、实验组 A/B/C/D、每题分数、失败分类。  
数据集版本先指向 `2026-03-14.agentbench.v1`。本设计 **不预填任何跑分**。

---

## 4. 租户与权限

Phase 1 最小规则：

- 创建 Session 必须带 `tenant_id`
- `get(session_id)` 必须同时匹配 `tenant_id`，否则视为不存在
- 工具调用把 `tenant_id` 传入 Executor；mock 数据本身无真实租户字段，Adapter 在 Registry 元数据层拒绝 `tenant_scope` 不匹配的调用
- 不实现真实 CRM ACL；`order_permission` 故障包只模拟 `PERMISSION_DENIED`

---

## 5. SQLite stand-in 映射（若用户确认）

| PostgreSQL | SQLite Phase 1 |
|------------|----------------|
| UUID | TEXT |
| JSONB | TEXT（JSON 序列化） |
| TIMESTAMPTZ | TEXT UTC ISO-8601 |
| 部分索引 | 普通索引即可 |

同一 `SessionPersistence`：

- `SqliteSessionPersistence`：Demo 默认（若确认）
- `InMemorySessionPersistence`：单测
- `PostgresSessionPersistence`：接口先写清，实现可放到确认使用 PostgreSQL 之后

服务重启恢复：SQLite 文件保留即可验证“重启后按 session_id 读回”。这 **不等于** 已完成 PostgreSQL 生产部署。

---

## 6. 不入库的内容

- 真实 API key
- 生产 CRM 连接串
- 未脱敏的工具参数
- 伪造的评测汇总

Trace JSONL 目录建议：`demos/week3-agent-system-lab/artifacts/traces/`（编码阶段再创建）。
