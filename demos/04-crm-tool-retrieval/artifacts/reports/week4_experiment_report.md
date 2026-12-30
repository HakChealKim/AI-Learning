# Week 4 CRM Tool Retrieval Experiment Report

- Dataset: `2026-12-30.crm-retrieval.v1`
- Ran at: `2026-12-30T01:48:43.317605+00:00`
- Questions: `100`
- K: `5`
- Embedding provider: `hashing-standin-v1`
- Embedding is stand-in: `True`
- Path: rule / stand-in; no LLM key; LLM does not replace retrieval
- E2E success = all required tools are in selected_tools AND each required tool executes on the local CRM mock adapter without error. Empty lists count as success. Retrieval injection does not execute tools; execution happens only on this eval path.
- Token consumption is estimated_tokens, not a model bill.
- Demo02 gold `2026-03-14.agentbench.v1` was not modified and is not this benchmark.

## Metrics

| Variant | Recall@K | Required Coverage | Precision@K | Selection Acc | Est. Tokens | Latency ms | E2E Success | Avg Candidates |
|---------|----------|-------------------|-------------|---------------|-------------|------------|-------------|----------------|
| A | 0.7117 | 0.7117 | 0.3100 | 0.5400 | 212.7500 | 0.7026 | 0.6200 | 4.1400 |
| B | 0.8783 | 0.8783 | 0.3700 | 0.6700 | 215.9100 | 0.6545 | 0.8000 | 4.2500 |
| C | 0.9417 | 0.9417 | 0.4120 | 0.8000 | 230.6300 | 1.0319 | 0.8800 | 4.5800 |
| D | 0.9950 | 1.0000 | 0.4940 | 0.9700 | 385.3100 | 1.3371 | 0.9700 | 8.1800 |

## Candidate count vs Mandatory Tool Coverage

- A: candidates_before=5.0000, candidates_after=4.1400, coverage_before=0.7117, coverage_after=0.7117
- B: candidates_before=5.0000, candidates_after=4.2500, coverage_before=0.8783, coverage_after=0.8783
- C: candidates_before=5.0000, candidates_after=4.5800, coverage_before=0.9417, coverage_after=0.9417
- D: candidates_before=5.0000, candidates_after=8.1800, coverage_before=0.9417, coverage_after=1.0000

## Focus check

D required-tool coverage moved from 0.9417 before protection to 1.0000 after protection.
Average candidate count: C=4.5800, D=8.1800, delta=3.6000.
Coverage rose, and average candidate count also rose by 3.6000 versus C. This run does not show coverage rising without a large candidate-count increase.

## Recall failures

### Variant A (38 questions with missing required tools)

