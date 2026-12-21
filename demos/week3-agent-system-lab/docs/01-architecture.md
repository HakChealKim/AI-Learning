# 技术架构说明

> 范围：全系统架构设计。本周只规划 Phase 1 编码，其余阶段保留设计、不排期实现。  
> 约束：全程 mock / 沙箱；不连生产 CRM；不伪造评测数字；LLM 不得用自我评价替代客观验证。

---

## 1. 目标与定位

本项目是面向企业业务场景的 **Agent 系统工程实验平台**，不是 Chatbot。

要能：

1. 记录执行轨迹（Agent Trace）
2. 在固定任务集上跑基准（Evaluation，后续阶段）
3. 在相同模型、数据集、工具环境下比较不同 Agent 架构

Phase 1 核心场景：**CRM 客户分析**。后续扩展 RAG SEO、网站内容分析、关键词研究与 SEO 优化。

对照上周选题 A：Evidence-aware CRM Analyst。Week 3 规格比选题 A 更宽（Session / Intent / Planning / Context / Recovery / 四组对比 / RAG SEO），因此：

- **长期目标**按本周规格做分层架构
- **本周交付**只落到规格 §11 的 Phase 1 清单
- **评测资产复用**上周 demo02 的 32 题与 mock MCP，禁止从零重做 30 题评测

---

## 2. 分层闭环

规格要求的主链路：

```text
User Query
  -> Session Manager
  -> Intent Recognition
  -> Task Planner
  -> Planning Tree
  -> Tool Selector
  -> MCP Tool Registry
  -> Tool Executor
  -> Observation Processor
  -> Context Manager
  -> Self Verifier
       |-- 未通过 -> Failure Recovery -> Replanning -> 再入后续环节
       |-- 通过   -> Final Answer Generator
全程记录 Agent Trace
```

Phase 1 **只实现**其中可运行的最小切片：

```text
User Query
  -> Session Manager          [Phase 1]
  -> Intent Recognition       [Phase 1]
  -> 固定 CRM Demo 调度        [Phase 1 占位，不是 Task Planner / Planning Tree]
  -> Tool Selector（规则）     [Phase 1 最小版]
  -> MCP Tool Registry        [Phase 1：单 Server，复用上周三工具]
  -> Tool Executor            [Phase 1]
  -> 模板化 Final Answer       [Phase 1：结论必须带 source_tool + record_ids]
  -> Agent Trace              [Phase 1：事件级 + Day4 行字段]
```

下列模块 **设计保留、Phase 1 不编码**：

| 模块 | 阶段 | Phase 1 处理 |
|------|------|----------------|
| Task Planner | Phase 2 | 用固定 Demo 调度代替；接口先占位 |
| Planning Tree | Phase 2 | 不建树、不做 branch/prune/resume |
| Observation Processor | Phase 3 | Executor 只做统一结果格式，不做压缩管道 |
| Context Manager / Memory | Phase 3 | Session 只保存 conversation_history 与 session_summary 占位 |
| Self Verifier | Phase 4 | Demo 报告沿用 Day5 字段形状，但不接入 Verifier 闸 |
| Failure Recovery | Phase 4 | Executor 仅保留上周已有的有限重试（timeout / connection_error） |
| Evaluation 四组对比 | Phase 5 | 不跑 A/B/C/D 矩阵；测试集接口预留复用 demo02 |
| RAG SEO | Phase 6 | Intent 枚举预留 `RAG_SEARCH` / `SEO_ANALYSIS`，运行时返回未实现 |

---

## 3. 运行时视图

### 3.1 Phase 1 进程

建议单进程 Python 包，CLI 跑通 CRM Demo；FastAPI 作为可选薄封装，不阻塞 Phase 1。

```text
CLI / FastAPI
    -> AgentRuntime
         -> SessionManager
         -> IntentRecognizer
         -> CrmDemoOrchestrator   # Phase 1 专用，不可膨胀成 Planner
         -> ToolSelector
         -> ToolRegistry
         -> ToolExecutor
         -> TraceRecorder
         -> SessionPersistence    # 接口独立，不绑 LLM 框架
```

### 3.2 后续完整 Agent

Phase 2–4 把 `CrmDemoOrchestrator` 替换为 Planner + Planning Tree + Context + Verifier + Recovery。  
Session、Intent、Registry、Executor、Trace **保持同一接口**，避免推倒重来。

### 3.3 对比实验（Phase 5，不本周实现）

| 组 | 能力 |
|----|------|
| A Baseline | 简单 ReAct 直接调 MCP |
| B | + Context Manager |
| C | + Planning Tree |
| D Full | Planning Tree + Context + Self Verifier + Failure Recovery |

控制变量：同一模型版本、同一数据集、同一工具环境。上周 Day6 的 12 题对比可作方法参考；其 Prompt-only 是本地 stand-in `prompt-only-local-v1`，**不是真实 LLM 成绩**，本平台后续不得把该数字写成模型评测。

---

## 4. 技术选型

