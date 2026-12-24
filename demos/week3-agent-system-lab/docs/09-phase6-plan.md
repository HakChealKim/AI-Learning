# 第六阶段实施计划

> 规格：Phase 6 = RAG SEO。  
> 本文只排 Phase 6。  
> **P6-D1–D10 已按建议确认。** 下文记录确认后的实现范围；完成定义以第 8 节勾选为准。

对照：

- 架构： [01-architecture.md](01-architecture.md) 写明后续扩展 RAG SEO、网站内容分析、关键词研究与 SEO 优化；Phase 1–5 只预留 `RAG_SEARCH` / `SEO_ANALYSIS`
- 接口： [04-core-interfaces.md](04-core-interfaces.md) 目前规定这两类意图不选工具
- 已落地代码：Phase 1–5。`runtime.py` 对这两类意图直接返回 `NOT_IMPLEMENTED`
- 现有识别：`intent/recognizer.py` 已能把「RAG / 检索文档 / 知识库 / 文档搜索」识别为 `RAG_SEARCH`，把「SEO / 关键词研究 / 网站内容」识别为 `SEO_ANALYSIS`
- 现有测试：`tests/test_phase1.py` 的 `test_rag_search_not_implemented` 断言 RAG 不调工具
- CRM 金标：demo02 `2026-03-14.agentbench.v1` 保持不动。Phase 6 不改 32 题

---

## 1. Phase 6 目标

在 Phase 5 可运行切片上，补一条**可测、无 LLM key、无外网也能跑**的 RAG / SEO 路径：

1. `RAG_SEARCH` 与 `SEO_ANALYSIS` 不再返回 `NOT_IMPLEMENTED`
2. 新增只读 mock 工具，结论仍必须带 `source_tool` + `record_ids`
3. 继续走 Session → Intent → Planner → Planning Tree → Executor → Observation → Context → Verifier → Recovery
4. 空检索结果与查询失败分开
5. 另建一小套 RAG / SEO 固定题，不改 CRM 32 题金标
6. 至少 10 条 Phase 6 自动化测试；Phase 1–5 既有测试在更新 RAG 未实现断言后继续通过
7. 报告只记录本次实测，不预填 SEO 排名或流量数字

验收时必须能在无外网、无真实网站、无真实搜索引擎、默认可无 LLM key 的条件下跑通。

当前缺口（Phase 5 代码事实）：

- Runtime 在识别到 `RAG_SEARCH` / `SEO_ANALYSIS` 后直接失败，不建计划、不调工具
- Registry 只有 `crm-mock-v1` 三工具
- Intent 不抽取检索词、页面 ID、关键词
- Observation / Verifier 只认识 `CUST-*` / `ORD-*` / `OPP-*`
- 没有本地文档库、页面快照或关键词表
- CLI 仍把 RAG 写成未实现

---

## 2. 复用已有阶段，而不是重做

| 复用 | 做法 |
|------|------|
| Session / Intent / Planner / Tree / Executor / Trace | 同一 Runtime 入口，只扩展意图与工具 |
| Observation / Context / Memory | 压缩后仍保留 `record_ids` 与 `raw_result_id` |
| Verifier / Recovery | 继续 claim ↔ `source_tool` + `record_ids`；空结果不是失败 |
| SQLite stand-in | 继续 `artifacts/sessions/phase1.sqlite` |
| CRM 32 题评测 | Phase 5 `eval --all` 保持可跑；Phase 6 不改金标、不改 demo02 |
| 规则路径 | 默认无 LLM key；检索用确定性关键词重叠，不接向量库服务 |

不复用为 Phase 6 交付：

- 不爬真实网站，不接 Google / Search Console
- 不把 mock 检索写成真实 SEO 排名或流量
- 不修改 `demos/01`、`demos/02`、`day4`–`day6` 源码
- 不把 CRM 32 题改成 RAG 题

---

## 3. 本阶段明确不做

| 不做 | 原因 |
|------|------|
| 真实网页抓取、真实搜索引擎、真实排名追踪 | 本周约束仍是 mock / 沙箱 |
| 必须接 LLM 才能检索或写 SEO 建议 | 默认路径继续可测、无 key |
| 改写 CRM 32 题金标，或把 RAG 题塞进 demo02 | 金标保持 `2026-03-14.agentbench.v1` |
| 伪造关键词搜索量、排名、点击率 | 规格禁止伪造评测 |
| FastAPI、PostgreSQL 生产部署、真实向量数据库 | 已确认 CLI + SQLite stand-in 仍有效 |
| 真实 RL / SFT 训练 | Day7「不做」仍有效 |

---

## 4. 建议实施顺序（确认后）

1. 本地 mock 语料：文档、页面快照、关键词表，带固定 ID
2. 注册新工具到独立 server，不改 demo02 三工具
3. Intent 抽取 `query_text` / `page_id` / `keyword`
4. Selector / Planner 为 RAG、SEO 建计划
5. Observation / Verifier 认识新 `record_ids`
6. Runtime 去掉这两类意图的 `NOT_IMPLEMENTED` 短路
7. CLI Demo：一条 RAG、一条 SEO
8. 固定 RAG / SEO 小题集与 CLI 命令
9. `tests/test_phase6.py` ≥ 10 条；更新 Phase 1 的 RAG 未实现断言
10. README 写明已实现 mock RAG SEO，未接真实网站

