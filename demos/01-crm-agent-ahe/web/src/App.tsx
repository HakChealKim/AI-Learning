import { useMemo, useState } from 'react'
import {
  EVAL_DATASET,
  compareHarness,
  evaluateDataset,
  runTask,
  type AnalysisResult,
  type EvalMetrics,
} from './lib/crmDemo'

type Mode = 'task' | 'baseline' | 'compare'

function pct(value: number) {
  return `${(value * 100).toFixed(0)}%`
}

function MetricGrid({ metrics }: { metrics: EvalMetrics }) {
  const items = [
    ['Task Pass', pct(metrics.task_pass_rate)],
    ['Tool Success', pct(metrics.tool_success_rate)],
    ['Retry Recovery', pct(metrics.retry_recovery_rate)],
    ['Invalid Retry', metrics.invalid_retry_rate.toFixed(2)],
    ['Evidence', pct(metrics.evidence_coverage)],
    ['Avg Latency', `${metrics.average_latency_ms.toFixed(0)} ms`],
  ]
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {items.map(([label, value]) => (
        <div key={label} className="border border-[var(--line)] bg-[var(--panel)]/70 p-3">
          <div className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
            {label}
          </div>
          <div className="mono mt-2 text-xl text-[var(--foam)]">{value}</div>
        </div>
      ))}
    </div>
  )
}

function StatusPill({ status }: { status: string }) {
  const color =
    status === 'success' || status === 'passed'
      ? 'text-[var(--ok)] border-[var(--ok)]/40'
      : status === 'degraded' || status === 'retrying'
        ? 'text-[var(--warn)] border-[var(--warn)]/40'
        : 'text-[var(--bad)] border-[var(--bad)]/40'
  return (
    <span className={`mono inline-flex border px-2 py-0.5 text-xs uppercase ${color}`}>
      {status}
    </span>
  )
}

