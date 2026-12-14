# 阶段一：项目分析与实现方案

## 1. 当前技术栈（`demos/01-crm-agent-ahe`）

| 层 | 技术 |
|----|------|
| 语言 | Python 3.11+ |
| Agent 工具 | LangChain `StructuredTool` |
| 可选 LLM | SiliconFlow（OpenAI 兼容 `ChatOpenAI`） |
| Schema | Pydantic v2 |
| 配置 | PyYAML（`config/agent.yaml`, `retry.yaml`） |
| 评测 | 自研固定集 T001–T010 + Trace + 回归对比 |
| Web | Vite React（浏览器镜像，不改生产逻辑） |

**MCP 接入方式：** 当前为**模拟 MCP**（本地假数据 + 统一 `ToolRuntime` 管道：校验 → 故障注入 → 执行 → 重试 → Trace）。未接生产 CRM MCP Client；接口命名对齐 MCP 工具：`customer.get_profile` / `order.list` / `opportunity.list`。

## 2. 已有工具

| 工具名 | 输入 | 输出要点 |
|--------|------|----------|
| `customer.get_profile` | `customer_id` | 姓名/行业/国家/status |
| `order.list` | `customer_id`, `start_date`, `end_date` | items + total |
| `opportunity.list` | `customer_id`, `status` | items + total |

已有中间件：validation、fault_injection、retry；观测：JSONL Trace；评测：AHE 闭环（偏 harness 工程）。

## 3. 与本周目标的差距

| AgentBench / AgentRL 要求 | 01 现状 | 02 方案 |
|---------------------------|---------|---------|
| 多轮且**根据工具结果**决定下一步 | 确定性计划多为静态序列 | 反应式策略状态机 + 可选 LLM |
| Verifier / Evidence Mapping | 有 evidence_id，缺事实校验器 | 独立 Verifier |
| ≥30 固定任务多类型 | 10 题 AHE | 32 题 AgentBench 风格 |
| Tool Selection / Param Accuracy | 未单独统计 | 金标轨迹对比 |
| 不改生产代码 | — | **新建 `demos/02-crm-multi-tool-eval`**，不改 01 源码 |

## 4. 实现方案（不修改 01 生产代码）

新建周目录 `demos/02-crm-multi-tool-eval/`：

```text
src/crm_eval/
  tools/          # 三个模拟 MCP + JSON Schema
  agent/          # ToolSelector + MultiTurnLoop
  verifier/       # 事实提取 / Evidence / 金额与商机校验
  evaluation/     # 32 固定任务 + 六项指标
  observability/  # Trace（脱敏）
artifacts/        # 轨迹与评测输出
docs/             # 阶段分析与实验报告
```

**Agent 决策：** 默认 `ReactivePolicy`（可复现、无 Key）；`SILICONFLOW_API_KEY` 存在时可切换 LLM Tool-Calling。评测主路径只用 ReactivePolicy，避免刷题。

**约束落实：** 固定集版本化；禁止改测试数据冲分；工具返回仅来自模拟 MCP；Trace 脱敏；权限/not_found 走工具错误，不伪造成功。
