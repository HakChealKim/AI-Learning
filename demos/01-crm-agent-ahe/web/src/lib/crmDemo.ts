/** Browser-side AHE demo harness (sample CRM data, mirrors the Python lab). */

export type ErrorType =
  | 'timeout'
  | 'connection_error'
  | 'validation_error'
  | 'permission_error'
  | 'not_found'
  | 'unknown'

export type Status = 'success' | 'failed' | 'retrying' | 'degraded'

export type EventType =
  | 'task_start'
  | 'tool_call'
  | 'validation'
  | 'tool_result'
  | 'retry'
  | 'task_end'

export interface TraceEvent {
  trace_id: string
  task_id: string
  step: number
  event_type: EventType
  tool_name?: string
  args_summary?: Record<string, unknown>
  status: Status
  error_type?: ErrorType
  error_message?: string
  latency_ms: number
  attempt: number
  evidence_id?: string
  timestamp: string
}

export interface AnalysisResult {
  task_id: string
  outcome: Status
  summary: string
  profile?: CustomerProfile
  orders?: OrderList
  opportunities?: OpportunityList
  missing: string[]
  error_type?: ErrorType
  error_message?: string
  evidence_ids: string[]
  trace_id: string
  latency_ms: number
  events: TraceEvent[]
}

export interface EvalTask {
  task_id: string
  description: string
  intent: 'profile' | 'orders' | 'opportunities' | 'summary' | 'analyze'
  customer_id: string
  fault_pack?: string
  expected_outcome: Status
  expected_error_type?: ErrorType
  accept_degraded?: boolean
  order_start?: string
  order_end?: string
}

export interface EvalMetrics {
  task_pass_rate: number
  tool_success_rate: number
  retry_recovery_rate: number
  invalid_retry_rate: number
  average_latency_ms: number
  evidence_coverage: number
  passed_tasks: string[]
  failed_tasks: string[]
  total_tasks: number
}

interface CustomerProfile {
  customer_id: string
  customer_name: string
  industry: string
  country: string
  status: string
}

interface OrderItem {
  order_id: string
  amount: number
  currency: string
  status: string
  created_at: string
}

interface OrderList {
  items: OrderItem[]
  total: number
}

interface OpportunityItem {
  opportunity_id: string
  name: string
  amount: number
  currency: string
  stage: string
}

interface OpportunityList {
  items: OpportunityItem[]
  total: number
}

interface FaultScenario {
  tool_name: string
  error_type: ErrorType
  fail_first_n_attempts?: number
  invalid_field?: string
}

class ToolError extends Error {
  error_type: ErrorType
  retryable: boolean
  constructor(error_type: ErrorType, message: string, retryable?: boolean) {
    super(message)
    this.error_type = error_type
    this.retryable =
      retryable ??
      (error_type === 'timeout' || error_type === 'connection_error')
  }
}

const CUSTOMERS: Record<string, CustomerProfile> = {
  'CUST-001': {
    customer_id: 'CUST-001',
    customer_name: 'Example Company',
    industry: 'Manufacturing',
    country: 'Japan',
    status: 'active',
  },
  'CUST-002': {
    customer_id: 'CUST-002',
    customer_name: 'Northwind Trading',
    industry: 'Retail',
    country: 'USA',
    status: 'active',
  },
}

const ORDERS: Record<string, OrderList> = {
  'CUST-001': {
    items: [
      {
        order_id: 'ORD-1001',
        amount: 12000,
        currency: 'USD',
        status: 'completed',
        created_at: '2026-10-15',
      },
      {
        order_id: 'ORD-1002',
        amount: 4500,
        currency: 'USD',
        status: 'completed',
        created_at: '2026-11-02',
      },
    ],
    total: 2,
  },
  'CUST-002': {
    items: [
      {
        order_id: 'ORD-2001',
        amount: 800,
        currency: 'USD',
        status: 'completed',
        created_at: '2026-09-20',
      },
    ],
    total: 1,
  },
}

