# Week 3｜AI Agent System Engineering Lab

架构文档在确认后保留。Phase 1 代码已按确认的 D1–D7 落地；Phase 2 在同一实验目录实现 Task Planner 和 Planning Tree；Phase 3 已按确认的 P3-D1–D7 实现 Observation / Context / Memory；Phase 4 已按确认的 P4-D1–D8 实现 Self Verifier 与 Failure Recovery；Phase 5 已按确认的 P5-D1–D10 实现 32 题评测与 A/B/C/D 对比；Phase 6 已按确认的 P6-D1–D10 实现 mock RAG SEO。见上级 [README.md](../README.md)。

| 文件 | 内容 |
|------|------|
| [01-architecture.md](01-architecture.md) | 技术架构说明 |
| [02-module-dependencies.md](02-module-dependencies.md) | 模块依赖关系 |
| [03-database-design.md](03-database-design.md) | 数据库设计 |
| [04-core-interfaces.md](04-core-interfaces.md) | 核心接口定义 |
| [05-phase1-plan.md](05-phase1-plan.md) | 第一阶段实施计划 |
| [06-phase3-plan.md](06-phase3-plan.md) | 第三阶段实施计划 |
| [07-phase4-plan.md](07-phase4-plan.md) | 第四阶段实施计划 |
| [08-phase5-plan.md](08-phase5-plan.md) | 第五阶段实施计划 |
| [09-phase6-plan.md](09-phase6-plan.md) | 第六阶段实施计划 |

已确认决策：SQLite stand-in、规则 Intent、CLI 先行、目录 `demos/week3-agent-system-lab`、CRM 只复用三工具、只读依赖 demo02、Phase 1 不接 Day5 verifier 闸。Phase 3 已确认 P3-D1–D7：继续 SQLite、确定性 token 估算、Recent 6 / Long-term 5、按租户+用户共享结构化记忆、报告仍走原始 ToolResult、Trace 存压缩 Observation、无工具路径也组装 Context。Phase 4 已确认 P4-D1–D8：继续 SQLite 并建 `verification_reports`、Week 3 内重写 Day5 规则、同一回合最多 replan 1 次、冲突用 Week 3 检测与夹具、timeout 重试留在 Executor、参数/权限错误终止、空结果只披露、`RATE_LIMIT` 终止且不新增故障包。Phase 5 已确认 P5-D1–D10：继续 SQLite 并建 `eval_runs` / `eval_task_scores`、只读复用 32 题、适配器转自然语言并抽取 closed/all、A 组复用 demo02 ReactivePolicy、B/C/D 用开关、金标对不上记失败、Recovery Rate 为 suite 指标、Cost 不是模型账单、全部标明 rule/stand-in、全量评测走 CLI。Phase 6 已确认 P6-D1–D10：继续 SQLite stand-in、语料用仓库只读 fixture、本地 mock 文档/页面/关键词、新增三个只读工具、确定性关键词重叠检索、RAG/SEO 走完整 Runtime、新建 `2026-12-24.ragseo.v1`、证据 ID 为 `DOC-*` / `PAGE-*` / `KW-*`、空检索与 `NOT_FOUND` 分开、CRM 路径保持 Phase 5、CLI 可跑 RAG Demo / SEO Demo / `eval-ragseo`。
