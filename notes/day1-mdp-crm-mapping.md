# Day 1｜CRM 任务的 MDP 映射（AgentRL 概念对齐）

> 对照：`本周_AI系统工程专题_AgentRL.md` §1、§1.1、§4.1  
> 实例来源：`demos/01-crm-agent-ahe` 任务 **T004**（汇总客户资料、订单和商机）  
> 轨迹佐证：`demos/02-crm-multi-tool-eval` baseline 中等价三工具任务 **E017**（`TRACE-17A363F1`）

---

## 0. 先分清两件事

| | 单轮 Function Calling | 多轮工具型 Agent（AgentRL 关心的） |
|--|--|--|
| 目标 | 生成一次合法工具调用 | 在多轮里持续规划、处理异常、验证后收束 |
| 成功定义 | 调用格式对 / 工具返回了 | **业务任务完成**，且结论有证据 |
| 例子 | 「调一次 `order.list`」 | T004：先档案 → 再订单 → 再商机 → 汇总报告 |

专题 §1 的闭环：理解目标 → 选工具 → 填参数 → 看观察 → 决定下一步 → 必要时再调 → **有证据地结束**。

---

## 1. 完整任务五元组：T004 / E017

**用户目标（自然语言）**：分析客户 `CUST-001` 的基本资料、近期采购（订单）与在售商机，给出可核对的汇总。

**实际工具序列（来自 E017 baseline 轨迹）**：

1. `customer.get_profile` `{ "customer_id": "CUST-001" }`  
2. `order.list` `{ "customer_id": "CUST-001", "start_date": "2026-09-01", "end_date": "2026-12-01" }`  
3. `opportunity.list` `{ "customer_id": "CUST-001", "status": "open" }`  
4. **Final Answer**（结束动作）：`intent=summary; customer=CUST-001 status=active; orders=2 amount=16500.0; opps=1`

证据绑定（Verifier）：

- `profile_facts` ← `customer.get_profile`（`EVD-5c867b4e`）
- `order_facts` ← `order.list`（`EVD-03f13b68`）
- `opportunity_facts` ← `opportunity.list`（`EVD-7b4743a0`）

### 1.1 映射表

| 字段 | CRM 实例（T004 / E017） |
|------|-------------------------|
| **State** | 用户目标「汇总 CUST-001」；对话/执行史（已完成哪些工具）；工具 schema（`customer.get_profile` / `order.list` / `opportunity.list`）；已拿到的 observation（如 profile.status=`active`、orders total amount=`16500`、open opps=`1`）；约束（日期窗、`status=open`、max_steps） |
| **Action** | ① 工具调用：`customer.get_profile` / `order.list` / `opportunity.list`（含参数）；② **Final Answer / 结束动作**：输出结构化汇总并停止。二者都必须算作动作空间（§1.1） |
| **Environment** | mock MCP 执行器（`ToolRuntime`）：校验 schema →（可选）故障注入 → 执行假 CRM 数据 → 返回 `status/data/error` + Trace / evidence_id。不是「模型自己编客户」 |
| **Reward**（教学定义） | 任务是否业务完成（三块事实齐 + 汇总正确）；参数是否合法；证据是否覆盖关键结论（订单总额、商机状态）；是否超轮/无效调用；是否在权限/校验失败时正确停止而非瞎编 |
| **Trajectory** | 从请求到报告的完整链：`TASK_START` → 选工具 → `TOOL_CALL`/`TOOL_RESULT`（含 attempt）→ … → `VERIFY` → `TASK_END` / Final Answer。本例 3 步工具 + 1 次结束；`trace_id=TRACE-17A363F1` |

### 1.2 逐步展开（真实调用链）

| turn | State 摘要 | Action | Observation（环境） |
|------|------------|--------|---------------------|
| 0 | 目标=summary，无观察 | `customer.get_profile(CUST-001)` | success：Example Company，status=`active`，evidence |
| 1 | 已有档案，缺订单/商机 | `order.list(CUST-001, 2026-09-01..2026-12-01)` | success：2 单，amount=16500，evidence |
| 2 | 已有档案+订单 | `opportunity.list(CUST-001, open)` | success：1 个 open 商机，evidence |
| 3 | 三块事实齐全 | **Final Answer** | 汇总文案；Verifier：order_total_ok / opportunity_status_ok |

口诀：**调用成功 ≠ 任务完成**——只有走到 Final Answer 且证据覆盖关键结论，才算业务完成。

---

## 2. 为何 Prompt-only 不够（3 条）

对照专题 Baseline（Prompt-only）与失败形态（异常处理、验证、信用分配）：

1. **异常处理靠不住**  
   Prompt 可以说「超时要重试、权限错误要停」，但模型仍可能对 `validation_error` / `permission_error` 盲目再调，或吞掉错误继续编结论。CRM demo 里这些行为要靠 Runtime 重试策略 + 评测金标（如 T005/T006/T009、E028–E031）约束，而不是只靠提示词。

2. **缺少可强制执行的验证**  
   Prompt-only 很难保证「订单总额 / 商机状态」等结论绑定到具体工具结果。没有 Evidence Mapping，就会出现「调用成功、话说得很满、但无 evidence_id」——这正是 §1 强调的「判断任务是否真正完成」。Verifier（`profile_facts←customer.get_profile` 等）把验证从文案变成可测检查。

3. **信用分配（credit assignment）几乎做不到**  
   多轮任务里，哪一步选错工具、哪一步参数错、哪一步过早 Final Answer，Prompt 无法给出逐步信号。RL/评测需要完整轨迹上的分项反馈（工具选择、参数、证据、成本）。若训练数据只留最终答案，就无法把「第三步不该调 opportunity」这类错误归因回去（见下节 §4.1）。

---

## 3. 训练数据必须保留完整调用链（§4.1）

专题 §4.1：工具调用是可学习动作；工具结果进入下一轮上下文；**训练数据应保留完整调用链，而不是只保留最终答案。**

对 CRM 的含义：

| 只留最终答案 | 保留完整调用链 |
|--------------|----------------|
| 「CUST-001 活跃，订单 16500，1 个 open 商机」 | 每一步的 tool 名、参数、observation、evidence_id、是否 retry、termination_reason |
| 无法区分「蒙对」与「查对」 | 可学：先 profile 再 orders；inactive 可短路；高净值门槛等策略 |
| 无法惩罚无效/越权调用 | 可对错误 action 单独打标、打分 |
| 无法做多任务/跨策略采样 | 轨迹是可复用的 rollout 样本 |

最低应落盘（与日后 Day4 schema 对齐）：

`trace_id, task_id, turn_index, action(tool|final), tool_name, arguments(脱敏), observation, evidence_id?, reward?, termination_reason`

本仓库已有雏形：01 的 JSONL Trace；02 baseline 的 `selected_calls` + `evidence_map` + `trace_id`。AgentRL 训练前准备 = 把这些字段规范化、可奖励、可回放。

---

## 4. Day 1 检查点自检

- [x] 能区分「工具调用成功」与「业务任务完成」（T004 要三工具 + 有证据汇总）。  
- [x] Action 同时包含工具调用与 Final Answer。  
- [x] 写明：训练数据保留完整调用链，不只最终答案（§4.1）。

---

## 5. 参考路径

- 专题：`uploads/本周_AI系统工程专题_AgentRL.md` §1 / §1.1 / §4.1  
- 计划：`plans/agentrl-study.plan.md` Day 1  
- 代码：`demos/01-crm-agent-ahe`（T004）、`demos/02-crm-multi-tool-eval`（E017 baseline）  
- 论文设定浏览：arXiv:2510.04206（问题设定即可）
