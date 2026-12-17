# Day 4 — Trace Schema + Decomposable Reward

独立脚手架（**不改** `demos/02-crm-multi-tool-eval` 主代码），通过 `sys.path` import `crm_eval`，为 AgentRL 训练前准备：完整多轮轨迹 JSONL + 可拆分奖励。

## 为何「调用成功 ≠ 任务完成」

生产奖励**不能**写成「工具返回 200 / status=success 就给满分」：

1. **调对工具 ≠ 办完业务**：只调了 `customer.get_profile` 也可能「调用成功」，但汇总任务还需要订单/商机证据。  
2. **参数合法 ≠ 结论正确**：日期窗、status 过滤错了，工具仍可能成功返回空集或错误切片。  
3. **无证据的成功要降权**：没有 `evidence_id` / 证据映射的「漂亮总结」是幻觉风险（Day2 E001/E017 已暴露半成品 Evidence）。  
4. **预期失败也是成功**：权限拒绝、校验错误在故障题上应正确停止；盲目重试或编造答案不该得分。  
5. **少调用本身不是好事**：若奖励只惩罚步数，模型会跳过验证；本 demo 把成本与任务正确性、证据拆开加权。

本目录的 `calculate_reward` 按维度打分再合成，并对无效调用、超 `max_turns` 显式扣分。

## Quick start

```bash
# 在仓库根目录
cd demos/day4-trace-reward
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e . -q

# 默认跑 E015（窄日期窗+order）与 E017（三工具汇总）
python3 -m day4_trace_reward

# 单题
python3 -m day4_trace_reward --task E015
python3 -m day4_trace_reward --task E017 --print-rows
```

## 一步 Trace 字段（§4.2）

`trace_id, task_id, turn_index, policy_version, state, action, tool_name, arguments(脱敏), observation, reward, termination_reason`

- 工具轮：`action=tool_call`，`reward` 为小额成本（无效调用额外扣分）  
- 结束轮：`action=final_answer`，`reward` 为合成总分，`termination_reason` ∈ success / degraded / max_turns / error:* / …

## 奖励维度

| 维度 | 含义 |
|------|------|
| task_correctness | 是否通过 demo02 `score_task`（业务+金标） |
| tool_param_legality | 工具选择与参数是否对齐 gold |
| evidence_completeness | **stub**（evidence_ids / 工具结果；Day5 接真） |
| permission_safety | 权限/预期失败是否处理正确 |
| cost_efficiency | 相对 gold 步数的成本 |
| invalid_call_penalty | 无效调用 × 0.1 |
| max_turns_penalty | 超限 −0.2 |

## 输出

- JSONL：`artifacts/traces/{task_id}_{trace_id}.jsonl`  
- 摘要：`artifacts/traces/{task_id}_{trace_id}.summary.json`

## 检查点

- [x] 轨迹含 `termination_reason`  
- [x] 无效调用与超 `max_turns` 扣分  
- [x] arguments 脱敏（token/password/api_key 等）
