# Day6 Baseline Matrix

- Tasks: E001, E008, E015, E016, E017, E022, E023, E026, E028, E029, E031, E032
- Prompt-only: local stand-in (`prompt-only-local-v1`)
- Rules: ReactivePolicy + Day5 verifier gate

## Metrics

| Metric | Prompt-only | Rules+Verifier |
|--------|-------------|----------------|
| Task Success | 41.7% | 100.0% |
| Tool Selection | 58.3% | 100.0% |
| Parameter Accuracy | 41.7% | 100.0% |
| Evidence Coverage | 90.3% | 100.0% |
| Avg Tool Calls | 1.58 | 1.58 |

## Three layers

1. 工具调用正确：Tool Selection + Parameter
2. 业务任务完成：Task Success
3. 结论有证据：Evidence Coverage（Day5 claim↔record_ids）

## Failure classes (Prompt-only)

- 工具理解不足: 7

## Per-task

| Task | Prompt success | Rules success | Prompt evidence | Rules evidence |
|------|----------------|---------------|-----------------|----------------|
| E001 | True | True | 1.00 | 1.00 |
| E008 | True | True | 1.00 | 1.00 |
| E015 | False | True | 1.00 | 1.00 |
| E016 | False | True | 0.50 | 1.00 |
| E017 | False | True | 0.67 | 1.00 |
| E022 | False | True | 0.67 | 1.00 |
| E023 | False | True | 1.00 | 1.00 |
| E026 | False | True | 1.00 | 1.00 |
| E028 | True | True | 1.00 | 1.00 |
| E029 | True | True | 1.00 | 1.00 |
| E031 | False | True | 1.00 | 1.00 |
| E032 | True | True | 1.00 | 1.00 |

## Note

本阶段轨迹优先用于回归与未来 SFT，而非立刻 RL。
