# Day 2｜评测指标缺口与 AgentBench FC 对照

> demo：`demos/02-crm-multi-tool-eval`  
> 数据集：`2026-03-14.agentbench.v1`（32 题）  
> 命令：`python3 -m crm_eval.evaluation.runner --name baseline`  
> 提醒：**论文成功率 ≠ CRM 自定义指标，分开统计。**  
> 状态：实验 6 终稿（保留实验 1–5 结论并补齐模板缺口）

---

## 1. Baseline 结果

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

解读：全部 100% 只说明 **happy path / 规则策略** 通过，不能当成 LLM 能力；`latency=0` 因本地 mock。

---

## 2. 数据集分布

| 类别 | 题数 |
|------|------|
| single | 8 |
| dual | 8 |
| triple | 6 |
| dynamic | 5 |
| failure | 5 |
| **合计** | **32** |

### dynamic（5）

| 题号 | 描述 |
|------|------|
| E023 | Skip pipeline when inactive |
| E024 | Active pipeline CUST-001 |
| E025 | High-value gate pass CUST-001 |
| E026 | High-value gate block CUST-002 |
| E027 | Active pipeline CUST-002 |

### failure（5）

| 题号 | 描述 |
|------|------|
| E028 | Missing customer |
| E029 | Order permission denied |
| E030 | Order invalid date injection |
| E031 | Inverted date range |
| E032 | Timeout once then recover |

---

## 3. 指标覆盖矩阵

| 指标 | 已有？ | 今日结论 |
|------|--------|----------|
| Task Success Rate | ✅ | `task_success_rate=1.0`；含选工具/参数/期望 outcome+verifier，不只是无异常结束 |
| Tool Selection Accuracy | ✅ | `tool_selection_accuracy=1.0` |
| Parameter Accuracy | ✅ | 已核 E015/016/017/022/031；只比对 gold，不校验业务合法性 |
| Evidence Coverage | 半有 | E001 未调也放行 + E017 仅工具级 map（无 order_id/结论句）→ Day5 |
| Tool Calls / Task | 半有 | 均值 1.875；峰值 3（dynamic/triple）；**重试不计**入 selected_calls |
| Latency | 半有 | `average_latency_ms=0.0`（mock）；无按类别汇总 |
| Recovery Rate | ❌ | E032 可手工观察恢复，缺 suite 指标；补 429/冲突/格式 |

### metrics key 清单

`baseline.json → metrics` 仅有：

`average_latency_ms` · `average_tool_calls` · `evidence_coverage` · `failed_tasks` · `parameter_accuracy` · `passed_tasks` · `task_success_rate` · `tool_selection_accuracy` · `total_tasks`

**无** `recovery_rate`。缺口位置：`metrics.py` 的 `SuiteMetrics` / `aggregate`。

### Tool Calls 分布（摘录）

| 极值 | 题号 | 类别 |
|------|------|------|
| 最多 3 步 | E027、E025、E024 | dynamic |
| 最多 3 步 | E022、E021 | triple |
| 最少 1 步 | E001 等 | single |

步数随类别递增，与均值 ≈1.88 吻合。

---

## 4. 故障注入覆盖

现有 fault_packs：`order_timeout_once`、`order_permission`、`order_bad_date`。

| 类型 | 有无 | 题号/pack |
|------|------|-----------|
| timeout | ✅ | E032 / `order_timeout_once`（可恢复 → success） |
| 429 | ❌ | 无；建议 `order_rate_limited_once` |
| 401·403 | ✅ 类比 | E029 / `order_permission`（`permission_error`） |
| 参数错误 | ✅ | E030 `order_bad_date`、E031 反转日期 |
| 空结果 | 弱 | E008 空订单、E023 inactive 短路 |
| 冲突 | ❌ | 无（两源数字打架） |
| 格式异常 | ❌ | 无（坏 JSON / 缺字段） |
| not_found | ✅ | E028（清单外但有用） |

### 429 与重试语义（笔记）

| 错误 | 重试？ |
|------|--------|
| 429 | 可重试（宜按 Retry-After 退避） |
| 超时 | 可重试（Runtime 已支持） |
| 401/403 | 不可重试 |
| 400/422 | 不可重试 |

### E032：机制有、度量无

Trace `TRACE-FC04CEA9`：timeout attempt=1 → `retry` → attempt=2 success → `task_end success`。  
`attempt` 是**单次工具 invoke 级**；suite **无** Recovery Rate。

**Recovery Rate 草案**：分母=出现过可重试故障的任务数；分子=其中 `task_end=success` 的任务数。当前分母实质只有 E032。

---

## 5. AgentBench FC 五环境对照

五环境是**能力类型**，不是要复现 ALFWorld 等环境本身。