const OPPORTUNITIES: Record<string, OpportunityList> = {
  'CUST-001': {
    items: [
      {
        opportunity_id: 'OPP-1001',
        name: 'Annual Supply Contract',
        amount: 50000,
        currency: 'USD',
        stage: 'proposal',
      },
    ],
    total: 1,
  },
  'CUST-002': {
    items: [
      {
        opportunity_id: 'OPP-2001',
        name: 'Store Expansion',
        amount: 15000,
        currency: 'USD',
        stage: 'qualification',
      },
    ],
    total: 1,
  },
}

const SCENARIO_PACKS: Record<string, FaultScenario[]> = {
  order_timeout_once: [
    {
      tool_name: 'order.list',
      error_type: 'timeout',
      fail_first_n_attempts: 1,
    },
  ],
  order_invalid_date: [
    {
      tool_name: 'order.list',
      error_type: 'validation_error',
      invalid_field: 'start_date',
    },
  ],
  order_permission_denied: [
    {
      tool_name: 'order.list',
      error_type: 'permission_error',
      fail_first_n_attempts: 99,
    },
  ],
  order_timeout_once_for_composite: [
    {
      tool_name: 'order.list',
      error_type: 'timeout',
      fail_first_n_attempts: 1,
    },
  ],
}

export const EVAL_DATASET: EvalTask[] = [
  {
    task_id: 'T001',
    description: 'Query customer profile',
    intent: 'profile',
    customer_id: 'CUST-001',
    expected_outcome: 'success',
  },
  {
    task_id: 'T002',
    description: 'Query customer orders',
    intent: 'orders',
    customer_id: 'CUST-001',
    expected_outcome: 'success',
  },
  {
    task_id: 'T003',
    description: 'Query opportunities',
    intent: 'opportunities',
    customer_id: 'CUST-001',
    expected_outcome: 'success',
  },
  {
    task_id: 'T004',
    description: 'Composite customer summary',
    intent: 'summary',
    customer_id: 'CUST-001',
    expected_outcome: 'success',
  },
  {
    task_id: 'T005',
    description: 'Orders with one timeout (retry recovers)',
    intent: 'orders',
    customer_id: 'CUST-001',
    fault_pack: 'order_timeout_once',
    expected_outcome: 'success',
  },
  {
    task_id: 'T006',
    description: 'Invalid date format (no blind retry)',
    intent: 'orders',
    customer_id: 'CUST-001',
    fault_pack: 'order_invalid_date',
    expected_outcome: 'failed',
    expected_error_type: 'validation_error',
  },
  {
    task_id: 'T007',
    description: 'Inverted date range',
    intent: 'orders',
    customer_id: 'CUST-001',
    expected_outcome: 'failed',
    expected_error_type: 'validation_error',
    order_start: '2026-12-01',
    order_end: '2026-09-01',
  },
  {
    task_id: 'T008',
    description: 'Missing customer',
    intent: 'profile',
    customer_id: 'CUST-999',
    expected_outcome: 'failed',
    expected_error_type: 'not_found',
  },
  {
    task_id: 'T009',
    description: 'Permission denied (no retry)',
    intent: 'orders',
    customer_id: 'CUST-001',
    fault_pack: 'order_permission_denied',
    expected_outcome: 'failed',
    expected_error_type: 'permission_error',
  },
  {
    task_id: 'T010',
    description: 'Composite analysis with recoverable timeout',
    intent: 'analyze',
    customer_id: 'CUST-001',
    fault_pack: 'order_timeout_once_for_composite',
    expected_outcome: 'success',
    accept_degraded: true,
  },
]

function uid(prefix: string) {
  return `${prefix}-${Math.random().toString(16).slice(2, 10).toUpperCase()}`
}

function isIsoDate(value: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value))
}

function planCalls(task: EvalTask) {
  const start = task.order_start ?? '2026-09-01'
  const end = task.order_end ?? '2026-12-01'
  const profile = {
    tool_name: 'customer.get_profile',
    args: { customer_id: task.customer_id },
    required: true,
  }
  const orders = {
    tool_name: 'order.list',
    args: { customer_id: task.customer_id, start_date: start, end_date: end },
    required: true,
  }
  const opportunities = {
    tool_name: 'opportunity.list',
    args: { customer_id: task.customer_id, status: 'open' },
    required: true,
  }

  if (task.intent === 'profile') return [profile]
  if (task.intent === 'orders') return [orders]
  if (task.intent === 'opportunities') return [opportunities]
  return [profile, { ...orders, required: false }, opportunities]
}

