# CRM 多 MCP 客户分析 Agent：AHE 闭环工程练习

> 目标：参考 Agentic Harness Engineering（AHE）的思路，为现有 CRM
> 客户分析 Agent 实现一个最小可运行的"执行 → 观测 → 诊断 → 改进 →
> 回归验证"闭环。
>
> 本练习面向 Cursor 辅助开发。建议先实现最小版本，再逐步接入真实 CRM MCP
> 服务。

------------------------------------------------------------------------

## 1. 项目目标

实现一个可测试的客户分析 Agent。Agent 接收客户分析任务，按需调用以下三个
MCP 工具：

1.  `customer.get_profile`：获取客户基本资料。
2.  `order.list`：获取客户订单。
3.  `opportunity.list`：获取客户商机。

系统需要支持两类故障注入：

-   **临时超时**：`order.list` 第一次调用超时，允许有限次数重试。
-   **参数格式错误**：`order.list` 收到不符合 Schema
    的日期参数，应进行参数校验并返回明确错误，不得对确定性参数错误进行无意义重试。

最终需要通过统一 Trace 记录每次执行，并根据失败证据生成诊断报告。修改
Middleware 或工具 Schema
后，使用固定测试集重新评测，确认修复有效且没有引入回归。

## 2. 本次练习范围

### 必须实现（MVP）

-   [ ] 定义三个 MCP 工具的接口和输入输出 Schema。
-   [ ] 实现一个最小客户分析 Agent 或模拟 Agent。
-   [ ] 实现统一 Trace 数据结构。
-   [ ] 实现超时故障注入。
-   [ ] 实现参数格式错误故障注入。
-   [ ] 实现错误分类（至少区分
    timeout、validation_error、permission_error、not_found、unknown）。
-   [ ] 实现有上限的重试策略。
-   [ ] 实现失败诊断报告（Failure Evidence、Root Cause、Targeted
    Fix、Predicted Impact）。
-   [ ] 实现固定测试集和回归测试。
-   [ ] 输出测试前后指标对比。

### 暂不要求

-   不要求一开始连接生产 CRM。
-   不要求自动修改生产 Prompt、工具代码或 Middleware。
-   不要求引入复杂 Multi-Agent 框架。
-   不要求训练或微调模型。
-   不允许 Agent 修改测试用例来提高通过率。

## 3. 建议架构

``` mermaid
flowchart TD
    A[Customer Analysis Task] --> B[Agent Planner]
    B --> C[Tool Selector]
    C --> D[MCP Tool Adapter]
    D --> E[Fault Injection Layer]
    E --> F[Tool Execution]
    F --> G[Trace Collector]
    G --> H[Result Validator]
    H --> I{Task Complete?}
    I -->|Yes| J[Final Analysis]
    I -->|No| K[Failure Analyzer]
    K --> L[Improvement Proposal]
    L --> M[Human Review]
    M --> N[Update Middleware or Schema]
    N --> O[Regression Evaluation]
    O --> P{No Regression?}
    P -->|Yes| Q[Keep Version]
    P -->|No| R[Rollback]
```

建议将 Agent 执行层与优化评测层分离：

-   **执行层**：负责理解任务、选择工具、调用 MCP、整理结果。
-   **观测层**：记录工具调用、参数摘要、耗时、错误、证据和最终状态。
-   **优化层**：分析失败，生成改进建议。
-   **评测层**：使用固定测试集验证修复效果。

## 4. 推荐目录结构

可以按现有项目技术栈调整。以下结构适合先独立实现一个 Python MVP：

``` text
crm-agent-ahe-lab/
├── README.md
├── pyproject.toml
├── .env.example
├── config/
│   ├── agent.yaml
│   └── retry.yaml
├── src/
│   └── crm_agent/
│       ├── __init__.py
│       ├── agent.py
│       ├── planner.py
│       ├── tool_selector.py
│       ├── schemas.py
│       ├── tools/
│       │   ├── customer.py
│       │   ├── order.py
│       │   └── opportunity.py
│       ├── middleware/
│       │   ├── retry.py
│       │   ├── validation.py
│       │   └── fault_injection.py
│       ├── observability/
│       │   ├── trace.py
│       │   └── trace_store.py
│       └── evaluation/
│           ├── dataset.py
│           ├── evaluator.py
│           ├── failure_analyzer.py
│           └── report.py
├── tests/
│   ├── test_tool_schema.py
│   ├── test_retry.py
│   ├── test_fault_injection.py
│   ├── test_trace.py
│   └── test_regression.py
└── artifacts/
    ├── traces/
    ├── reports/
    └── evaluations/
```

