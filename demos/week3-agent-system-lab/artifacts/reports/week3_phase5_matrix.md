# Week 3 Phase 5 Evaluation Matrix

- Dataset: `2026-03-14.agentbench.v1`
- Policy: `week3-phase5-eval-v1`
- Path: rule / stand-in; no LLM key
- A 组复用 demo02 ReactivePolicy，不是 LLM ReAct
- Cost 记录 tool calls 与 estimated_tokens，不是模型账单
- 本报告只记录本次实测，不抄 Day6 或 demo02 旧分数
- Recovery 分子要求该题达到成功条件；E032 若因先读档对不上金标，即使 timeout 已重试成功，Recovery 也会记 0
- E008 金标只查空订单；Week 3 先读 CUST-003 后因 inactive 停止，query_failed 仍为 false
- E031 失败题的 query_failed 为 true，不是空结果

| Variant | Tasks | Tool Selection | Parameter | Task Success | Evidence | Claim Evidence | Intent | Execution | Recovery | Hallucination | Avg Calls | Avg Latency ms | Est. Tokens |
|---------|-------|----------------|-----------|--------------|----------|----------------|--------|-----------|----------|---------------|-----------|----------------|-------------|
| A | 32 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 1.8750 | 1.0000 | 0.0000 |
| B | 32 | 0.6562 | 0.6562 | 0.6562 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 2.1250 | 1.0312 | 612.7500 |
| C | 32 | 0.6562 | 0.6562 | 0.6562 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 2.1250 | 2.4062 | 615.7500 |
| D | 32 | 0.6562 | 0.6562 | 0.6562 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 2.1250 | 2.3750 | 615.7500 |

## Variant A

- run_id: `EVAL-505053E915`
- failed: none

## Variant B

- run_id: `EVAL-431B4860EE`
- failed: E002, E003, E005, E006, E008, E014, E026, E029, E030, E031, E032
- E002: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E003: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E005: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E006: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E008: tool_selection; selected=['customer.get_profile']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E014: tool_selection; selected=['customer.get_profile']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_PURCHASE; error=None
- E026: tool_selection; selected=['customer.get_profile', 'order.list', 'opportunity.list']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_COMPREHENSIVE; error=None
- E029: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=permission_error
- E030: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E031: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E032: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None

## Variant C

- run_id: `EVAL-EDD78EF83C`
- failed: E002, E003, E005, E006, E008, E014, E026, E029, E030, E031, E032
- E002: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E003: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E005: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E006: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E008: tool_selection; selected=['customer.get_profile']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E014: tool_selection; selected=['customer.get_profile']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_PURCHASE; error=None
- E026: tool_selection; selected=['customer.get_profile', 'order.list', 'opportunity.list']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_COMPREHENSIVE; error=None
- E029: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=permission_error
- E030: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E031: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E032: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None

## Variant D

- run_id: `EVAL-1BF3E2F62D`
- failed: E002, E003, E005, E006, E008, E014, E026, E029, E030, E031, E032
- E002: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E003: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E005: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E006: tool_selection; selected=['customer.get_profile', 'opportunity.list']; gold=['opportunity.list']; intent=CUSTOMER_OPPORTUNITY; error=None
- E008: tool_selection; selected=['customer.get_profile']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
- E014: tool_selection; selected=['customer.get_profile']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_PURCHASE; error=None
- E026: tool_selection; selected=['customer.get_profile', 'order.list', 'opportunity.list']; gold=['customer.get_profile', 'order.list']; intent=CUSTOMER_COMPREHENSIVE; error=None
- E029: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=permission_error
- E030: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E031: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=validation_error
- E032: tool_selection; selected=['customer.get_profile', 'order.list']; gold=['order.list']; intent=CUSTOMER_PURCHASE; error=None
