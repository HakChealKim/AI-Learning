import { useMemo, useState } from 'react'
import suiteJson from './data/week3-phase1-suite.json'
import reportMd from './data/week3-phase1-suite.md?raw'

type EvidenceItem = {
  claim: string
  source_tool: string
  record_ids: string[]
}

type AnalysisReport = {
  conclusion: string
  evidence: EvidenceItem[]
  uncertainties: string[]
  next_actions: string[]
  confidence: number
  empty_result: boolean
  query_failed: boolean
}

type TraceEvent = {
  step: number
  event_type: string
  tool_name?: string | null
  status: string
  error_type?: string | null
  attempt?: number
}

type RunResult = {
  session_id: string
  trace_id: string
  intent: { intent: string; entities: Record<string, unknown> }
  report: AnalysisReport | null
  tool_results: Array<{
    success: boolean
    tool: string
    record_count: number
    empty_result?: boolean
    error?: { code: string; message: string } | null
  }>
  error: { code: string; message: string } | null
  termination_reason: string | null
  policy_version: string
  trace_events: TraceEvent[]
}

type SuiteRun = {
  case_id: string
  title: string
  query: string
  task_id: string
  result: RunResult
}

type Suite = {
  policy_version: string
  intent_recognizer: string
  persistence: string
  tools: string[]
  notes: string[]
  runs: SuiteRun[]
}

const suite = suiteJson as Suite

function StatusPill({ status }: { status: string }) {
  const ok = status === 'completed' || status === 'success'
  const bad = status === 'tool_failed' || status === 'failed' || status === 'not_implemented'
  const color = ok
    ? 'text-[var(--ok)] border-[var(--ok)]/40'
    : bad
      ? 'text-[var(--bad)] border-[var(--bad)]/40'
      : 'text-[var(--warn)] border-[var(--warn)]/40'
  return (
    <span className={`mono inline-flex border px-2 py-0.5 text-xs uppercase ${color}`}>
      {status}
    </span>
  )
}

export default function Demo03Week3AgentLab() {
  const [selectedId, setSelectedId] = useState(suite.runs[0]?.case_id ?? '')
  const selected = useMemo(
    () => suite.runs.find((run) => run.case_id === selectedId) ?? suite.runs[0],
    [selectedId],
  )
  const result = selected?.result

  return (
    <div className="flex min-w-0 max-w-full flex-col gap-8 overflow-x-hidden">
      <header className="rise border-b border-[var(--line)] pb-6">
        <h1 className="text-3xl font-semibold tracking-tight text-[var(--foam)] sm:text-4xl">
          Agent System Lab
        </h1>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-[var(--muted)]">
          Week 03 Phase 6 static view of a real CLI run: session, rule intent,
          mock CRM tools, local RAG search, mock SEO page analysis, and Agent
          Trace. Sample data only. This page does not publish evaluation
          percentages, live rankings, or search volume.
        </p>
      </header>

      <section className="rise rise-delay-1 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ['Policy', suite.policy_version],
          ['Intent', suite.intent_recognizer],
          ['Persistence', suite.persistence],
          ['Cases', String(suite.runs.length)],
          ['Tools', String(suite.tools.length)],
        ].map(([label, value]) => (
          <div
            key={label}
            className="border border-[var(--line)] bg-[var(--panel)]/70 p-3"
          >
            <div className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
              {label}
            </div>
            <div className="mono mt-2 text-sm text-[var(--foam)]">{value}</div>
          </div>
        ))}
      </section>

      <section className="rise rise-delay-2 grid min-w-0 gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="min-w-0 border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
          <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
            Recorded runs
          </h2>
          <div className="mt-4 space-y-2">
            {suite.runs.map((run) => {
              const active = selected?.case_id === run.case_id
              return (
                <button
                  key={run.case_id}
                  type="button"
                  onClick={() => setSelectedId(run.case_id)}
                  className={`flex w-full items-center justify-between border px-3 py-2 text-left transition ${
                    active
                      ? 'border-[var(--copper)] bg-[var(--ink)]'
                      : 'border-[var(--line)] bg-[var(--panel)]/40 hover:border-[var(--copper)]/60'
                  }`}
                >
                  <div>
                    <div className="mono text-sm text-[var(--foam)]">{run.case_id}</div>
                    <div className="text-xs text-[var(--muted)]">{run.title}</div>
                  </div>
                  <StatusPill status={run.result.termination_reason ?? 'unknown'} />
                </button>
              )
            })}
          </div>
        </div>

        <div className="min-w-0 border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
          {selected && result ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-2xl font-medium">{selected.case_id}</h2>
                <StatusPill status={result.termination_reason ?? 'unknown'} />
              </div>
              <p className="text-sm text-[var(--muted)]">{selected.query}</p>
              <p className="mono break-all text-xs text-[var(--muted)]">
                intent={result.intent.intent} · session={result.session_id} ·
                trace={result.trace_id}
              </p>
              {result.error ? (
                <p className="text-sm text-[var(--bad)]">
                  {result.error.code}: {result.error.message}
                </p>
              ) : null}
              {result.report ? (
                <>
                  <p className="text-sm text-[var(--foam)]/90">{result.report.conclusion}</p>
                  <div>
                    <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                      Evidence
                    </h3>
                    <ul className="mt-2 space-y-2 text-sm">
                      {result.report.evidence.map((item) => (
                        <li
                          key={`${item.source_tool}-${item.claim}`}
                          className="border border-[var(--line)] px-3 py-2"
                        >
                          <div className="mono text-xs text-[var(--copper)]">
                            {item.source_tool} {item.record_ids.join(', ') || '∅'}
                          </div>
                          <div className="mt-1 text-[var(--foam)]/90">{item.claim}</div>
                        </li>
                      ))}
                    </ul>
                  </div>
                  {result.report.uncertainties.length > 0 ? (
                    <div>
                      <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                        Uncertainties
                      </h3>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[var(--muted)]">
                        {result.report.uncertainties.map((note) => (
                          <li key={note}>{note}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </>
              ) : (
                <p className="text-sm text-[var(--muted)]">No analysis report for this case.</p>
              )}
              <div>
                <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                  Tool results
                </h3>
                <pre className="mono mt-2 max-w-full overflow-x-auto border border-[var(--line)] bg-[var(--ink)] p-3 text-xs text-[var(--foam)]">
                  {JSON.stringify(result.tool_results, null, 2)}
                </pre>
              </div>
              <div>
                <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--muted)]">
                  Trace events
                </h3>
                <pre className="mono mt-2 max-h-64 max-w-full overflow-auto border border-[var(--line)] bg-[var(--ink)] p-3 text-xs text-[var(--foam)]">
                  {JSON.stringify(result.trace_events, null, 2)}
                </pre>
              </div>
            </div>
          ) : (
            <p className="text-[var(--muted)]">No run selected.</p>
          )}
        </div>
      </section>

      <section className="border border-[var(--line)] bg-[var(--panel)]/55 p-4 sm:p-5">
        <h2 className="text-sm font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
          Notes from the recorded run
        </h2>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-[var(--muted)]">
          {suite.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
        <pre className="mono mt-4 max-w-full overflow-x-auto whitespace-pre-wrap break-words text-xs leading-relaxed text-[var(--foam)]/90">
          {reportMd}
        </pre>
      </section>
    </div>
  )
}