| 项 | 规格 | 架构决定 |
|----|------|----------|
| 语言 | Python | Python 3.12 |
| API | FastAPI | Phase 1 可后置；Demo 先 CLI |
| 模型 | Pydantic | 全部核心对象用 Pydantic v2 |
| 持久化 | PostgreSQL；Redis 可选 | **表结构按 PostgreSQL 设计**；Phase 1 默认实现见第 9 节待确认项 |
| MCP | MCP SDK | Phase 1 用 Registry 包装上周 mock 工具，不接真实多 MCP |
| 可观测 | Langfuse 可选 | Phase 1 本地 JSONL Trace；Langfuse 适配器接口预留 |
| 测试 | pytest | Phase 1 ≥ 10 条自动化测试 |
| LLM | Provider 抽象 | 不绑定单一模型或单一 Agent 框架 |

禁止：把生产 CRM 当环境；绕过租户/权限；用 LLM 自评分当 Task Success。

---

## 5. 与上周资产的关系

### 5.1 复用（只读引用，不改原目录）

| 资产 | 路径 | Week 3 用法 |
|------|------|-------------|
| 三工具 mock MCP | `demos/02-crm-multi-tool-eval`：`customer.get_profile` / `order.list` / `opportunity.list` | Phase 1 Registry 的唯一数据源 |
| Mock 数据 | `crm_eval.tools.data`：CUST-001/002/003、ORD-*、OPP-* | Demo 与测试夹具 |
| 输入/输出 schema | `crm_eval.schemas` | Registry `input_schema` / `output_schema` 的来源 |
| 执行运行时 | `ToolRuntime`：schema 校验、timeout、permission、有限重试 | Executor 底层可包装，不复制一套故障逻辑 |
| 故障包 | `order_timeout_once` / `order_permission` / `order_bad_date` | Phase 1 测试可注入；不扩展为完整故障矩阵 |
| 事件 Trace | demo02 `TraceEvent` | Phase 1 基础 Trace |
| 轨迹行 | Day4：`trace_id, task_id, turn_index, policy_version, state, action, tool_name, arguments, observation, reward, termination_reason` | Trace 落盘字段对齐，便于以后 SFT |
| 结构化结论 | Day5：`conclusion / evidence[{claim,source_tool,record_ids}] / uncertainties / next_actions` | Demo 最终报告形状 |
| 固定 32 题 | `2026-03-14.agentbench.v1` | **Phase 5 复用**；Phase 1 不重跑全量评测 |
| Day6 12 题切片与失败分类 | E001…E032 | 设计 Evaluation 时引用，不在 Phase 1 宣称新分数 |

### 5.2 明确不复用成“新评测”

- 不新建一套平行的 30 题评测框架
- 不修改 `demos/02` 评分口径去迁就新平台
- 不把 Day6 的 `prompt-only-local-v1` 成绩当作 Week 3 基线

### 5.3 demo01

`demos/01-crm-agent-ahe` 是 LangChain AHE 学习 demo。Week 3 **不绑定 LangChain**。工具名与 mock 数据可对照，执行栈独立。

---

## 6. 模块职责（全系统）

### 6.1 Session Manager
持有 `session_id, user_id, tenant_id, conversation_history, current_task, current_plan, session_summary, memory_reference`。  
读写必须走 `SessionPersistence`。服务重启后按 `session_id` 恢复。LLM 框架不得直接改 Session 存储。

### 6.2 Intent Recognition
输出 JSON：`intent, entities, required_data, requires_tools, complexity`。  
意图枚举：`CUSTOMER_PROFILE, CUSTOMER_PURCHASE, CUSTOMER_RISK, CUSTOMER_OPPORTUNITY, CUSTOMER_FOLLOWUP, CUSTOMER_COMPREHENSIVE, RAG_SEARCH, SEO_ANALYSIS, GENERAL_QA`。  
支持多轮继承与修正：本轮未给 `customer_id` 时继承上一轮；用户更正实体时覆盖。  
Phase 1 默认 **规则识别器**（可测、无 API key）；`LLMProvider` 作为可选实现，未确认前不作为 Demo 默认路径。

与上周 intent 映射（设计对照，不是新指标）：

| 上周 demo02 | Week 3 |
|-------------|--------|
| profile | CUSTOMER_PROFILE |
| orders | CUSTOMER_PURCHASE |
| opportunities | CUSTOMER_OPPORTUNITY |
| 综合三工具题 | CUSTOMER_COMPREHENSIVE |

`CUSTOMER_RISK` / `CUSTOMER_FOLLOWUP` 在上周无独立工具；Phase 1 可识别意图，但数据仍只能来自现有三工具，缺字段必须写入 `uncertainties`，不得编造。

### 6.3 Task Planner / Planning Tree
Planner 拆子任务、依赖、并行、动态调整。状态：`PENDING RUNNING COMPLETED FAILED SKIPPED RETRYING`。  
Planning Tree 参考 AGENTOCCAM：`branch / prune / resume / complete / replan`。  
LLM 不得直接写库改任务状态，必须经过业务状态机。

### 6.4 MCP Tool Registry
每条工具：`tool_name, description, input_schema, output_schema, permission, tenant_scope, timeout, retry_policy, idempotency, risk_level`。  
Phase 1：一个逻辑 Server `crm-mock-v1`，注册上周三工具。多 Server、审批流后置。