## 5. 工具接口定义

先定义稳定的输入输出契约。接入真实 MCP 时，将模拟实现替换为 MCP Client
Adapter，尽量保持 Agent 和评测层不变。

### 5.1 `customer.get_profile`

输入：

``` json
{
  "customer_id": "CUST-001"
}
```

输出示例：

``` json
{
  "customer_id": "CUST-001",
  "customer_name": "Example Company",
  "industry": "Manufacturing",
  "country": "Japan",
  "status": "active"
}
```

### 5.2 `order.list`

输入：

``` json
{
  "customer_id": "CUST-001",
  "start_date": "2026-09-01",
  "end_date": "2026-12-01"
}
```

输出示例：

``` json
{
  "items": [
    {
      "order_id": "ORD-1001",
      "amount": 12000,
      "currency": "USD",
      "status": "completed",
      "created_at": "2026-10-15"
    }
  ],
  "total": 1
}
```

日期使用 ISO 8601 的 `YYYY-MM-DD` 格式。开始日期不得晚于结束日期。

### 5.3 `opportunity.list`

输入：

``` json
{
  "customer_id": "CUST-001",
  "status": "open"
}
```

输出示例：

``` json
{
  "items": [
    {
      "opportunity_id": "OPP-1001",
      "name": "Annual Supply Contract",
      "amount": 50000,
      "currency": "USD",
      "stage": "proposal"
    }
  ],
  "total": 1
}
```

以上数据均为本地测试假数据，不代表真实客户信息。

## 6. 统一 Trace 设计

每次工具调用必须生成一条 Trace Event。建议至少包含：

  字段              类型          说明
  ----------------- ------------- ----------------------------------------------
  `trace_id`        string        一次 Agent 执行的 Trace ID
  `task_id`         string        测试任务 ID
  `session_id`      string        会话 ID
  `step`            integer       当前执行步骤
  `event_type`      string        tool_call、tool_result、retry、validation 等
  `tool_name`       string        MCP 工具名称
  `args_summary`    object        脱敏后的参数摘要
  `status`          string        success、failed、retrying
  `error_type`      string/null   标准错误类型
  `error_message`   string/null   脱敏错误信息
  `latency_ms`      integer       执行耗时
  `attempt`         integer       当前尝试次数
  `evidence_id`     string/null   结果证据 ID
  `timestamp`       string        ISO 8601 时间

示例：

``` json
{
  "trace_id": "TRACE-0001",
  "task_id": "TASK-ORDER-001",
  "session_id": "SESSION-001",
  "step": 2,
  "event_type": "tool_result",
  "tool_name": "order.list",
  "args_summary": {
    "customer_id": "CUST-001",
    "start_date": "2026-09-01",
    "end_date": "2026-12-01"
  },
  "status": "failed",
  "error_type": "timeout",
  "error_message": "Tool execution timed out",
  "latency_ms": 3000,
  "attempt": 1,
  "evidence_id": null,
  "timestamp": "2026-12-07T10:00:00Z"
}
```

要求：

1.  参数和返回值中的个人信息、客户隐私及凭证必须脱敏。
2.  Trace 应能按 `trace_id`、`task_id`、`session_id` 查询。
3.  一次重试必须产生独立事件，不能覆盖第一次失败。
4.  记录最终状态以及每个工具调用的状态。
5.  不要把完整敏感 MCP 响应无条件写入日志。

## 7. 故障注入设计

通过配置控制故障注入，确保测试可重复。

### 场景 A：临时超时

配置示例：

``` yaml
fault_injection:
  enabled: true
  scenarios:
    - id: order_timeout_once
      tool_name: order.list
      error_type: timeout
      fail_first_n_attempts: 1
```

预期行为：

1.  第一次调用 `order.list` 超时。
2.  Middleware 判断这是可重试错误。
3.  按重试策略再次调用。
4.  第二次调用成功。
5.  Trace 保留第一次失败和第二次成功。
6.  Agent 使用成功返回的数据继续分析。