function validateOrderArgs(args: Record<string, string>) {
  if (!isIsoDate(args.start_date) || !isIsoDate(args.end_date)) {
    throw new ToolError(
      'validation_error',
      'Date must be ISO 8601 YYYY-MM-DD',
      false,
    )
  }
  if (args.start_date > args.end_date) {
    throw new ToolError(
      'validation_error',
      'start_date must not be later than end_date',
      false,
    )
  }
}

export function runTask(
  task: EvalTask,
  options?: { retryableErrors?: ErrorType[] },
): AnalysisResult {
  const retryable = new Set(
    options?.retryableErrors ?? (['timeout', 'connection_error'] as ErrorType[]),
  )
  const maxRetries = 2
  const scenarios = task.fault_pack ? SCENARIO_PACKS[task.fault_pack] ?? [] : []
  const attempts: Record<string, number> = {}
  const trace_id = uid('TRACE')
  const events: TraceEvent[] = []
  let step = 0
  const started = performance.now()

  const emit = (
    partial: Omit<TraceEvent, 'trace_id' | 'task_id' | 'timestamp' | 'step'> & {
      step?: number
    },
  ) => {
    const event: TraceEvent = {
      trace_id,
      task_id: task.task_id,
      step: partial.step ?? ++step,
      event_type: partial.event_type,
      tool_name: partial.tool_name,
      args_summary: partial.args_summary,
      status: partial.status,
      error_type: partial.error_type,
      error_message: partial.error_message,
      latency_ms: partial.latency_ms,
      attempt: partial.attempt,
      evidence_id: partial.evidence_id,
      timestamp: new Date().toISOString(),
    }
    events.push(event)
    return event
  }

  emit({
    event_type: 'task_start',
    status: 'success',
    latency_ms: 0,
    attempt: 1,
    args_summary: { intent: task.intent },
  })

  let profile: CustomerProfile | undefined
  let orders: OrderList | undefined
  let opportunities: OpportunityList | undefined
  const evidence_ids: string[] = []
  const missing: string[] = []
  let fatal: ToolError | undefined

  const invoke = (tool_name: string, rawArgs: Record<string, string>) => {
    const callStep = ++step
    emit({
      event_type: 'tool_call',
      status: 'success',
      tool_name,
      args_summary: rawArgs,
      latency_ms: 0,
      attempt: 1,
      step: callStep,
    })

    let attempt = 0
    while (true) {
      attempt += 1
      const t0 = performance.now()
      let args = { ...rawArgs }
      try {
        for (const scenario of scenarios) {
          if (
            scenario.tool_name === tool_name &&
            scenario.error_type === 'validation_error' &&
            scenario.invalid_field
          ) {
            args = { ...args, [scenario.invalid_field]: 'not-a-date' }
          }
        }

        if (tool_name === 'order.list') {
          validateOrderArgs(args)
        }
        emit({
          event_type: 'validation',
          status: 'success',
          tool_name,
          args_summary: args,
          latency_ms: 0,
          attempt,
          step: callStep,
        })

        attempts[tool_name] = (attempts[tool_name] ?? 0) + 1
        for (const scenario of scenarios) {
          if (scenario.tool_name !== tool_name) continue
          if (scenario.error_type === 'validation_error') continue
          const failN = scenario.fail_first_n_attempts ?? 1
          if (attempts[tool_name] <= failN) {
            throw new ToolError(
              scenario.error_type,
              scenario.error_type === 'timeout'
                ? 'Tool execution timed out'
                : scenario.error_type === 'permission_error'
                  ? 'Permission denied for tool call'
                  : `Injected fault: ${scenario.error_type}`,
              scenario.error_type === 'timeout' ||
                scenario.error_type === 'connection_error',
            )
          }
        }

        let result: unknown
        if (tool_name === 'customer.get_profile') {
          const found = CUSTOMERS[args.customer_id]
          if (!found) {
            throw new ToolError(
              'not_found',
              `Customer '${args.customer_id}' not found`,
              false,
            )
          }
          result = found
        } else if (tool_name === 'order.list') {
          if (!CUSTOMERS[args.customer_id]) {
            throw new ToolError(
              'not_found',
              `Customer '${args.customer_id}' not found`,
              false,
            )
          }
          const base = ORDERS[args.customer_id] ?? { items: [], total: 0 }
          const items = base.items.filter(
            (item) =>
              item.created_at >= args.start_date &&
              item.created_at <= args.end_date,
          )
          result = { items, total: items.length }
        } else {
          if (!CUSTOMERS[args.customer_id]) {
            throw new ToolError(
              'not_found',
              `Customer '${args.customer_id}' not found`,
              false,
            )
          }
          result = OPPORTUNITIES[args.customer_id] ?? { items: [], total: 0 }
        }

        const evidence_id = uid('EVD')
        emit({
          event_type: 'tool_result',
          status: 'success',
          tool_name,
          args_summary: args,
          latency_ms: Math.max(1, Math.round(performance.now() - t0)),
          attempt,
          evidence_id,
          step: callStep,
        })
        return { result, evidence_id }
      } catch (err) {
        const error = err as ToolError
        emit({
          event_type:
            error.error_type === 'validation_error' ? 'validation' : 'tool_result',
          status: 'failed',
          tool_name,
          args_summary: args,
          error_type: error.error_type,
          error_message: error.message,
          latency_ms: Math.max(1, Math.round(performance.now() - t0)),
          attempt,
          step: callStep,
        })
        const canRetry =
          retryable.has(error.error_type) &&
          error.retryable &&
          attempt <= maxRetries
        if (!canRetry) throw error
        emit({
          event_type: 'retry',
          status: 'retrying',
          tool_name,
          args_summary: rawArgs,
          error_type: error.error_type,
          error_message: error.message,
          latency_ms: 0,
          attempt,
          step: callStep,
        })
      }
    }
  }

  for (const call of planCalls(task)) {
    try {
      const { result, evidence_id } = invoke(
        call.tool_name,
        call.args as Record<string, string>,
      )
      evidence_ids.push(evidence_id)
      if (call.tool_name === 'customer.get_profile') {
        profile = result as CustomerProfile
      } else if (call.tool_name === 'order.list') {
        orders = result as OrderList
      } else {
        opportunities = result as OpportunityList
      }
    } catch (err) {
      const error = err as ToolError
      if (call.required) {
        fatal = error
        break
      }
      missing.push(call.tool_name)
    }
  }

  const latency_ms = Math.max(1, Math.round(performance.now() - started))
  let outcome: Status
  let summary: string
  if (fatal) {
    outcome = 'failed'
    summary = `Task ${task.task_id} failed: ${fatal.error_type}: ${fatal.message}`
  } else if (missing.length) {
    outcome = 'degraded'
    summary = buildSummary(task, profile, orders, opportunities, missing)
  } else {
    outcome = 'success'
    summary = buildSummary(task, profile, orders, opportunities)
  }

  emit({
    event_type: 'task_end',
    status: outcome,
    error_type: fatal?.error_type,
    error_message: fatal?.message,
    latency_ms,
    attempt: 1,
    evidence_id: evidence_ids.at(-1),
    args_summary: { missing },
  })

  return {
    task_id: task.task_id,
    outcome,
    summary,
    profile,
    orders,
    opportunities,
    missing,
    error_type: fatal?.error_type,
    error_message: fatal?.message,
    evidence_ids,
    trace_id,
    latency_ms,
    events,
  }
}

