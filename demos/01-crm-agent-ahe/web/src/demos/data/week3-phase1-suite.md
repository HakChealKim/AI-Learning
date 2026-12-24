# Week 3 Phase 6 CRM / RAG / SEO Demo

- Policy: `week3-phase6-ragseo-v1`
- Intent: `rule-based`
- Planner: `rule-task-planner`
- Context: `rule-context-v1`
- Verifier: `rule-self-verifier`
- Recovery: `rule-failure-recovery`
- Persistence: `sqlite-stand-in`
- Tools: customer.get_profile, order.list, opportunity.list, rag.search, seo.analyze_page, seo.keyword_research
- 本报告只记录本次运行事实，不含新的评测百分比。

## CUST001-COMPREHENSIVE｜CUST-001 综合分析

- query: 请综合分析客户 CUST-001 的档案、订单和商机
- intent: `CUSTOMER_COMPREHENSIVE`
- trace_id: `TRACE-6F47313E`
- termination: `completed`
- verification: passed=`True` coverage=`1.0` skipped=`False`
- conclusion: Example Company 当前状态 active。 查到 2 笔订单。 查到 1 条商机。
- evidence:
  - customer.get_profile ['CUST-001']: Example Company（CUST-001）状态为 active，行业 Manufacturing，国家 Japan。
  - order.list ['ORD-1001', 'ORD-1002']: CUST-001 在查询窗内有 2 笔订单，金额合计 16500。
  - opportunity.list ['OPP-1001']: CUST-001 有 1 条匹配商机。
- uncertainties:
  - 用户未给出完整日期窗，订单查询使用默认 2026-09-01～2026-12-01。
  - 沟通记录：当前阶段仅复用 customer.get_profile / order.list / opportunity.list，无沟通 MCP。
  - 跟进任务：当前阶段无 follow-up MCP。
  - 独立风险评分：当前阶段无风险模型或风险工具，不能编造风险等级。

## CUST003-INACTIVE｜CUST-003 inactive 短路

- query: 请综合分析客户 CUST-003 的档案、订单和商机
- intent: `CUSTOMER_COMPREHENSIVE`
- trace_id: `TRACE-E35F080D`
- termination: `completed`
- verification: passed=`True` coverage=`1.0` skipped=`False`
- conclusion: Silent Peak Ltd 当前状态 inactive。 客户为 inactive，按规则在读档后停止扩展查询。
- evidence:
  - customer.get_profile ['CUST-003']: Silent Peak Ltd（CUST-003）状态为 inactive，行业 Logistics，国家 Germany。
- uncertainties:
  - 沟通记录：当前阶段仅复用 customer.get_profile / order.list / opportunity.list，无沟通 MCP。
  - 跟进任务：当前阶段无 follow-up MCP。
  - 独立风险评分：当前阶段无风险模型或风险工具，不能编造风险等级。

## CUST001-BAD-DATE｜反转日期窗不得改写

- query: 查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01
- intent: `CUSTOMER_PURCHASE`
- trace_id: `TRACE-AB438F18`
- termination: `tool_failed`
- error: `INVALID_ARGUMENT` Value error, start_date must not be later than end_date
- verification: passed=`True` coverage=`1.0` skipped=`False`
- recovery: `terminate` INVALID_ARGUMENT is not recoverable in Phase 4
- conclusion: 查询失败：order.list 返回 INVALID_ARGUMENT。未编造业务数据。
- evidence:
- uncertainties:
  - 工具调用失败，结论不可用。

## RAG-SEARCH｜本地文档检索

- query: 请检索文档：退货政策
- intent: `RAG_SEARCH`
- trace_id: `TRACE-276211FE`
- termination: `completed`
- verification: passed=`True` coverage=`1.0` skipped=`False`
- conclusion: 检索命中 1 篇文档。
- evidence:
  - rag.search ['DOC-001']: 检索「退货政策」命中 1 篇文档：退货政策。
- uncertainties:
  - 检索为本地关键词重叠 stand-in，不是向量库，也不是真实搜索引擎。

## SEO-PAGE｜本地页面分析

- query: 请分析网站内容 PAGE-001
- intent: `SEO_ANALYSIS`
- trace_id: `TRACE-40497237`
- termination: `completed`
- verification: passed=`True` coverage=`1.0` skipped=`False`
- conclusion: 已读取页面 PAGE-001。
- evidence:
  - seo.analyze_page ['PAGE-001']: 页面 PAGE-001 标题为 退货政策，字数 28。
- uncertainties:
  - 本地 mock 页面与关键词表没有真实排名、流量、外链或搜索量，不得编造。
