# 第一阶段实施计划

> 规格 §11：不要一次实现全部。  
> 本文只排 Phase 1。Phase 2–6 保留设计，**不作为本周代码任务**。  
> **当前仍停在确认前：本文不是开工许可。**

---

## 1. Phase 1 目标

做一个最小可运行切片：

1. 项目目录与架构文档（文档已完成；目录与代码待确认后创建）
2. 核心 Pydantic 模型
3. Session Manager（含独立 Persistence）
4. Intent Recognition
5. MCP Tool Registry
6. Tool Executor
7. 一个可运行的 CRM 客户分析 Demo
8. 基础 Agent Trace
9. 至少 10 条自动化测试

验收时 Demo 必须能在无外网、无真实 CRM、默认可无 LLM key 的条件下跑通（若用户确认规则 Intent）。

---

## 2. 复用上周，而不是重做

| 复用 | 做法 |
|------|------|
| 三工具 mock MCP 与 CUST/ORD/OPP 数据 | Week 3 Adapter 只读调用 `crm_eval` |
| 输入 schema、日期校验、错误类型 | 映射到 Week 3 `ToolErrorCode` |
| `ToolRuntime` 有限重试 | Executor 包装，不重写故障注入 |
| 故障包 `order_timeout_once` / `order_permission` / `order_bad_date` | 仅用于 Phase 1 测试 |
| Day4 轨迹字段、参数脱敏键 | Trace JSONL |
| Day5 报告形状 | Demo 最终输出 |
| 32 题数据集版本号 | 只在文档与后期 Evaluation 引用 |

不复用为 Phase 1 交付：

- 不重跑、不改写 demo02 全量 32 题评分
- 不把 Day6 的 41.7% / 100% 写成 Week 3 新结果
- 不修改 `demos/01`、`demos/02`、`day4`–`day6` 源码

---

## 3. 本周明确不做

| 不做 | 原因 |
|------|------|
| Planning Tree（branch/prune/resume/replan） | 规格 Phase 2 |
| 完整 Task Planner（并行子任务、动态改计划） | 规格 Phase 2 |
| Observation Processor / 四层 Context / Memory | 规格 Phase 3 |
| Self Verifier 闸与 Failure Recovery / Replanning | 规格 Phase 4；Day5 代码可后期接入 |
| 完整 Evaluation 矩阵与 A/B/C/D 对比 | 规格 Phase 5；且 Day2 Recovery Rate 仍非 suite 指标 |
| RAG SEO、网站分析、关键词研究 | 规格 Phase 6 |
| 真实多 MCP Server | Phase 1 只注册一个 mock Server |
| 生产 CRM、写操作、审批流 | 安全与范围 |
| 真实 RL / SFT 训练 | Day7「不做」仍有效 |
| 从零重做 30 题评测 | Day7「不做」仍有效 |
| 伪造 Intent Accuracy / Hallucination Rate 等新指标数字 | 规格禁止伪造评测 |
| 默认接入 Langfuse / Redis | 规格为可选 |

Phase 1 Demo 的综合结论 **可以** 带 `evidence.record_ids`，但这只是报告形状，**不等于** 已实现 Phase 4 Verifier。

---

## 4. 建议实施顺序（确认后）

1. 建包：`pyproject.toml`、`app/models`、pytest 配置；editable 依赖 demo02  
2. Pydantic 模型：Session / Intent / ToolSpec / ToolResult / TraceEvent / AnalysisReport  
3. `SessionPersistence` 三实现中的已确认子集 + `SessionManager`  
4. 规则 `IntentRecognizer`（含继承/修正）  
5. `ToolRegistry` 注册三工具  
6. `ToolExecutor` + mock Adapter + 错误映射  
7. `TraceRecorder` 双写（存储 + JSONL）  
8. `CrmDemoOrchestrator` + CLI  
9. ≥10 条测试  
10. README：如何安装、如何跑 Demo、如何跑测试  

每步保持可运行；不先铺 Phase 2 空实现。

---

## 5. CRM Demo 行为

默认查询：综合分析 `CUST-001`。

期望路径：

1. 创建或恢复 Session  
2. 意图 `CUSTOMER_COMPREHENSIVE`，实体 `customer_id=CUST-001`  
3. 依次调用 `customer.get_profile`、`order.list`、`opportunity.list`  
4. 报告含客户名、订单 `record_ids`、商机 `record_ids`  
5. 沟通记录、跟进任务：上周无工具 → 写入 `uncertainties`，不编造  
6. 打印 `trace_id`，写出 JSONL  

附加可手工命令（测试覆盖其中自动化部分）：

- `CUST-003` inactive：读档后停止，不把“无订单”说成查询失败  
- 非法日期：返回 `INVALID_ARGUMENT`，不改写成默认日期窗（对照上周 E031 教训）  
- 未知客户：`query_failed=true`

日期窗：若用户未给，Demo 使用与 demo02 相同的默认 `2026-09-01`～`2026-12-01`，并在报告 `uncertainties` 或脚注中写明“使用默认日期窗”。不得在用户给出反转日期时偷偷改回默认窗。

---

## 6. 自动化测试（至少 10 条）

下列为计划用例，**现在没有跑过，不写通过率**。

