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
| Parameter Accuracy | ✅ | `parameter_accuracy=1.0`；人工核参 TODO |
| Evidence Coverage | 半有 | 有字段且=1.0，但是 `evidence_ids/成功工具数`；关键结论是否有源 → **TODO / Day5** |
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

## 5. 待补（TODO）

- [ ] Evidence Coverage：只做了一半核对（实验 3 / 加深「结论↔证据」）  
- [ ] 故障：429、冲突、格式异常三类未覆盖  
- [ ] 与 AgentBench FC 五环境对照表  
- [ ] 人工抽 5 题核参数（建议 E015/E016/E017/E022/E031）  
- [ ] 在 `SuiteMetrics`/`aggregate` 补 Recovery Rate（或 Day5 一并做）

## 6. 检查点

- [x] 七项指标已对照 `baseline.json` + `metrics.py` 标出有/无  
- [ ] Evidence / Recovery：Recovery 明确缺失；Evidence 半有 → Day5 补  
- [ ] 两个「业务成功但证据不足」风险场景  
- [x] 写明：论文指标与 CRM 指标分开统计
