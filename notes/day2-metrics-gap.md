# Day 2｜评测指标缺口与 AgentBench FC 对照

> demo：`demos/02-crm-multi-tool-eval`  
> 数据集：`2026-03-14.agentbench.v1`（32 题）  
> 命令：`python3 -m crm_eval.evaluation.runner --name baseline`  
> 提醒：论文成功率 ≠ CRM 自定义指标，分开统计。

---

## 1. Baseline 结果（已完成）

| 项 | 值 |
|----|-----|
| dataset | `2026-03-14.agentbench.v1` |
| total_tasks | 32 |
| tool_selection_accuracy | 100% |
| parameter_accuracy | 100% |
| task_success_rate | 100% |
| evidence_coverage | 100% |
| average_tool_calls | 1.875 |
| average_latency_ms | 0.0 |
| failed_tasks | `[]` |

产物：`artifacts/evaluations/baseline.json`、`artifacts/reports/baseline_EXPERIMENT_REPORT.md`。

---

## 2. 指标覆盖矩阵（已完成核对）

| 指标 | 已有？ | 今日结论 |
|------|--------|----------|
| Task Success Rate | ✅ | `metrics.task_success_rate=1.0`；定义含选工具/参数/期望 outcome+verifier，不只是无异常结束 |
| Tool Selection Accuracy | ✅ | `tool_selection_accuracy=1.0` |
| Parameter Accuracy | ✅ | `parameter_accuracy=1.0`；已核 E015/016/017/022/E031（见 §5）；**不校验业务合法性** |
| Evidence Coverage | 半有 | 有字段且=1.0，但是 `evidence_ids/成功工具数`；E031 verify 空通过是具体线索（见 §5）→ Day5 加深 |
| Tool Calls / Task | 半有 | 有 `average_tool_calls=1.875`；有分布观察（见下）；无无效调用率指标 |
| Latency | 半有 | 有 `average_latency_ms=0.0`（本地 mock）；无按类别汇总 |
| Recovery Rate | ❌ | `baseline.json` 的 `metrics` **无** `recovery_rate`（`"recovery_rate" in m` → False）；`metrics.py` 的 `SuiteMetrics` / `aggregate` 也无 recovery 字段 → **缺口** |

### metrics key 清单

`baseline.json → metrics` 仅有：

`average_latency_ms` · `average_tool_calls` · `evidence_coverage` · `failed_tasks` · `parameter_accuracy` · `passed_tasks` · `task_success_rate` · `tool_selection_accuracy` · `total_tasks`

缺口位置：`src/crm_eval/evaluation/metrics.py` 的 `SuiteMetrics` 与 `aggregate`。

---

## 3. Tool Calls / Task 分布（已完成）

| 极值 | 题号 | 类别 |
|------|------|------|
| 最多 3 步 | E027、E025、E024 | dynamic |
| 最多 3 步 | E022、E021 | triple |
| 最少 1 步 | E001 等 | single |

步数随类别递增，与平均值 ≈1.88 吻合。

---

## 4. 解读（已完成）

- 全部 100% 只说明 **happy path / 规则策略** 通过，不能当成 LLM 能力。  
- 本 baseline 路径下故障注入未体现在「失败重试统计」里：无 Recovery Rate；E032 类恢复藏在 Runtime 重试，suite 指标看不出。  
- `latency=0.0ms`：工具是本地 mock，无真实 IO。  
- 注入 429 / 超时后，步数可能超过 3；此时 **Tool Calls/Task** 与 **Recovery Rate** 才有区分度。

---

## 5. 实验：参数检查与 E031（已完成）

### 5.1 四题参数对齐

E015 / E016 / E017 / E022：实际调用与 gold **完全一致**，`param_ok=True`。

### 5.2 E031：故意的预期失败

- 类别：`failure`；描述：Inverted date range。  
- Agent 传入：`start_date=2026-12-01`，`end_date=2026-09-01`。  
- 工具返回：`validation_error`（`start_date must not be later than end_date`）。  
- 数据集（`src/crm_eval/evaluation/dataset.py` 约第 113 行）：`expect_success=False`、`expect_error_type="validation_error"`、`success_on_expected_failure=True`。  

因此：正确触发校验错误即判**评测通过**。这解释了 baseline `task_success_rate=100%`，但 E031 的 `outcome` 仍为 `failed`（业务执行失败 ≠ 评测失败）。

### 5.3 结论一：Parameter Accuracy 的边界

Parameter Accuracy 只比实际参数与 gold 的 `required_args` 是否一致，**不校验参数业务合法性**。  
E031 的 gold 本身就是非法日期，故仍可 `param_ok=True`。  
→ 后续需补**参数合法性检查**（与「对上金标」分开记账）。

### 5.4 结论二：与 Recovery Rate 的关系

`artifacts/traces/TRACE-*.jsonl` 中，E031 只有 `attempt=1`：遇到 `validation_error` 后**没有**修正日期再试，直接 `task_end` 失败。  
这正是 Recovery Rate 要衡量的行为；trace 已有 `attempt` 字段，可用于后续统计。

### 5.5 Trace 观察：事件状态与「空通过」

同一次调用里：

- `tool_call` 事件 `status=success`  
- 紧接着 `validation` 事件 `status=failed`  

事件状态矛盾 → 统计工具失败率应以 **`validation`（及失败的 `tool_result`）为准**，不要只看 `tool_call`。

另：没有拿到订单数据时，`verify` 里 `order_total_ok`、`opportunity_status_ok` 仍为 `true`，`unsupported_claims` 为空 → **空通过**。  
这是 Evidence Coverage「只做一半」的具体例子（期望未设时检查默认放行）。

---

## 6. 待补（TODO）

- [ ] Evidence Coverage：已有线索（§5.5 空通过 / 事件状态）；仍需加深「结论↔证据」与 Day5  
- [ ] 故障：429、冲突、格式异常三类未覆盖  
- [ ] 与 AgentBench FC 五环境对照表  
- [x] 人工抽 5 题核参数（E015/E016/E017/E022/E031，见 §5）  
- [ ] 在 `SuiteMetrics`/`aggregate` 补 Recovery Rate（或 Day5 一并做）；可基于 trace `attempt`  
- [ ] 补参数合法性检查（与 Parameter Accuracy 金标比对分开）

## 7. 检查点

- [x] 七项指标已对照 `baseline.json` + `metrics.py` 标出有/无  
- [x] 人工核参（含 E031 预期失败）  
- [ ] Evidence / Recovery：Recovery 明确缺失；Evidence 半有 + §5.5 线索 → Day5 补  
- [ ] 两个「业务成功但证据不足」风险场景  
- [x] 写明：论文指标与 CRM 指标分开统计