| # | 用例 | 断言要点 |
|---|------|----------|
| 1 | Session 创建后按 id+tenant 读回 | 字段一致 |
| 2 | 错误 tenant 读取 | 得不到该会话 |
| 3 | Persistence 重启恢复 | 新 Manager 实例仍能 restore（文件库） |
| 4 | `version` 冲突保存 | 失败，不覆盖 |
| 5 | 意图：画像问句 | `CUSTOMER_PROFILE` + `CUST-001` |
| 6 | 多轮继承 customer_id | 第二轮无 id 仍指向同一客户 |
| 7 | 多轮修正 customer_id | 更正后实体更新 |
| 8 | Registry 列出三工具 | 名称、input_schema、read_only |
| 9 | Executor 成功取档 | `success`、`record_count`、`source`、`timestamp` |
| 10 | 非法日期 | `INVALID_ARGUMENT`，attempt 不因重试增加业务成功 |
| 11 | timeout 故障包 | 出现 `RETRY`，最终成功或按策略失败；重试有上限 |
| 12 | permission 故障包 | `PERMISSION_DENIED`，不重试 |
| 13 | Trace JSONL | 含 INTENT / TOOL_CALL / TOOL_RESULT / TASK_END；敏感键脱敏 |
| 14 | 综合 Demo CUST-001 | evidence 含 ORD-* 与 OPP-* |
| 15 | RAG_SEARCH | `NOT_IMPLEMENTED`，无工具调用 |

Phase 1 合并后不少于 10 条；上表可按实现微调编号，但不得删到 10 条以下。

---

## 7. 后期阶段（只设计，不排本周工时）

| 阶段 | 内容 | 依赖 |
|------|------|------|
| Phase 2 | Task Planner、Planning Tree、状态机、计划持久化 | Phase 1 Session / Trace / Executor |
| Phase 3 | Observation 压缩、Context 四层、Memory | Phase 1 raw results |
| Phase 4 | Day5 Verifier 接入、Recovery、空结果/冲突 | Phase 1 报告形状；故障包仍缺 429/冲突/格式 |
| Phase 5 | 复用 32 题、补 Intent/Recovery 等指标、A/B/C/D | 前四阶段；禁止新造平行题库充数 |
| Phase 6 | RAG SEO | 新工具与新数据集，另开确认 |

Day7 选题 A 的验收（30 任务可跑、Evidence Coverage 可算、冲突/空结果全绿）更接近 **Phase 4–5**，不是本规格 Phase 1。两份文档同时有效时：

- 架构长期对齐选题 A + 本周规格全图
- **本周编码范围以规格 §11 为准**

---

## 8. 请用户确认的决策

请逐条回复同意或改口。未确认前不写应用代码。

### D1. Phase 1 持久化 stand-in（必须确认）

- **建议**：按 PostgreSQL 设计表结构；Phase 1 实现 `SqliteSessionPersistence` 作为 stand-in，单测用内存实现；`PostgresSessionPersistence` 接口保留、实现可后置。  
- **备选 A**：Phase 1 直接上 PostgreSQL（需本机或 docker-compose）。  
- **备选 B**：Phase 1 仅内存（无法满足“重启恢复”，不建议）。

### D2. Intent 默认实现

- **建议**：规则识别器为默认，保证无 key 可测；LLM Provider 只留抽象。  
- **备选**：Phase 1 必须接真实 LLM（需提供可用的 Provider 与密钥配置方式，且评测与 Demo 输出必须标明模型 id）。

### D3. Demo 入口

- **建议**：CLI 先行。  
- **备选**：Phase 1 同时交付 FastAPI。

### D4. 目录名

- **建议**：`demos/week3-agent-system-lab/`，符合本仓库“每周一个 demo 文件夹”。  
- **备选**：仓库根目录 `agent-system-lab/`（规格原文）。

### D5. 工具面

- **建议**：Phase 1 只复用三工具；风险/跟进/沟通缺数据就写 uncertainties。  
- **备选**：Phase 1 新增沟通、跟进 mock MCP（扩大范围，偏离“最小可运行”）。

### D6. 与 demo02 的依赖方式

- **建议**：Week 3 包 editable 依赖 `../02-crm-multi-tool-eval`，只读复用。  
- **备选**：把 mock 数据与 schema 复制进 Week 3（会造成两份金标，不建议）。

### D7. 是否接受“Phase 1 不接 Verifier 闸”

- **建议**：接受。报告带证据字段，但不因 Verifier 失败而 Replan。  
- **备选**：把 Day5 Verifier 提前进 Phase 1（超出规格 §11，接近选题 A）。

---

## 9. 确认后的完成定义

同时满足才算 Phase 1 完成：

- [ ] 用户已确认第 8 节决策  
- [ ] Demo CLI 能跑通 CUST-001 综合分析并产出带 record_ids 的报告  
- [ ] Session 能持久化并在进程重启后恢复（按 D1 的存储）  
- [ ] Trace 可导出  
- [ ] pytest ≥ 10 且在无 LLM key 条件下可运行（若 D2 选规则识别）  
- [ ] README 写明复用了 demo02、未实现 Planning Tree / 全量评测 / RAG SEO  
- [ ] 没有任何新的、未经跑测的基准百分比  