export default function App() {
  const [mode, setMode] = useState<Mode>('task')
  const [taskId, setTaskId] = useState('T005')
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [baseline, setBaseline] = useState<ReturnType<typeof evaluateDataset> | null>(
    null,
  )
  const [compare, setCompare] = useState<ReturnType<typeof compareHarness> | null>(
    null,
  )
  const [busy, setBusy] = useState(false)

  const selectedTask = useMemo(
    () => EVAL_DATASET.find((task) => task.task_id === taskId) ?? EVAL_DATASET[0],
    [taskId],
  )

  const runSelected = () => {
    setBusy(true)
    setMode('task')
    setBaseline(null)
    setCompare(null)
    window.setTimeout(() => {
      setResult(runTask(selectedTask))
      setBusy(false)
    }, 120)
  }

  const runBaseline = () => {
    setBusy(true)
    setMode('baseline')
    setResult(null)
    setCompare(null)
    window.setTimeout(() => {
      setBaseline(evaluateDataset())
      setBusy(false)
    }, 180)
  }

  const runCompare = () => {
    setBusy(true)
    setMode('compare')
    setResult(null)
    setBaseline(null)
    window.setTimeout(() => {
      setCompare(compareHarness())
      setBusy(false)
    }, 220)
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-5 pb-16 pt-8 sm:px-8">
      <header className="rise border-b border-[var(--line)] pb-8">
        <p className="mono text-xs uppercase tracking-[0.22em] text-[var(--copper)]">
          AI-Learning · Demo 01
        </p>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight text-[var(--foam)] sm:text-5xl">
          CRM AHE Lab
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-relaxed text-[var(--muted)]">
          Run the agentic harness loop on sample CRM tools: execute, trace, diagnose,
          and catch regressions when retry policy breaks. Sample data only — no live
          CRM credentials.
        </p>
      </header>

      <section className="rise rise-delay-1 mt-8 grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="border border-[var(--line)] bg-[var(--panel)]/55 p-5 sm:p-6">
          <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
            Control
          </h2>
          <label className="mt-4 block text-sm text-[var(--foam)]">
            Fixed task
            <select
              className="mono mt-2 w-full border border-[var(--line)] bg-[var(--ink)] px-3 py-2 text-sm outline-none focus:border-[var(--copper)]"
              value={taskId}
              onChange={(event) => setTaskId(event.target.value)}
            >
              {EVAL_DATASET.map((task) => (
                <option key={task.task_id} value={task.task_id}>
                  {task.task_id} — {task.description}
                </option>
              ))}
            </select>
          </label>
          <p className="mt-3 text-sm text-[var(--muted)]">
            Fault pack:{' '}
            <span className="mono text-[var(--foam)]">
              {selectedTask.fault_pack ?? 'none'}
            </span>
          </p>
          <div className="mt-5 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={runSelected}
              disabled={busy}
              className="bg-[var(--copper)] px-4 py-2 text-sm font-medium text-[var(--ink)] transition hover:bg-[var(--copper-deep)] disabled:opacity-60"
            >
              Run task
            </button>
            <button
              type="button"
              onClick={runBaseline}
              disabled={busy}
              className="border border-[var(--line)] px-4 py-2 text-sm text-[var(--foam)] transition hover:border-[var(--copper)] disabled:opacity-60"
            >
              Baseline eval
            </button>
            <button
              type="button"
              onClick={runCompare}
              disabled={busy}
              className="border border-[var(--line)] px-4 py-2 text-sm text-[var(--foam)] transition hover:border-[var(--copper)] disabled:opacity-60"
            >
              Regression compare
            </button>
          </div>
          {busy ? (
            <p className="mono mt-4 animate-[pulse-line_1.2s_ease-in-out_infinite] text-xs text-[var(--copper)]">
              harness running…
            </p>
          ) : null}
        </div>

        <div className="border border-[var(--line)] bg-[var(--panel)]/55 p-5 sm:p-6">
          <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
            AHE loop
          </h2>
          <ol className="mt-4 space-y-3 text-sm text-[var(--foam)]">
            <li>1. Execute planned MCP-style tool calls</li>
            <li>2. Observe every attempt in Trace events</li>
            <li>3. Classify timeout vs validation vs permission</li>
            <li>4. Retry only recoverable faults</li>
            <li>5. Re-run the fixed set and spot regressions</li>
          </ol>
        </div>
      </section>

      <section className="rise rise-delay-2 mt-8">
        {mode === 'task' && result ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-2xl font-medium">{result.task_id}</h2>
              <StatusPill status={result.outcome} />
              <span className="mono text-xs text-[var(--muted)]">
                {result.trace_id} · {result.latency_ms} ms
              </span>
            </div>
            <p className="max-w-3xl text-[var(--foam)]/90">{result.summary}</p>
            <div className="overflow-x-auto border border-[var(--line)]">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-[var(--panel)] text-xs uppercase tracking-[0.12em] text-[var(--muted)]">
                  <tr>
                    <th className="px-3 py-2">Step</th>
                    <th className="px-3 py-2">Event</th>
                    <th className="px-3 py-2">Tool</th>
                    <th className="px-3 py-2">Attempt</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {result.events.map((event, index) => (
                    <tr
                      key={`${event.step}-${event.event_type}-${index}`}
                      className="border-t border-[var(--line)]"
                    >
                      <td className="mono px-3 py-2">{event.step}</td>
                      <td className="mono px-3 py-2">{event.event_type}</td>
                      <td className="mono px-3 py-2">{event.tool_name ?? '—'}</td>
                      <td className="mono px-3 py-2">{event.attempt}</td>
                      <td className="px-3 py-2">
                        <StatusPill status={event.status} />
                      </td>
                      <td className="mono px-3 py-2 text-[var(--muted)]">
                        {event.error_type ?? event.evidence_id ?? 'ok'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}

        {mode === 'baseline' && baseline ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-2xl font-medium">Baseline evaluation</h2>
              <StatusPill
                status={
                  baseline.metrics.failed_tasks.length === 0 ? 'passed' : 'failed'
                }
              />
            </div>
            <MetricGrid metrics={baseline.metrics} />
            <div className="grid gap-2 sm:grid-cols-2">
              {baseline.results.map((row) => (
                <div
                  key={row.task_id}
                  className="flex items-center justify-between border border-[var(--line)] bg-[var(--panel)]/50 px-3 py-2"
                >
                  <div>
                    <div className="mono text-sm">{row.task_id}</div>
                    <div className="text-xs text-[var(--muted)]">{row.description}</div>
                  </div>
                  <StatusPill status={row.passed ? 'passed' : 'failed'} />
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {mode === 'compare' && compare ? (
          <div className="space-y-5">
            <h2 className="text-2xl font-medium">Regression compare</h2>
            <p className="text-sm text-[var(--muted)]">
              Candidate harness disables timeout retries. Expected regression on T005;
              restoring the policy recovers it.
            </p>
            <div className="grid gap-4 lg:grid-cols-3">
              {(
                [
                  ['Baseline', compare.baseline.metrics],
                  ['Broken retry', compare.broken.metrics],
                  ['Restored', compare.restored.metrics],
                ] as const
              ).map(([label, metrics]) => (
                <div key={label} className="border border-[var(--line)] p-4">
                  <div className="text-sm uppercase tracking-[0.14em] text-[var(--muted)]">
                    {label}
                  </div>
                  <div className="mono mt-3 text-3xl text-[var(--foam)]">
                    {pct(metrics.task_pass_rate)}
                  </div>
                  <div className="mt-2 text-xs text-[var(--muted)]">task pass rate</div>
                </div>
              ))}
            </div>
            <div className="border border-[var(--line)] bg-[var(--panel)]/50 p-4">
              <div className="text-sm text-[var(--foam)]">
                Regressions:{' '}
                <span className="mono text-[var(--bad)]">
                  {compare.regressions.join(', ') || 'none'}
                </span>
              </div>
              <div className="mt-2 text-sm text-[var(--foam)]">
                Recovered after rollback:{' '}
                <span className="mono text-[var(--ok)]">
                  {compare.improvements.join(', ') || 'none'}
                </span>
              </div>
            </div>
            <MetricGrid metrics={compare.broken.metrics} />
          </div>
        ) : null}

        {!result && !baseline && !compare ? (
          <div className="border border-dashed border-[var(--line)] px-5 py-12 text-center text-[var(--muted)]">
            Choose a task or run the fixed evaluation set to see traces and metrics.
          </div>
        ) : null}
      </section>

      <footer className="rise rise-delay-3 mt-auto border-t border-[var(--line)] pt-6 text-xs text-[var(--muted)]">
        Web playground mirrors the Python LangChain lab under this demo folder. Fake
        customers only (`CUST-001`, `CUST-002`; `CUST-999` missing).
      </footer>
    </div>
  )
}