function buildSummary(
  task: EvalTask,
  profile?: CustomerProfile,
  orders?: OrderList,
  opportunities?: OpportunityList,
  missing: string[] = [],
) {
  const parts = [`Intent=${task.intent}`]
  if (profile) {
    parts.push(
      `Customer ${profile.customer_id} (${profile.customer_name}) in ${profile.industry}/${profile.country}, status=${profile.status}.`,
    )
  }
  if (orders) {
    const total = orders.items.reduce((sum, item) => sum + item.amount, 0)
    parts.push(`Orders: ${orders.total} in window, total_amount=${total}.`)
  }
  if (opportunities) {
    const pipeline = opportunities.items.reduce(
      (sum, item) => sum + item.amount,
      0,
    )
    parts.push(
      `Open opportunities: ${opportunities.total}, pipeline=${pipeline}.`,
    )
  }
  if (missing.length) {
    parts.push(`Degraded: missing evidence for ${missing.join(', ')} (not invented).`)
  }
  return parts.join(' ')
}

function outcomeMatches(task: EvalTask, result: AnalysisResult) {
  if (task.expected_outcome === 'failed') {
    return (
      result.outcome === 'failed' &&
      (!task.expected_error_type || result.error_type === task.expected_error_type)
    )
  }
  if (result.outcome === task.expected_outcome) return true
  if (task.accept_degraded && result.outcome === 'degraded') return true
  return false
}