每步保持可运行。`POLICY_VERSION` 在编码时改为 `week3-phase6-ragseo-v1`。

建议目录（确认后才创建代码）：

```text
src/agent_system_lab/rag/corpus.py
src/agent_system_lab/rag/tools.py
src/agent_system_lab/seo/tools.py
src/agent_system_lab/evaluation/ragseo_dataset.py
fixtures/ragseo/
tests/test_phase6.py
```

---

## 5. 模块行为

### 5.1 意图与实体

`RAG_SEARCH` 不再要求 `customer_id`。至少抽取：

| 实体 | 来源 |
|------|------|
| `query_text` | 用户检索词；缺省时用整句 query |
| `top_k` | 若写出数字则用之，否则默认 3 |

`SEO_ANALYSIS` 至少抽取：

| 实体 | 来源 |
|------|------|
| `page_id` | `PAGE-` 编号；缺省时若只有一个 mock 站点可落到默认页，但必须在报告里写明 |
| `keyword` | 「关键词」后的词；关键词研究题必填 |

识别规则继续用现有关键词，不把 CRM 综合分析误判成 SEO。

### 5.2 建议工具

全部只读、mock、无外网：

| 工具 | 作用 | record_ids |
|------|------|------------|
| `rag.search` | 在本地文档库做关键词重叠检索 | `DOC-*` |
| `seo.analyze_page` | 读取本地页面快照，返回标题、描述、标题层级、字数 | `PAGE-*` |
| `seo.keyword_research` | 读取本地关键词表，返回相关词与是否已被页面覆盖 | `KW-*` |

建议 server_id：`rag-mock-v1`、`seo-mock-v1`。CRM 三工具仍留在 `crm-mock-v1`。

检索命中 0 条：工具成功，`empty_result=true`，不是 `NOT_FOUND`。页面或关键词 ID 不存在：`NOT_FOUND`。

### 5.3 计划与报告

| 意图 | 建议计划 |
|------|----------|
| `RAG_SEARCH` | 单节点 `rag.search` |
| `SEO_ANALYSIS` 且像页面分析 | `seo.analyze_page` |
| `SEO_ANALYSIS` 且像关键词研究 | `seo.keyword_research`；若同时给了 `page_id`，先分析页面再对照关键词 |

报告继续用 Day5 形状。每条 claim 必须能回到本次工具原文。缺真实排名、流量、外链时写入 `uncertainties`，不得编造。

Verifier 扩展：

- `DOC-*` / `PAGE-*` / `KW-*` 必须出现在对应工具原文
- 空检索可以没有业务 ID，但不能标成 `query_failed`
- 查询失败后不得再给出文档或页面 ID

Recovery 沿用 Phase 4：参数 / 未找到终止；空结果只披露；验证失败且缺工具时最多 replan 一次。

### 5.4 固定题集

建议新建 `2026-12-24.ragseo.v1`，题量小，只覆盖本阶段路径，不替代 CRM 32 题。建议至少包括：

| 题 | 期望 |
|----|------|
| R001 | 检索命中至少 1 篇 `DOC-*` |
| R002 | 检索词无命中，空结果且不是查询失败 |
| R003 | 缺检索词时失败，不编造文档 |
| S001 | 分析已知 `PAGE-*`，证据含该页面 ID |
| S002 | 未知页面 `NOT_FOUND` |
| S003 | 关键词研究返回 `KW-*`，不编造搜索量 |

CLI 建议：

```bash
python3 -m agent_system_lab demo --query "请检索文档：退货政策"
python3 -m agent_system_lab demo --query "请分析网站内容 PAGE-001"
python3 -m agent_system_lab eval-ragseo
```

CRM 的 `eval --all` 保持原样。

### 5.5 持久化与产物

文档库默认放仓库内 fixture，运行时只读。若确认入库，SQLite 可增 `rag_documents` / `seo_pages` / `seo_keywords`，查询仍不按租户改写 mock 内容；Trace 与原文继续带 `tenant_id`。

建议产物：

- `artifacts/reports/week3_phase6_rag_demo.json`
- `artifacts/reports/week3_phase6_seo_demo.json`
- `artifacts/reports/week3_phase6_ragseo_eval.json`

本文不预填任何命中率或 SEO 分数。

---

## 6. 自动化测试（至少 10 条）

下列为计划用例，**现在没有跑过，不写通过率**。全部应在无 LLM、无外网条件下运行。

