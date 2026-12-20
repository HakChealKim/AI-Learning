# Day 7｜复盘、路线对齐与下周 Demo 选题

> 对照：计划 Day 7；专题 §7、§8、§9.5、参考资料阅读建议  
> 本周资产：`notes/day1`–`day6`，`demos/02`、`day4`、`day5`、`day6`  
> 原则：继续 mock / 沙箱；不连生产 CRM；本周不做真实 RL 训练。

---

## 1. 本周检查点总表（周末五条）

| # | 检查点 | 结果 | 依据 |
|---|--------|------|------|
| 1 | 概念：State/Action/Reward/Trajectory + CRM 例子 | 通过 | Day1：E017/T004 五元组；Action 含工具调用与 Final Answer |
| 2 | 指标：调用正确 / 任务成功 / 证据覆盖 | 通过 | Day2 矩阵 + Day6 三层报告 |
| 3 | 机制：异步 / 跨策略 / 任务优势归一化各防什么 | 通过 | Day3 笔记与检查点 |
| 4 | 产物：trace+reward、evidence verifier、基线对比表 | 通过 | Day4 / Day5 可运行；Day6 对比表齐 |
| 5 | 克制：未把生产 MCP 当 RL 环境 | 通过 | 全程 mock；Day6 写明轨迹先用于回归与未来 SFT |

---

## 2. CRM 四阶段回顾

| 阶段 | 专题要求 | 本周位置 |
|------|----------|----------|
| 一 可评测基线 | schema、固定任务、trace、选择/参数/成功率 | **主体已完成**（demo02 32 题；Day2 核对） |
| 二 多轮与恢复 | 超时/空结果/权限/参数错误；有限重试 | **部分完成**：E032 机制有，Recovery Rate **未进 suite** |
| 三 证据验证 | claim ↔ 工具 + record_ids；空结果/冲突 | **本周推进**：Day5 verifier；Day2 曾标 Evidence 半成品 |
| 四 轨迹积累 | 成功/失败入库、失败分类、先回归与 SFT | **起步**：Day4 JSONL；Day6 失败分类；未建正式数据集 |

---

## 3. 失败案例复盘（Day6）

**重要限定：** Day6 的 Prompt-only **不是真实 LLM**，而是本地 stand-in `prompt-only-local-v1`（无 API key）。Rules 侧是 `ReactivePolicy` + Day5 verifier。

任务切片（12）：E001 E008 E015 E016 E017 E022 E023 E026 E028 E029 E031 E032

| 指标 | Prompt-only | Rules+Verifier |
|------|-------------|----------------|
| Task Success | 41.7% | 100.0% |
| Tool Selection | 58.3% | 100.0% |
| Parameter Accuracy | 41.7% | 100.0% |
| Evidence Coverage | 90.3% | 100.0% |
| Avg Tool Calls | 1.58 | 1.58 |

Prompt-only 失败题：

| 题 | 现象 |
|----|------|
| E015 | 忽略窄日期窗，参数不对 |
| E016 | 该查 closed 商机却提前停 |
| E017 | 汇总题跳过 `opportunity.list`，证据覆盖 0.67 |
| E022 | 窄窗 + 漏商机，证据覆盖 0.67 |
| E023 | inactive 客户未短路 |
| E026 | 未按高净值门槛决定是否查商机 |
| E031 | 把反转日期改成默认窗，未按预期 `validation_error` |

失败分类（Day6 报告）：工具理解不足 7。单工具/简单故障题 E001、E008、E028、E029、E032 两侧都过。

能说明：无规则门控与证据闸时，组合/动态/参数/故障题更容易挂。  
不能说明：真实 LLM 的 Prompt-only 成绩；也不能把 Rules 100% 外推到生产或论文数。

---

## 4. 未完成项

来自 Day2 / Day6，数字不另造：

1. **Recovery Rate** 仍不是 suite 指标（`SuiteMetrics` / `aggregate` 无字段）；E032 只能手工看恢复。  
2. 故障包仍缺 **429 / 冲突 / 格式异常**；demo02 可恢复样本基本只有 E032。Day5 的 C001 是 Day5 层 overlay，不是 demo02 fault_pack。  
3. **Prompt-only 未接真实 LLM**；Day6 对比不能当成模型评测。  
4. 附带仍在 Day2 TODO：yaml `retry` 未接入 Runtime、重试不计 `average_tool_calls`、参数合法性未与金标比对分开。

---

## 5. §8 五条自检

