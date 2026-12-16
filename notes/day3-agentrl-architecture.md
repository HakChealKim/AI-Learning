# Day 3｜AgentRL 架构三机制（工程动机向）

> 对照：专题 §3、§5.2；计划 Day 3  
> CRM 实例：`demos/02-crm-multi-tool-eval` mock MCP  
> 提醒：消融数字均为**论文报告值**，非本仓库可复现承诺。

---

## 1. 训练闭环（用 demo02 工具名改写）

AgentRL 把「多轮工具交互」拆成：调度任务 → 策略出动作 → 环境执行 → 观察回灌 →（结束则）奖励/轨迹 → 更新策略。

```mermaid
flowchart TD
    A[任务集 E001-E032 / CRM mock] --> B[任务调度与采样]
    B --> C[Agent Policy]
    C --> D{输出类型}
    D -->|Function Call| E[统一工具调用接口]
    D -->|Final Answer| H[任务结果评估 / Verifier]
    E --> F[Mock MCP 执行器]
    F --> F1[customer.get_profile]
    F --> F2[order.list]
    F --> F3[opportunity.list]
    F1 --> G[Observation / ToolResult]
    F2 --> G
    F3 --> G
    G --> C
    H --> I[Reward / Trajectory]
    I --> J[优势估计与策略更新]
    J --> C
```

模块对应（工程视角）：

| 模块 | CRM demo 类比 |
|------|----------------|
| Task Scheduler | 从 32 题 / fault_pack 抽训练样本 |
| Policy | ReactivePolicy 或日后 LLM | 
| 统一 FC API | `ToolCallSpec` + schema |
| Environment | `ToolRuntime` + mock MCP |
| Trajectory Collector | JSONL Trace / `selected_calls` |
| RL Trainer | （本周未落地；记接口） |

---

## 2. 三机制：解决什么问题 + CRM 类比

### 2.1 异步 Rollout-Training

**解决什么问题：** 同步训练会被慢环境拖死；采样与更新解耦后，慢工具不再卡住整条流水线。

**CRM 类比：** `order.list`（或真实订单 MCP）慢、`customer.get_profile` 快时，并行 rollout 多个客户任务；通信/日志类工具也可另池。每条轨迹必须记 **`policy_version`（与环境版本）**，否则异步会导致「策略版本不一致 / 轨迹陈旧」。

### 2.2 Cross-Policy Sampling

**解决什么问题：** 单一策略的行为分布太窄，训练信号同质化。

**CRM 类比：** 「擅长选对 `customer.get_profile` / `order.list`」的轨迹，与「擅长 dynamic 多步（inactive 短路、高净值门槛）」的轨迹都可进训练集——但须**经环境验证**，并正确记录奖励与策略归属。

**不是**多模型投票，也不是任意模型轨迹直接能训。

### 2.3 Task Advantage Normalization

**解决什么问题：** 多任务奖励尺度/难度不同，简单题的大优势会主导梯度。

**CRM 类比：** 单工具查档（E001）与三工具汇总（E017）或冲突/故障分析混训时，在**任务维度**归一化优势，避免「只会查 profile」的简单成功淹没难任务信号。

---

## 3. 监控清单（专题 §3.4）

训练时至少盯：

1. 各任务采样比例  
2. 各任务成功率  
3. 优势均值与方差  
4. 每类任务对梯度的贡献  
5. 是否遗忘某类任务（如 failure / dynamic）

对接 demo02：可按 `single/dual/triple/dynamic/failure` 切片看成功率与采样比，避免只刷 happy path。

---

## 4. 消融（§5.2，论文报告值）

14B 设置下论文报告：

| 设置 | 平均表现（论文报告值） |
|------|------------------------:|
| 完整 AgentRL | 65.0% |
| 去掉 Cross-Policy Sampling | 60.7%（约 −4.3pp） |
| 去掉 Task Advantage Normalization | 59.4%（约 −5.6pp） |

以上为**论文报告值，非本 CRM 环境可复现承诺**；复现需看置信区间、种子与任务分布。

---

## 5. Day 3 检查点

- [x] 异步采样会带来策略版本不一致 / 轨迹陈旧，故每条轨迹要记 `policy_version`（及环境版本）。  
- [x] 跨策略采样 ≠ 多模型投票；轨迹须环境验证且归属清晰。  
- [x] 消融 −4.3pp / −5.6pp 等数字已标为「论文报告值，非你环境可复现承诺」。

---

## 6. 与本周前后衔接

- Day1：CRM 五元组 / 完整调用链  
- Day2：指标缺口（Recovery 度量、Evidence 半成品）  
- **Day3：理解为何要异步、跨策略、任务归一化**  
- Day4：轨迹 schema + 可拆分 reward（动手）