| # | 用例 | 断言要点 |
|---|------|----------|
| 1 | RAG 意图 | 「请检索文档」识别为 `RAG_SEARCH`，且不要求 `customer_id` |
| 2 | SEO 意图 | 「请分析网站内容 PAGE-001」识别为 `SEO_ANALYSIS` 并抽出 `page_id` |
| 3 | RAG 命中 | 调用 `rag.search`，报告含 `DOC-*` |
| 4 | RAG 空结果 | 无命中时 `empty_result=true` 且 `query_failed=false` |
| 5 | SEO 页面 | 调用 `seo.analyze_page`，证据含 `PAGE-*` |
| 6 | SEO 未知页 | `NOT_FOUND`，不编造页面字段 |
| 7 | 关键词研究 | 返回 `KW-*`，`uncertainties` 写明无真实搜索量 |
| 8 | Verifier | 伪造不存在的 `DOC-*` 时验证失败 |
| 9 | CRM 回归 | CUST-001 综合分析仍走三工具，不被 RAG / SEO 抢走 |
| 10 | Phase 5 回归 | `eval --variant D --task E017` 仍可跑 |
| 11 | 旧断言更新 | 原 `test_rag_search_not_implemented` 改为断言已实现，而不是继续期望 `NOT_IMPLEMENTED` |
| 12 | Phase 1–5 回归 | 其余既有测试仍通过 |

Phase 6 合并后不少于 10 条。不得为迁就 RAG 删除 CRM 证据断言。

---

## 7. 请用户确认的决策

请逐条回复同意或改口。未确认前不写应用代码。Phase 1 的 D1–D7、Phase 3 的 P3-D1–D7、Phase 4 的 P4-D1–D8、Phase 5 的 P5-D1–D10 继续有效，除非这次改口。

### P6-D1. 持久化（必须确认）

- **建议**：继续 SQLite stand-in。语料默认用仓库内只读 fixture；Trace / 原文 / 验证记录仍进现有 SQLite。PostgreSQL 仍只保留设计。
- **备选 A**：Phase 6 改上 PostgreSQL。
- **备选 B**：语料也写入 SQLite 新表。

### P6-D2. 数据从哪来

- **建议**：只用本地 mock 文档、页面快照、关键词表。不爬真实网站，不接真实搜索引擎。
- **备选**：允许抓取用户给出的公开 URL（需要外网，且结果不稳定）。

### P6-D3. 工具面

- **建议**：新增三个只读工具：`rag.search`、`seo.analyze_page`、`seo.keyword_research`。CRM 仍只用原来的三工具。
- **备选**：只做 `rag.search`，SEO 继续 `NOT_IMPLEMENTED`。

### P6-D4. 无 LLM 时怎么检索

- **建议**：确定性关键词重叠检索，标明 rule / stand-in。不接向量库，不把结果写成模型检索成绩。
- **备选**：等有 embedding / LLM key 再做 Phase 6。

### P6-D5. RAG / SEO 要不要走完整 Runtime

- **建议**：要。走 Planner、Planning Tree、Observation、Context、Verifier、Recovery。不再在 Runtime 入口直接 `NOT_IMPLEMENTED`。
- **备选**：单独写一条捷径函数，不进 Planning Tree。

### P6-D6. 评测题集

- **建议**：新建小套 `2026-12-24.ragseo.v1`。CRM 32 题金标不动，Phase 5 `eval --all` 继续可跑。
- **备选**：把 RAG / SEO 题并进 demo02 的 32 题（会改上周金标，不建议）。

### P6-D7. 证据 ID

- **建议**：文档 `DOC-*`，页面 `PAGE-*`，关键词 `KW-*`。Verifier 按这些 ID 回查原文。
- **备选**：RAG / SEO 报告不强制 `record_ids`（会削弱现有证据闸）。

### P6-D8. 空结果与未找到

- **建议**：检索 0 条是空结果；未知 `PAGE-*` / `KW-*` 是 `NOT_FOUND`。二者不得混用。
- **备选**：一律当失败返回。

### P6-D9. CRM 路径

- **建议**：CRM 意图、先读档、inactive 停止、32 题评分全部保持 Phase 5 行为。
- **备选**：借 Phase 6 顺便改 CRM 工具顺序或金标（超出本阶段，不建议）。

### P6-D10. 完成标准

- **建议**：CLI 能跑 RAG Demo、SEO Demo 和 `eval-ragseo`；pytest ≥ 10 条；README 写明 mock RAG SEO，不是真实排名。不预填命中率。
- **备选**：只改 Runtime 让意图不再报未实现，不做固定题和 Verifier 扩展。

---

## 8. 确认后的完成定义

同时满足才算 Phase 6 完成：

- [x] 用户已确认第 7 节决策
- [x] `RAG_SEARCH` / `SEO_ANALYSIS` 不再返回 `NOT_IMPLEMENTED`
- [x] 新工具只读、无外网；结论含 `source_tool` + `record_ids`
- [x] 空检索与 `NOT_FOUND` 可区分
- [x] CRM 32 题金标与 demo02 / day4–day6 源码未被修改
- [x] pytest 含 ≥ 10 条 Phase 6 测试，且 Phase 1–5 测试仍通过
- [x] README 写明已实现 mock RAG SEO，未接真实网站或真实排名
- [x] 没有任何预填或抄来的 SEO / 检索百分比
