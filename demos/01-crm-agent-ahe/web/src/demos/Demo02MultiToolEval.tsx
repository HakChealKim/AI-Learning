import { useMemo, useState } from 'react'
import baselineJson from './data/demo02-baseline.json'
import reportMd from './data/demo02-report.md?raw'

type Trajectory = {
  task_id: string
  category: string
  description: string
  selected_calls: unknown
  gold_calls: unknown
  outcome: string
  summary: string
  trace_id: string
  steps_used: number
  score?: { passed?: boolean }
}

type BaselineSuite = {
  dataset_version: string
  metrics: {
    tool_selection_accuracy: number
    parameter_accuracy: number
    task_success_rate: number
    evidence_coverage: number
    average_tool_calls: number
    average_latency_ms: number
  }
  trajectories: Trajectory[]
  failures: Array<{ task_id: string; description: string }>
}

const baseline = baselineJson as BaselineSuite

function pct(value: number) {
  return `${(value * 100).toFixed(0)}%`
}

function StatusPill({ status }: { status: string }) {
  const color =
    status === 'success' || status === 'passed'
      ? 'text-[var(--ok)] border-[var(--ok)]/40'
      : status === 'degraded' || status === 'failed'
        ? 'text-[var(--bad)] border-[var(--bad)]/40'
        : 'text-[var(--warn)] border-[var(--warn)]/40'
  return (
    <span className={`mono inline-flex border px-2 py-0.5 text-xs uppercase ${color}`}>
      {status}
    </span>
  )
}

export default function Demo02MultiToolEval() {
  const metrics = baseline.metrics
  const [category, setCategory] = useState<string>('all')
  const [selectedId, setSelectedId] = useState<string>(
    baseline.trajectories[0]?.task_id ?? '',
  )

  const categories = useMemo(() => {
    const set = new Set(baseline.trajectories.map((t) => t.category))
    return ['all', ...Array.from(set)]
  }, [])

  const filtered = useMemo(() => {
    if (category === 'all') return baseline.trajectories
    return baseline.trajectories.filter((t) => t.category === category)
  }, [category])

  const selected: Trajectory | undefined =
    filtered.find((t) => t.task_id === selectedId) ?? filtered[0]

  const metricCards = [
    ['Tool Selection', pct(metrics.tool_selection_accuracy)],
    ['Parameter Accuracy', pct(metrics.parameter_accuracy)],
    ['Task Success', pct(metrics.task_success_rate)],
    ['Evidence Coverage', pct(metrics.evidence_coverage)],
    ['Avg Tool Calls', metrics.average_tool_calls.toFixed(2)],
    ['Avg Latency', `${metrics.average_latency_ms.toFixed(0)} ms`],
  ]

  return (
    <div className="flex flex-col gap-8">
      <header className="rise border-b border-[var(--line)] pb-6">
        <h1 className="text-3xl font-semibold tracking-tight text-[var(--foam)] sm:text-4xl">
          Multi-Tool Eval
        </h1>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-[var(--muted)]">
          Online view of the fixed 32-task AgentBench-style baseline. Sample CRM
          artifacts only — trajectories and metrics from{' '}
          <span className="mono text-[var(--foam)]">{baseline.dataset_version}</span>.
        </p>
      </header>

      <section className="rise rise-delay-1 grid grid-cols-2 gap-3 sm:grid-cols-3">
        {metricCards.map(([label, value]) => (
          <div
            key={label}
            className="border border-[var(--line)] bg-[var(--panel)]/70 p-3"
          >
            <div className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
              {label}
            </div>
            <div className="mono mt-2 text-xl text-[var(--foam)]">{value}</div>
          </div>
        ))}
      </section>

      <section className="rise rise-delay-2 grid gap-6 lg:grid-cols-[0.95fr_1.05fr]">
        <div className="border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
              Trajectories
            </h2>
            <select
              className="mono border border-[var(--line)] bg-[var(--ink)] px-2 py-1 text-xs outline-none focus:border-[var(--copper)]"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value)
                setSelectedId('')
              }}
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div className="mt-4 max-h-[28rem] space-y-2 overflow-y-auto pr-1">
            {filtered.map((row) => {
              const passed = row.score?.passed
              const active = selected?.task_id === row.task_id
              return (
                <button
                  key={row.task_id}
                  type="button"
                  onClick={() => setSelectedId(row.task_id)}
                  className={`flex w-full items-center justify-between border px-3 py-2 text-left transition ${
                    active
                      ? 'border-[var(--copper)] bg-[var(--ink)]'
                      : 'border-[var(--line)] bg-[var(--panel)]/40 hover:border-[var(--copper)]/60'
                  }`}
                >
                  <div>
                    <div className="mono text-sm text-[var(--foam)]">{row.task_id}</div>
                    <div className="text-xs text-[var(--muted)]">{row.description}</div>
                  </div>
                  <StatusPill status={passed ? 'passed' : 'failed'} />
                </button>
              )
            })}
          </div>
        </div>

        <div className="border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
          {selected ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-2xl font-medium">{selected.task_id}</h2>
                <StatusPill status={selected.outcome} />
                <span className="mono text-xs text-[var(--muted)]">
                  {selected.category} · steps={selected.steps_used}
                </span>
              </div>
              <p className="text-sm text-[var(--foam)]/90">{selected.summary}</p>
              <div>
                <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                  Selected calls
                </h3>
                <pre className="mono mt-2 overflow-x-auto border border-[var(--line)] bg-[var(--ink)] p-3 text-xs text-[var(--foam)]">
                  {JSON.stringify(selected.selected_calls, null, 2)}
                </pre>
              </div>
              <div>
                <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                  Gold calls
                </h3>
                <pre className="mono mt-2 overflow-x-auto border border-[var(--line)] bg-[var(--ink)] p-3 text-xs text-[var(--foam)]">
                  {JSON.stringify(selected.gold_calls, null, 2)}
                </pre>
              </div>
              <p className="mono text-xs text-[var(--muted)]">
                trace_id={selected.trace_id}
              </p>
            </div>
          ) : (
            <p className="text-[var(--muted)]">No trajectory selected.</p>
          )}
        </div>
      </section>

      <section className="rise rise-delay-3 border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
            Failed cases
          </h2>
          <StatusPill
            status={baseline.failures.length === 0 ? 'passed' : 'failed'}
          />
        </div>
        {baseline.failures.length === 0 ? (
          <p className="mt-3 text-sm text-[var(--muted)]">None in this baseline run.</p>
        ) : (
          <ul className="mt-3 space-y-2 text-sm">
            {baseline.failures.map((f) => (
              <li key={f.task_id} className="border border-[var(--line)] px-3 py-2">
                <span className="mono">{f.task_id}</span> — {f.description}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
        <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
          Experiment report
        </h2>
        <pre className="mono mt-4 whitespace-pre-wrap text-xs leading-relaxed text-[var(--foam)]/90">
          {reportMd}
        </pre>
      </section>
    </div>
  )
}