### 6.5 Tool Executor
参数 Schema 校验、超时、错误分类、有限重试、幂等、执行日志。  
统一结果：`success, tool, data, source, timestamp, record_count, error`。  
写操作默认不存在（上周工具全是只读）；若以后加工具，禁止无条件重试。

错误映射（Executor 内部分类，Recovery 策略 Phase 4）：

| 上周 `ErrorType` | Week 3 |
|------------------|--------|
| validation_error | INVALID_ARGUMENT |
| timeout | TOOL_TIMEOUT |
| connection_error | TOOL_UNAVAILABLE |
| permission_error | PERMISSION_DENIED |
| not_found | 业务失败；空列表与失败必须分开 |
| （尚未注入） | EMPTY_RESULT / DATA_CONFLICT / RATE_LIMIT / VERIFICATION_FAILED |

Day2/Day6 已记录：故障包仍缺 429 / 冲突 / 格式异常。Phase 1 **不假装这些已覆盖**。

### 6.6 Observation Processor / Context Manager
Phase 3。四层上下文：System / Task / Recent / Long-term。禁止无限追加历史。压缩不得丢掉 claim 所需的 `record_ids`。

### 6.7 Self Verifier
Phase 4。检查任务完成、必需数据、关键字段、证据、过期、冲突、无依据推断。  
优先复用 Day5：claim ↔ `source_tool` + `record_ids`；空结果 ≠ 查询失败。  
不能只看 Agent 最终回答。

### 6.8 Failure Recovery
Phase 4。策略：改参、有限重试、换工具、补查、Prune、Replan、终止。

### 6.9 Evaluation
Phase 5。指标按规格列出，**本架构不填写任何未实测数字**。  
复用 demo02 的 Tool Selection / Parameter / Task Success / Evidence Coverage / Avg Tool Calls / Avg Latency。  
规格新增、上周未落地：Intent Accuracy、Execution Success Rate、Recovery Success Rate、Hallucination Rate、Cost per Task。其中 Recovery Rate 在 Day2 仍不是 suite 指标。

---

## 7. CRM 场景与 Phase 1 Demo 边界

| 场景 | 规格 | Phase 1 |
|------|------|---------|
| A 客户画像 | 档案字段 | 可跑：`customer.get_profile` |
| B 采购分析 | 订单 | 可跑：`order.list`；需日期窗 |
| C 销售机会 | 商机 | 可跑：`opportunity.list` |
| D 客户风险 | 风险结论 | 只能基于现有档案/订单/商机做有限陈述，缺数据进 uncertainties |
| E 综合分析 | 画像、采购、沟通、机会、风险、跟进、证据 | **Demo 主路径**：三工具取证 + Day5 报告形状。沟通/跟进无 MCP，必须标明缺失 |

Demo 默认题建议复用 E017 语义：CUST-001，综合查看档案、订单、商机。结论必须能追溯到 `CUST-001` / `ORD-*` / `OPP-*`。

`inactive` 客户（CUST-003）应停止扩查并说明，对齐上周动态题，但仍不是完整 Planner。

---

## 8. 建议目录（确认后才创建代码）

仓库惯例是 `demos/<week>-<name>/`。规格写的是 `agent-system-lab/`。建议落地为：

```text
demos/week3-agent-system-lab/
  docs/                  # 本方案（已有）
  app/
    api/                 # FastAPI，可选
    agent/
      planner/           # Phase 2 空包，不实现
      planning_tree/
      tool_selector/
      executor/
      verifier/
      recovery/
      context/
      memory/
    mcp/
    session/
    evaluation/
    models/
    services/
  benchmarks/
    datasets/            # 指向或拷贝引用 demo02 数据集版本号，不重写金标
    scenarios/
    expected_results/
  experiments/
    baseline/
    context_manager/
    planning_tree/
    full_agent/
  prompts/
  tests/
  docker-compose.yml     # 仅当确认 PostgreSQL 时需要
  pyproject.toml
  README.md
```

Phase 1 只落地：`app/models`、`session`、意图、`mcp` registry、`executor`、trace、CRM demo、`tests`。空的后续包可以不建，避免“脚手架即已实现”的误解。

---

## 9. Phase 1 必须由用户确认的决策

详见 `05-phase1-plan.md`。摘要：

1. **持久化**：规格要求 PostgreSQL。建议 Phase 1 用 SQLite 实现同一 `SessionPersistence` 接口，表结构按 PostgreSQL 编写；内存实现仅用于单测。是否接受该 stand-in？
2. **Intent 默认实现**：规则识别器 vs 必须接真实 LLM。
3. **Demo 入口**：CLI 先行，还是 Phase 1 必须带 FastAPI。
4. **目录名**：`demos/week3-agent-system-lab` vs 规格中的 `agent-system-lab`。
5. **工具面**：Phase 1 是否只复用三工具（推荐），还是先扩沟通/跟进 mock。
6. **与上周代码**：`pip install -e ../02-crm-multi-tool-eval` 只读依赖，不改 demo02。

未确认前不写应用代码。