| 条 | 分（1–5） | 一句话 |
|----|-----------|--------|
| 1 工具接口标准化 | 4 | 三工具 schema / 错误类型已统一，尚未覆盖 contacts 等扩展 MCP |
| 2 环境隔离 | 5 | 全程 mock，不连生产 CRM |
| 3 轨迹完整记录 | 4 | Day4 已有 §4.2 字段与 `policy_version`；重试次数未进 tool_calls |
| 4 独立验证器 | 4 | Day5 能绑 record_ids、拦无证据结论；demo02 原 verifier 仍偏工具级 |
| 5 任务分层评测 | 3 | 32 题覆盖单/多/动态/故障，但 429/冲突/格式与 Recovery 指标未齐 |

---

## 6. 下周选题卡

| 选项 | 内容 | 验收 | 选择 |
|------|------|------|------|
| **A（推荐）** | Evidence-aware CRM Analyst：多 MCP + Verifier + 指标报告 | 30 任务可跑；Evidence Coverage 可算；冲突/空结果用例全绿 | **推荐** |
| B | 轨迹数据集 v0：成功/失败轨迹入库 + 失败标签 taxonomy | JSONL schema 稳定；可喂未来 SFT | 可作 A 的附属产出，不单独立项 |
| C | 异常恢复策略对比：有限重试 vs 降级说明 | Recovery Rate 前后对比表 | 本周 Recovery 指标未落地，单独做 C 会缺尺子 |

选 A 的原因：Day5 已有 verifier 雏形，Day6 显示缺证据会在组合题上掉分；阶段三是本周主线。C 依赖尚未落地的 Recovery Rate。

### 不做

- 不做真实 RL / SFT 训练，不把生产 MCP 当训练环境  
- **不从零重做 30 任务评测**（复用 demo02 的 32 题与 mock MCP）  
- 不改生产 CRM、不接真实写操作  
- 不把 Day6 的 `prompt-only-local-v1` 说成真实模型成绩  
- 不在未补 Recovery 指标前宣称完成阶段二  

---

## 7. 下周 demo 的 Cursor 任务说明书（仿 §9.5）

> 请在 AI-Learning 仓库实现下周 demo：**Evidence-aware CRM Analyst**。  
> **复用**已有资产，不要从零实现 30 任务评测。
>
> 1. 复用 `demos/02-crm-multi-tool-eval` 的 mock MCP：`customer.get_profile`、`order.list`、`opportunity.list`，以及现有 32 题（可跑子集，但目标是 30 任务可跑）。  
> 2. 复用 Day4 trace 字段与 Day5 结构化输出：`conclusion` / `evidence[{claim,source_tool,record_ids}]` / `uncertainties` / `next_actions`。  
> 3. 把 Day5 Verifier 接到分析闭环：证据不足则打回或降置信，通过才出报告。  
> 4. 指标报告至少含 Task Success、Tool Selection、Parameter Accuracy、Evidence Coverage、Avg Tool Calls；能区分调用正确 / 任务完成 / 结论有证据。  
> 5. 冲突与空结果用例必须全绿：空订单 ≠ 查询失败；冲突显式披露并降置信（可复用 Day5 的 E008 / C001 思路）。  
> 6. 保留 Prompt-only vs Rules 回归入口；若仍无 LLM key，继续标明 stand-in，不得写成真实模型分。  
> 7. 提供 README、运行命令、样例报告路径。  
> 8. 所有数据 mock；不连生产 CRM。  
> 9. **不做**真实 RL 训练，不新建一套平行的 30 题评测框架。

---

## 8. 十分钟对外讲解提纲

1. **问题**（1 min）：单轮 FC ≠ 多轮工具 Agent；调用成功 ≠ 任务完成。  
2. **CRM 映射**（1 min）：E017 的 State/Action/Env/Reward/Trajectory。  
3. **评测缺口**（1.5 min）：Day2 七项指标；Recovery 缺度量；Evidence 从工具级走到 claim 级。  
4. **闭环图**（1.5 min）：Planner → 多 MCP → Evidence Store → Verifier → 报告。  
5. **动手产物**（2 min）：Day4 trace+reward；Day5 无 record_ids 则失败；空结果/冲突/越权。  
6. **基线**（1.5 min）：Day6 表；强调 Prompt-only 是 `prompt-only-local-v1`。  
7. **下周**（1 min）：选题 A；不做真实 RL；先验证再谈训练。

---

## 9. Day7 检查点

- [x] 能用一张图讲清 Planner → 多 MCP → Evidence Store → Verifier → 报告（§8 提纲第 4 步；架构见专题 §7.2）  
- [x] 下周 demo 有明确「不做」列表  
- [x] §8 五条已自检打分  
