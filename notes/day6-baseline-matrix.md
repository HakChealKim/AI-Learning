# Day 6｜Baseline 矩阵：Prompt-only vs 规则校验

> 代码：`demos/day6-baseline-matrix/`  
> 对照：计划 Day 6；专题 §2.3、§6、§8  
> 论文数字（37.2%→70.4%）为论文报告值，不与本表横比。

## 怎么跑

```bash
cd demos/day6-baseline-matrix
python3 -m pip install -e ../02-crm-multi-tool-eval -q
python3 -m pip install -e ../day4-trace-reward -q
python3 -m pip install -e ../day5-evidence-verifier -q
python3 -m pip install -e . -q
python3 -m day6_baseline_matrix
```

产物：

- `demos/day6-baseline-matrix/artifacts/reports/day6_baseline_matrix.json`
- `demos/day6-baseline-matrix/artifacts/reports/day6_baseline_matrix.md`

## 任务切片（12 题，含故障）

E001 E008 E015 E016 E017 E022 E023 E026 E028 E029 E031 E032

## 对比表（本次实测）

| 指标 | Prompt-only | Rules+Verifier |
|------|-------------|----------------|
| Task Success | 41.7% | 100% |
| Tool Selection | 58.3% | 100% |
| Parameter Accuracy | 41.7% | 100% |
| Evidence Coverage | 90.3% | 100% |
| Avg Tool Calls | 1.58 | 1.58 |

三层：

1. 工具调用正确：Selection / Parameter — Prompt-only 在窄日期窗（E015/E022）和跳过商机（E016/E017）上掉分。  
2. 业务任务完成：Task Success — Prompt-only 41.7%。  
3. 结论有证据：Evidence Coverage — 按任务必查工具是否绑到 record_ids。

## 失败分类（Prompt-only）

| 类型 | 题 |
|------|----|
| 工具理解不足 | E015 E016 E017 E022 E023 E026 E031 |
| 重复调用 | 本切片未突出 |
| 不验证下结论 | 过早结束导致缺商机证据（含在上列） |
| 策略不均衡 | 单工具题尚可，组合/动态题明显弱 |

## 控制变量

- [x] 基础模型：两侧均为本地确定性策略（无 LLM key）  
- [x] 工具 schema：demo02 三工具  
- [x] 任务集：同一 12 题  
- [x] 最大轮数：8  
- [x] 温度：n/a  
- [x] 评测环境：mock MCP  

## 预留接口

`run_agent(policy="prompt"|"rules"|"sft"|"rl")`  
`sft` / `rl` 抛出未实现说明，本周不训练。

## 上 RL 的前置条件

| 条件 | 现状 |
|------|------|
| 任务量 | **还不具备**：32 题 mock 不够 |
| 奖励质量 | 部分具备：Day4/5 教学奖励 |
| 可重置沙箱 | 具备 |
| 训练资源 | **还不具备** |

结论：先把契约、权限、日志、评测、验证做稳。本阶段轨迹优先用于回归与未来 SFT，而非立刻 RL。

## 检查点

- [x] 报告区分三层：调用正确 / 任务完成 / 结论有证据  
- [x] 改 Prompt 后可用同一任务集回归  
- [x] 写明轨迹优先回归与未来 SFT，而非立刻 RL  