| 类型 | 覆盖情况 |
|------|----------|
| DB | **强**：single/dual/triple 的 profile / orders / opps 结构化查询 |
| KG | **弱/无**：无关联企业、联系人图、关系检索题 |
| WebShop | **弱**：仅有 status/日期过滤，无外部目录搜索与多候选筛选 |
| OS | **中**：failure + Runtime 校验/重试/权限（类工作流操作） |
| ALFWorld | **中**：dynamic E023–E027 观察后分支（inactive 短路、高净值门槛） |

**不可**用 baseline 100% 直接对比论文五环境成功率。

---

## 6. 业务成功但证据不足（≥2）

1. **E001 空通过**：只调 `customer.get_profile`；`order_total_ok` / `opportunity_status_ok` 仍为 True；`evidence_map` 仅 `profile_facts`。缺「应查未查」扣分。  
2. **E017 工具级 map**：`evidence_coverage=1.0`，但 map 只到工具名 + `evidence_ids`，不到 `order_id` / 结论句。有工具级链，无字段/claim 级。  

同源补充：E031 无订单数据时 verify 也可「空通过」（期望未设则默认放行）。

---

## 7. 参数检查与 E031（实验摘要）

- E015/016/017/022：实际调用与 gold 一致，`param_ok=True`。  
- E031：故意非法日期；`expect_success=False` + `success_on_expected_failure=True` → **评测通过**但 `outcome=failed`。  
- Parameter Accuracy **不**校验业务合法性（gold 本身可为非法日期）。  
- E031 trace 仅 `attempt=1`，校验失败不重试 → Recovery 要衡量的行为之一。  
- 同次调用：`tool_call=success` 后紧跟 `validation=failed` → 统计失败应以 validation / 失败 tool_result 为准。

---

## 8. 缺口结论（收口）

1. **Recovery Rate**：Runtime 已有 timeout 重试 + trace `retry`/`attempt`；**缺 suite 指标**（`SuiteMetrics`/`aggregate` 无字段）。  
2. **Evidence Coverage**：字段有，但是半成品——E001 未调也放行；E017 仅工具级 map，无 claim↔record。  
3. **故障包缺口**：缺 **429 / 冲突 / 格式异常**；可恢复样本过窄（基本只有 E032）。  
4. **Tool Calls**：`average_tool_calls` 只计 `len(selected_calls)`，**Runtime 内重试不计**。  
5. **配置未接线**：`config/eval.yaml` 的 `retry.max_retries` / `retryable_errors` **未被** `loop.py` 读入 `ToolRuntime`（靠构造默认值碰巧一致）；**不读 Retry-After**，默认 `sleep` 近乎空操作。  
6. **Parameter Accuracy**：金标比对有；缺独立的参数合法性检查。  
7. **论文 vs CRM**：指标必须分开记账，禁止拿 baseline 100% 对标 AgentBench FC 论文数。

---

## 9. 下一步建议

1. 在 `SuiteMetrics`/`aggregate` 落地 Recovery Rate 草案；用 trace 的 `retry`/`attempt` 聚合。  
2. Day5：Evidence 加深——「应查未查」扣分 + 结论↔`source_tool`/`record_ids`。  
3. 新增 fault_packs：`order_rate_limited_once`（429）、冲突、格式异常；并扩 dataset 题。  
4. 让 `run_agent` **真正加载** yaml `retry`；429 加入可重试集合；可选真实退避 / Retry-After。  
5. Tool Calls 双记账：`selected_calls` vs `invoke_attempts`（含重试）。  
6. 补参数合法性指标（与 Parameter Accuracy 分开）。  
7. 扩 KG / WebShop 类任务，避免评测面只覆盖 DB + 部分 dynamic。

---

## 10. 待补（TODO）

- [ ] 落地 Recovery Rate 到 suite 指标  
- [ ] Evidence「应查未查」+ claim↔record（Day5）  
- [ ] 故障包：429 / 冲突 / 格式异常  
- [ ] yaml `retry` 接入 Runtime + 可选 Retry-After  
- [ ] `average_tool_calls` 是否/如何计入重试  
- [ ] 参数合法性检查  
- [x] 七项指标核对  
- [x] 五题人工核参  
- [x] 故障覆盖清单 + E032 恢复观察  
- [x] AgentBench FC 五环境对照表  
- [x] ≥2 个证据不足风险场景  

---

## 11. 检查点

- [x] Evidence / Recovery：Recovery **机制有、度量无**；Evidence **半有**（E001/E017）→ 明确 Day5 / 指标补  
- [x] 两个「业务成功但证据不足」风险已写（§6）  
- [x] 写明：论文指标与 CRM 指标分开统计  
- [x] 指标矩阵 / 故障清单 / 五环境 / 数据集分布已齐（实验 6）
