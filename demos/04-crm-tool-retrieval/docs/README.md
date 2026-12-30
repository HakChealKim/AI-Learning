# Week 4｜CRM Agent Tool Retrieval Engine

架构、运行说明与实验报告：

| 文件 | 内容 |
|------|------|
| [01-architecture.md](01-architecture.md) | 技术架构说明 |
| [02-how-to-run.md](02-how-to-run.md) | 安装、Demo、建索引、A/B/C/D 评测 |
| [EXPERIMENT_REPORT.md](EXPERIMENT_REPORT.md) | 由本次评测运行写出的实验报告 |

边界：

- 检索与 MCP Provider 解耦；默认路径不执行工具
- Query Generator / Reranker 默认规则实现，不用 LLM 替代检索
- Embedding 默认为 `hashing-standin-v1`，不是训练过的向量模型
- 评测数字只来自本次运行
- 不修改 demo02 金标 `2026-03-14.agentbench.v1`