- Q001 [客户查询] missing=['customer.search'] candidates=['contact.list', 'analysis.risk', 'opportunity.list', 'opportunity.analyze'] intent=CUSTOMER_QUERY
- Q002 [客户查询] missing=['customer.search'] candidates=['order.stats', 'contact.list', 'opportunity.analyze'] intent=CUSTOMER_QUERY
- Q006 [客户查询] missing=['customer.search'] candidates=['analysis.risk', 'contact.list', 'order.list'] intent=CUSTOMER_QUERY
- Q007 [客户查询] missing=['customer.search'] candidates=['opportunity.list', 'order.list', 'order.get', 'followup.list'] intent=CUSTOMER_QUERY
- Q011 [客户详情] missing=['customer.get_detail'] candidates=['analysis.risk', 'contact.list', 'order.list', 'analysis.customer', 'customer.search'] intent=CUSTOMER_DETAIL
- Q012 [客户详情] missing=['customer.get_detail'] candidates=['contact.list', 'opportunity.analyze', 'contact.get', 'followup.list'] intent=CUSTOMER_DETAIL
- Q013 [客户详情] missing=['customer.get_detail'] candidates=['contact.get', 'customer.get_profile', 'followup.list', 'order.get'] intent=CUSTOMER_DETAIL
- Q014 [客户详情] missing=['customer.get_detail'] candidates=['contact.list', 'customer.search', 'followup.list', 'order.list', 'customer.get_profile'] intent=CUSTOMER_DETAIL
- Q016 [客户详情] missing=['customer.get_detail'] candidates=['analysis.customer', 'analysis.risk', 'contact.get', 'contact.list'] intent=CUSTOMER_DETAIL
- Q017 [客户详情] missing=['customer.get_detail'] candidates=['order.list', 'analysis.customer', 'customer.get_profile', 'contact.get', 'order.get'] intent=CUSTOMER_DETAIL
- Q018 [客户详情] missing=['customer.get_detail'] candidates=['analysis.customer', 'order.list', 'analysis.risk', 'contact.list'] intent=CUSTOMER_DETAIL
- Q024 [联系人查询] missing=['contact.list'] candidates=['contact.get', 'analysis.customer', 'analysis.risk'] intent=CONTACT_QUERY
- Q032 [订单查询] missing=['order.list'] candidates=['opportunity.analyze', 'contact.get', 'customer.search', 'followup.list'] intent=ORDER_QUERY
- Q038 [订单查询] missing=['order.list'] candidates=['order.get', 'order.stats', 'analysis.customer', 'customer.get_detail', 'contact.get'] intent=ORDER_QUERY
- Q042 [订单统计] missing=['order.stats'] candidates=['analysis.risk', 'contact.get', 'customer.get_detail'] intent=ORDER_STATS
- Q045 [订单统计] missing=['order.stats'] candidates=['analysis.customer', 'analysis.risk', 'contact.get', 'contact.list'] intent=ORDER_STATS
- Q059 [销售跟进] missing=['followup.list'] candidates=['analysis.customer', 'order.stats', 'opportunity.list'] intent=SALES_FOLLOWUP
- Q061 [商机分析] missing=['opportunity.list'] candidates=['opportunity.analyze', 'analysis.customer', 'analysis.risk', 'contact.get', 'order.stats'] intent=OPPORTUNITY_ANALYSIS
- Q064 [商机分析] missing=['opportunity.list', 'opportunity.analyze'] candidates=['analysis.customer', 'analysis.risk', 'contact.get'] intent=OPPORTUNITY_ANALYSIS
- Q065 [商机分析] missing=['opportunity.analyze'] candidates=['opportunity.list', 'analysis.risk', 'analysis.customer', 'order.list'] intent=OPPORTUNITY_ANALYSIS
- Q067 [商机分析] missing=['opportunity.list'] candidates=['opportunity.analyze', 'order.stats', 'order.get', 'followup.list'] intent=OPPORTUNITY_ANALYSIS
- Q071 [客户综合分析] missing=['customer.get_detail'] candidates=['contact.list', 'analysis.customer', 'order.stats', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q072 [客户综合分析] missing=['customer.get_detail'] candidates=['opportunity.list', 'contact.get', 'contact.list', 'analysis.customer'] intent=CUSTOMER_COMPREHENSIVE
- Q073 [客户综合分析] missing=['customer.get_detail'] candidates=['opportunity.analyze', 'analysis.customer', 'contact.list', 'order.stats'] intent=CUSTOMER_COMPREHENSIVE
- Q074 [客户综合分析] missing=['analysis.customer', 'customer.get_detail'] candidates=['contact.list', 'contact.get', 'order.list', 'customer.search'] intent=CUSTOMER_COMPREHENSIVE
- Q076 [客户综合分析] missing=['customer.get_detail'] candidates=['contact.list', 'analysis.customer', 'followup.list'] intent=CUSTOMER_COMPREHENSIVE
- Q077 [客户综合分析] missing=['analysis.customer'] candidates=['contact.get', 'customer.get_detail', 'followup.list', 'order.get'] intent=CUSTOMER_COMPREHENSIVE
- Q078 [客户综合分析] missing=['analysis.customer'] candidates=['opportunity.analyze', 'contact.list', 'customer.get_detail', 'followup.list'] intent=CUSTOMER_COMPREHENSIVE
- Q079 [客户综合分析] missing=['analysis.customer', 'customer.get_detail'] candidates=['contact.get', 'followup.list', 'order.stats', 'order.get'] intent=CUSTOMER_COMPREHENSIVE
- Q080 [客户综合分析] missing=['customer.get_detail'] candidates=['contact.list', 'analysis.customer', 'contact.get', 'order.list'] intent=CUSTOMER_COMPREHENSIVE
- ... 8 more in week4_recall_failures.json

### Variant B (20 questions with missing required tools)

- Q012 [客户详情] missing=['customer.get_detail'] candidates=['contact.list', 'order.get', 'followup.list', 'opportunity.list'] intent=CUSTOMER_DETAIL
- Q013 [客户详情] missing=['customer.get_detail'] candidates=['order.get', 'contact.get', 'followup.list', 'opportunity.list'] intent=CUSTOMER_DETAIL
- Q017 [客户详情] missing=['customer.get_detail'] candidates=['order.get', 'analysis.customer', 'order.list', 'opportunity.analyze', 'contact.get'] intent=CUSTOMER_DETAIL
- Q071 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.list', 'contact.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q072 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.list', 'contact.get', 'order.list'] intent=CUSTOMER_COMPREHENSIVE
- Q073 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.analyze', 'contact.list', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q074 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'contact.get', 'order.list', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q075 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'order.list', 'opportunity.analyze', 'order.stats', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q076 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.list', 'contact.list', 'order.list'] intent=CUSTOMER_COMPREHENSIVE
- Q077 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.get', 'opportunity.analyze', 'order.list'] intent=CUSTOMER_COMPREHENSIVE
- Q078 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.analyze', 'contact.list', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q079 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'analysis.risk', 'opportunity.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q080 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'contact.get', 'order.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q081 [多工具组合任务] missing=['customer.get_detail'] candidates=['order.get', 'analysis.risk', 'order.stats', 'order.list'] intent=MULTI_TOOL
- Q082 [多工具组合任务] missing=['opportunity.list'] candidates=['contact.get', 'analysis.customer', 'contact.list', 'opportunity.analyze', 'analysis.risk'] intent=MULTI_TOOL
- Q083 [多工具组合任务] missing=['followup.list'] candidates=['order.stats', 'analysis.customer', 'order.get', 'analysis.risk'] intent=MULTI_TOOL
- Q084 [多工具组合任务] missing=['customer.get_detail', 'contact.list'] candidates=['contact.get', 'order.list', 'analysis.customer', 'customer.get_profile'] intent=MULTI_TOOL
- Q085 [多工具组合任务] missing=['opportunity.analyze'] candidates=['analysis.risk', 'analysis.customer', 'order.get', 'order.list', 'order.stats'] intent=MULTI_TOOL
- Q088 [多工具组合任务] missing=['contact.list', 'opportunity.list'] candidates=['analysis.customer', 'contact.get', 'analysis.risk', 'order.list', 'order.get'] intent=MULTI_TOOL
- Q090 [多工具组合任务] missing=['order.list'] candidates=['analysis.risk', 'opportunity.analyze', 'opportunity.list', 'analysis.customer', 'order.stats'] intent=MULTI_TOOL