### 场景 B：参数格式错误

配置示例：

``` yaml
fault_injection:
  enabled: true
  scenarios:
    - id: order_invalid_date
      tool_name: order.list
      error_type: validation_error
      invalid_field: start_date
```

预期行为：

1.  Agent 或调用层传入非法日期。
2.  Schema 校验发现错误。
3.  返回明确的字段级错误。
4.  不执行网络调用。
5.  不对确定性参数错误进行盲目重试。
6.  如果可以安全修正参数，则修正后重新校验；否则向上层报告需要补充或修正的信息。

## 8. 错误分类与恢复策略

  错误类型             是否默认重试   处理方式
  -------------------- -------------- ------------------------------
  `timeout`            是             有上限的指数退避
  `connection_error`   是             有上限的指数退避
  `rate_limit`         视情况         遵循 Retry-After，设置上限
  `validation_error`   否             修正参数后重新校验
  `permission_error`   否             停止并报告权限问题
  `not_found`          否             检查资源 ID 或报告数据不存在
  `unknown`            默认否         记录证据，交由诊断逻辑分析

建议初始重试配置：

``` yaml
retry:
  max_retries: 2
  initial_delay_ms: 300
  max_delay_ms: 2000
  exponential_backoff: true
  retryable_errors:
    - timeout
    - connection_error
```

必须考虑：

-   重试次数上限；
-   总执行时间预算；
-   幂等性；
-   速率限制；
-   是否可能重复创建或修改业务数据。

本练习以只读查询工具为主。若以后加入写操作，必须先设计幂等键和重复提交保护。

## 9. 固定评测数据集

先准备至少 10 条固定测试任务。以下是建议的起始集合：

  Task ID   任务                       故障条件               预期结果
  --------- -------------------------- ---------------------- ----------------------
  T001      查询客户基本资料           无                     成功
  T002      查询客户订单               无                     成功
  T003      查询客户商机               无                     成功
  T004      汇总客户资料、订单和商机   无                     成功
  T005      查询订单                   第一次超时             重试后成功
  T006      查询订单                   日期格式错误           校验失败，不盲目重试
  T007      查询订单                   开始日期晚于结束日期   校验失败
  T008      查询不存在的客户           无                     明确报告不存在
  T009      查询订单                   权限不足               停止，不重试
  T010      综合客户分析               一个工具超时           恢复后完成或明确降级

测试数据必须固定并版本化。每次改动使用相同数据、相同故障注入配置和相同评测标准。

## 10. 失败诊断报告格式

每轮评测后，生成结构化报告：

``` yaml
task_id: T005
outcome: failed

failure_evidence:
  - trace_id: TRACE-0005
    step: 2
    tool: order.list
    error_type: timeout

root_cause:
  category: middleware
  description: "当前重试策略未覆盖 timeout"

targeted_fix:
  component: middleware/retry.py
  change: "将 timeout 加入可重试错误类型"

predicted_impact:
  expected_to_improve:
    - T005
  regression_risks:
    - "调用耗时可能增加"
    - "重试可能增加服务端请求量"

verification:
  status: pending
  regression_test_required: true
```

诊断必须引用 Trace 证据。不能仅凭模型猜测根因。

## 11. 评测指标

至少统计以下指标：

  ----------------------------------------------------------------------------
  指标                    计算方式                     目的
  ----------------------- ---------------------------- -----------------------
  Task Pass Rate          通过任务数 / 总任务数        任务完成能力

  Tool Success Rate       成功工具调用 / 工具调用总数  工具可靠性

  Retry Recovery Rate     重试后成功数 / 可重试失败数  恢复能力

  Invalid Retry Rate      对不可重试错误的重试次数 /   重试策略质量
                          不可重试失败数               

  Average Latency         总耗时 / 任务数              执行效率

  Regression Count        修改后由通过变失败的任务数   改动风险

  Evidence Coverage       有有效证据支持的事实数 /     结果可追溯性
                          应提供证据的事实数           
  ----------------------------------------------------------------------------

不要只看 Task Pass
Rate。重试成功率提高的同时，也可能导致调用次数、延迟和成本显著上升。

## 12. 回归验证与版本管理

每次修改按以下流程执行：