export function evaluateDataset(options?: {
  retryableErrors?: ErrorType[]
}): {
  metrics: EvalMetrics
  results: Array<AnalysisResult & { passed: boolean; description: string }>
} {
  const results = EVAL_DATASET.map((task) => {
    const result = runTask(task, options)
    return {
      ...result,
      passed: outcomeMatches(task, result),
      description: task.description,
    }
  })

  let toolSuccess = 0
  let toolTotal = 0
  let recoverable = 0
  let recovered = 0
  let nonRetryableFailures = 0
  let invalidRetries = 0
  let evidenceNeeded = 0
  let evidencePresent = 0

  for (const result of results) {
    const byStep = new Map<string, TraceEvent[]>()
    for (const event of result.events) {
      if (!event.tool_name) continue
      if (!['tool_result', 'validation', 'retry'].includes(event.event_type)) {
        continue
      }
      const key = `${event.step}:${event.tool_name}`
      const list = byStep.get(key) ?? []
      list.push(event)
      byStep.set(key, list)
    }

    for (const group of byStep.values()) {
      const toolResults = group.filter((e) => e.event_type === 'tool_result')
      const validations = group.filter((e) => e.event_type === 'validation')
      const outcomes = toolResults.length
        ? toolResults
        : validations.filter((e) => e.status === 'failed')
      if (!outcomes.length) continue
      toolTotal += 1
      const final = outcomes.reduce((a, b) => (a.attempt >= b.attempt ? a : b))
      if (final.status === 'success') {
        toolSuccess += 1
        evidenceNeeded += 1
        if (final.evidence_id) evidencePresent += 1
      }
      const failures = outcomes.filter((e) => e.status === 'failed')
      if (!failures.length) continue
      const firstFail = failures.reduce((a, b) =>
        a.attempt <= b.attempt ? a : b,
      )
      if (
        firstFail.error_type === 'timeout' ||
        firstFail.error_type === 'connection_error'
      ) {
        recoverable += 1
        if (final.status === 'success') recovered += 1
      }
      if (
        firstFail.error_type === 'validation_error' ||
        firstFail.error_type === 'permission_error' ||
        firstFail.error_type === 'not_found'
      ) {
        nonRetryableFailures += 1
        const retries = group.filter((e) => e.event_type === 'retry').length
        invalidRetries += retries + Math.max(0, failures.length - 1)
      }
    }
  }

  const passed = results.filter((r) => r.passed).map((r) => r.task_id)
  const failed = results.filter((r) => !r.passed).map((r) => r.task_id)
  const total = results.length

  return {
    metrics: {
      task_pass_rate: total ? passed.length / total : 0,
      tool_success_rate: toolTotal ? toolSuccess / toolTotal : 0,
      retry_recovery_rate: recoverable ? recovered / recoverable : 1,
      invalid_retry_rate: nonRetryableFailures
        ? invalidRetries / nonRetryableFailures
        : 0,
      average_latency_ms:
        total
          ? results.reduce((sum, r) => sum + r.latency_ms, 0) / total
          : 0,
      evidence_coverage: evidenceNeeded ? evidencePresent / evidenceNeeded : 1,
      passed_tasks: passed,
      failed_tasks: failed,
      total_tasks: total,
    },
    results,
  }
}

export function compareHarness() {
  const baseline = evaluateDataset()
  const broken = evaluateDataset({
    retryableErrors: ['connection_error'],
  })
  const restored = evaluateDataset()
  const regressions = baseline.metrics.passed_tasks.filter(
    (id) => !broken.metrics.passed_tasks.includes(id),
  )
  const improvements = restored.metrics.passed_tasks.filter(
    (id) => !broken.metrics.passed_tasks.includes(id),
  )
  return { baseline, broken, restored, regressions, improvements }
}
