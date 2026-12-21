# 模块依赖关系

> 箭头表示“运行时调用 / 依赖”，不是目录包含。  
> 实线：Phase 1 将实现。虚线：后续阶段，本周不编码。

---

## 1. Phase 1 依赖图

```mermaid
flowchart TB
  CLI[CLI / 可选 FastAPI]
  RT[AgentRuntime]
  SM[SessionManager]
  SP[SessionPersistence]
  IR[IntentRecognizer]
  ORCH[CrmDemoOrchestrator]
  TS[ToolSelector]
  REG[MCP ToolRegistry]
  EX[ToolExecutor]
  ADP[Week2 Mock MCP Adapter]
  TR[TraceRecorder]
  LLM[LLMProvider 可选]
  W2[crm_eval mock tools / schemas / ToolRuntime]

  CLI --> RT
  RT --> SM
  RT --> IR
  RT --> ORCH
  RT --> TR
  SM --> SP
  IR --> SM
  IR -.-> LLM
  ORCH --> TS
  ORCH --> EX
  ORCH --> SM
  ORCH --> TR
  TS --> REG
  EX --> REG
  EX --> ADP
  EX --> TR
  ADP --> W2
  REG --> W2
```

依赖规则：

1. `SessionManager` 只依赖 `SessionPersistence`，不依赖 LLM、不依赖 MCP。
2. `IntentRecognizer` 可读 Session 历史做继承/修正；默认不调用工具。
3. `ToolSelector` 只读 Registry 元数据与当前意图，不执行工具。
4. `ToolExecutor` 只通过 Registry 解析工具，再调 Adapter；禁止 Demo 代码直接 `data.CUSTOMERS[...]`。
5. `TraceRecorder` 被 Runtime / Executor / Orchestrator 写入；任何模块不得静默吞掉失败事件。
6. Week 3 包 **只读依赖** `crm_eval`。禁止改 `demos/02` 源码来迁就新平台。

---

## 2. 全系统依赖图（含未实现模块）

```mermaid
flowchart TB
  Q[User Query] --> SM[Session Manager]
  SM --> IR[Intent Recognition]
  IR --> PL[Task Planner]
  PL --> PT[Planning Tree]
  PT --> SEL[Tool Selector]
  SEL --> REG[MCP Registry]
  REG --> EX[Tool Executor]
  EX --> OBS[Observation Processor]
  OBS --> CTX[Context Manager]
  CTX --> VER[Self Verifier]
  VER -->|pass| ANS[Final Answer]
  VER -->|fail| REC[Failure Recovery]
  REC --> PT
  SM -.-> MEM[Memory Store]
  CTX -.-> MEM
  EX --> MCP[MCP Servers]
  ALL[以上关键步骤] --> TRACE[Agent Trace]
  EVAL[Evaluation Harness] --> RT2[可替换 AgentRuntime]
  EVAL --> DS[固定数据集 复用 demo02]
```

Phase 1 把 `Task Planner → Planning Tree → Observation → Context → Verifier → Recovery` 收成 `CrmDemoOrchestrator`。替换时：

- Orchestrator 对上仍接收 `Session + IntentResult`
- 对下仍只通过 `ToolSelector` + `ToolExecutor`
- Trace 事件名保持稳定，便于 Phase 5 评分

---

## 3. 允许 / 禁止的依赖

| 从 | 可以依赖 | 禁止依赖 |
|----|----------|----------|
| models | 仅标准库 + Pydantic | 数据库驱动、FastAPI、crm_eval |
| session | models、SessionPersistence | ToolExecutor、LLM SDK |
| intent | models、Session 只读视图、可选 LLMProvider | 直接调 MCP |
| mcp.registry | models、工具元数据 | Session 写库 |
| mcp.adapter | crm_eval 工具执行 | 评测打分代码 |
| executor | registry、adapter、trace、models | Intent 分类、Planner |
| orchestrator | session、intent、selector、executor、trace | 绕过 executor 读 mock 字典 |
| evaluation（后期） | runtime 公共入口、数据集、trace | 在评分函数里改 Agent 行为 |
| api | runtime | 在路由里写业务状态机 |

---

## 4. 外部依赖

| 依赖 | Phase 1 | 说明 |
|------|---------|------|
| pydantic | 是 | 核心模型 |
| pytest | 是 | ≥10 测试 |
| crm_eval（editable 安装 demo02） | 是 | mock MCP 与 schema |
| sqlite3（标准库） | 待确认 | 若接受 Phase 1 stand-in |
| psycopg / PostgreSQL | 设计保留 | 规格目标库 |
| fastapi / uvicorn | 可选 | 不作为 Demo 硬前置 |
| redis | 否 | 规格写可选 |
| langfuse | 否 | 接口预留 |
| mcp SDK | 否（Phase 1） | 先 Registry 抽象；真多 MCP 后置 |
| langchain | 否 | 避免绑框架 |
| 真实 LLM API | 否（默认） | Provider 抽象；无 key 时 Demo 仍可跑 |

---

## 5. 数据流（Phase 1 综合分析 Demo）

```text
1. CLI 给出 user_id / tenant_id / query
2. SessionManager.get_or_create -> 持久化
3. IntentRecognizer.classify(query, session)
     -> CUSTOMER_COMPREHENSIVE + customer_id
4. Orchestrator 按意图生成只读调用序列
     profile -> orders -> opportunities
     （inactive 则在 profile 后停止）
5. 每步：Selector 选工具 -> Executor 校验并调用 -> Trace 记事件
6. 组装 Day5 形状报告：conclusion + evidence.record_ids
7. Session 追加本轮消息与 current_task 摘要
8. 返回报告 + trace_id；JSONL 落盘
```

失败路径（Phase 1 只做到 Executor 层，不做 Replanning）：

- `INVALID_ARGUMENT`：不重试，Trace 记 VALIDATION failed，Demo 停止并返回错误，不编造订单
- `PERMISSION_DENIED`：不重试，停止
- `TOOL_TIMEOUT`：Executor 内有限重试（对齐上周 `max_retries=2`，仅 timeout / connection_error）
- 客户不存在：停止，报告 `query_failed`，不是空画像

---

## 6. 测试对模块的依赖

Phase 1 测试应能在无 LLM、无 PostgreSQL、无外网条件下运行：

| 测试焦点 | 依赖模块 | 使用 stand-in |
|----------|----------|----------------|
| Session 往返与重启恢复 | Session + Persistence | SQLite 文件或内存 |
| 意图枚举与实体抽取 | Intent | 规则识别器 |
| 多轮意图继承 / 修正 | Intent + Session | 同上 |
| Registry 三工具元数据 | Registry | 上周 schema |
| Executor 成功路径 | Executor + Adapter | mock CRM |
| Executor 非法日期不重试 | Executor | `order_bad_date` |
| Executor timeout 有限重试 | Executor | `order_timeout_once` |
| 权限拒绝停止 | Executor | `order_permission` |
| Trace 含关键事件与脱敏 | Trace + Demo | JSONL |
| 综合 Demo 证据可追溯 | 全 Phase 1 链路 | CUST-001 |
| 租户字段写入 Session | Session | 两个 tenant_id 互不可见（若 Phase 1 做最小隔离） |
| RAG_SEARCH 明确未实现 | Intent / Runtime | 不调用 SEO 工具 |

具体用例清单见 `05-phase1-plan.md`。本文件不声明任何通过率。
