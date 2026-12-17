# Day 4｜轨迹 Schema + 可拆分奖励

> 代码：`demos/day4-trace-reward/`（独立脚手架，import `crm_eval`，不改 demo02）  
> 对照：专题 §4.1–§4.3；计划 Day 4

## 怎么跑

```bash
cd demos/day4-trace-reward
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e . -q
python3 -m day4_trace_reward                  # 默认 E015 + E017
python3 -m day4_trace_reward --task E017 --print-rows
```

## 示例输出路径

跑通后（trace_id 每次不同）：

- `demos/day4-trace-reward/artifacts/traces/E015_TRACE-*.jsonl`
- `demos/day4-trace-reward/artifacts/traces/E015_TRACE-*.summary.json`
- `demos/day4-trace-reward/artifacts/traces/E017_TRACE-*.jsonl`
- `demos/day4-trace-reward/artifacts/traces/E017_TRACE-*.summary.json`

本次验证样例：

- E015 → `demos/day4-trace-reward/artifacts/traces/E015_TRACE-EB83D9D7.jsonl`（3 步：profile + order + final）
- E017 → `demos/day4-trace-reward/artifacts/traces/E017_TRACE-398A2866.jsonl`（4 步：三工具 + final）

## 一步字段

`trace_id, task_id, turn_index, policy_version, state, action, tool_name, arguments, observation, reward, termination_reason`

## 奖励要点

分项：任务正确性 / 工具参数合法性 / 证据 stub / 权限安全 / 成本；无效调用与超 max_turns 扣分后合成 `total`。  
口诀：**调用成功 ≠ 任务完成**（见该目录 README）。

## 检查点

- [x] 含 `termination_reason`
- [x] 无效调用 / 超限扣分
- [x] arguments 脱敏