### Variant C (12 questions with missing required tools)

- Q071 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'opportunity.list', 'order.stats', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q072 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.list', 'contact.get', 'contact.list', 'order.stats'] intent=CUSTOMER_COMPREHENSIVE
- Q073 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.analyze', 'contact.list', 'order.stats', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q074 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'contact.get', 'opportunity.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q075 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'order.stats', 'opportunity.analyze', 'order.list', 'opportunity.list'] intent=CUSTOMER_COMPREHENSIVE
- Q076 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'opportunity.list', 'opportunity.analyze', 'order.stats'] intent=CUSTOMER_COMPREHENSIVE
- Q077 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.get', 'contact.list', 'followup.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q078 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'opportunity.analyze', 'contact.list', 'opportunity.list', 'order.stats'] intent=CUSTOMER_COMPREHENSIVE
- Q079 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'analysis.risk', 'opportunity.list', 'order.stats', 'contact.list'] intent=CUSTOMER_COMPREHENSIVE
- Q080 [客户综合分析] missing=['customer.get_detail'] candidates=['analysis.customer', 'contact.list', 'contact.get', 'opportunity.list', 'opportunity.analyze'] intent=CUSTOMER_COMPREHENSIVE
- Q084 [多工具组合任务] missing=['customer.get_detail'] candidates=['contact.get', 'contact.list', 'analysis.customer', 'customer.get_profile'] intent=MULTI_TOOL
- Q088 [多工具组合任务] missing=['opportunity.list'] candidates=['analysis.customer', 'contact.get', 'contact.list', 'order.list', 'order.get'] intent=MULTI_TOOL

### Variant D (0 questions with missing required tools)

_None_

## Embedding honesty

Scores under Embedding / RRF on this run come from `hashing-standin-v1`. They are not results from a trained embedding model or a hosted embedding API.