1.  保存当前 Harness 版本。
2.  运行固定评测集，保存 Baseline。
3.  根据失败报告提出一个小范围修改。
4.  记录修改文件、原因和预期影响。
5.  再次运行完全相同的评测集。
6.  比较任务通过率、工具成功率、延迟和回归数。
7.  如果出现不可接受的回归，回滚修改。
8.  保存新版本及其评测报告。

建议每次只修改一个主要变量。例如，先改 Retry Middleware，不要同时修改
Planner、System Prompt 和工具 Schema，否则难以判断提升来自哪里。

## 13. 验收标准

### MVP 验收

-   [ ] 10 条固定任务可以自动运行。
-   [ ] 每次工具调用都有 Trace。
-   [ ] 超时故障可以稳定复现。
-   [ ] 临时超时可以按配置重试。
-   [ ] 参数格式错误不会触发无意义重试。
-   [ ] 权限错误不会触发重试。
-   [ ] 能生成结构化失败诊断报告。
-   [ ] 能输出修改前后的评测对比。
-   [ ] 能发现至少一种回归。
-   [ ] 能执行回滚。

### 进阶验收

-   [ ] 使用真实 MCP Client 替换模拟工具。
-   [ ] Trace 可写入 PostgreSQL。
-   [ ] 支持按 session 查询完整执行轨迹。
-   [ ] 支持多个 Agent 版本并行评测。
-   [ ] 支持 LLM 自动生成改进提案，但必须人工审批。
-   [ ] 支持独立 Holdout 测试集，避免对固定测试集过拟合。
-   [ ] 支持成本、Token、延迟和成功率的综合对比。

## 14. 给 Cursor 的实施指令

将本 Markdown 文件放入项目根目录，然后把下面的任务交给 Cursor：

> 请先阅读
> `CRM-Agent-AHE-Exercise.md`，检查当前项目技术栈、目录结构和已有 MCP
> 接入方式。
>
> 不要一次性重构整个项目。请分阶段实现：
>
> **阶段一：项目分析** - 输出当前项目结构和可复用模块。 -
> 确认语言、框架、MCP Client、测试框架和持久化方式。 -
> 给出本练习与现有代码的映射方案。 - 暂时不要修改代码。
>
> **阶段二：最小闭环** - 实现三个只读模拟工具。 - 实现统一 Trace
> 数据结构和存储接口。 - 实现超时、参数格式错误两类故障注入。 -
> 实现错误分类和有上限的重试 Middleware。 - 实现 10 条固定测试任务。
>
> **阶段三：评测与诊断** - 实现 Baseline 评测。 - 实现失败诊断报告。 -
> 实现修改前后指标对比和回归检测。 - 增加自动化测试。
>
> **阶段四：接入现有 MCP** - 保持 Agent 与工具 Adapter 解耦。 -
> 将模拟工具替换为真实 MCP Client。 -
> 不得绕过现有认证、租户隔离和权限控制。 -
> 不得将客户敏感信息写入普通日志。
>
> 每个阶段完成后先运行测试、汇报结果，再进入下一阶段。遇到缺失信息先提出问题，不要自行假设生产接口和权限规则。
>
> 最终交付：可运行代码、测试用例、Trace 样例、Baseline
> 报告、优化后报告和 README。

## 15. 本次练习需要回答的问题

完成 MVP 后，回答以下问题：

1.  Agent 的失败主要来自模型规划、工具选择、工具执行，还是结果验证？
2.  对超时进行重试后，成功率提升了多少？平均延迟增加了多少？
3.  为什么参数错误不应该和超时使用同一种 Retry 策略？
4.  如果三个 MCP 中有一个不可用，Agent
    应该失败、部分完成，还是降级输出？判断依据是什么？
5.  怎样确保 Agent 不会把工具返回的缺失字段编造成客户事实？
6.  怎样避免 Harness 优化只针对这 10 条测试任务过拟合？

------------------------------------------------------------------------

## 最终目标

本练习不是为了做一个复杂的 Multi-Agent Demo，而是建立一套可持续演进的
Agent 工程基础设施：

**统一 Trace → 失败分类 → 根因分析 → 定向修改 → 自动回归 → 版本管理。**

先把这个闭环跑通，再逐步扩展到 Planning、Tool Selection、Context
Management、Memory 和 Evidence Verification。
