import { useEffect, useState } from 'react'
import {
  DEMOS,
  getDemoById,
  readDemoIdFromHash,
  writeDemoIdToHash,
} from './demos/registry'

export default function App() {
  const [demoId, setDemoId] = useState(() =>
    typeof window === 'undefined' ? DEMOS[0].id : readDemoIdFromHash(),
  )
  const demo = getDemoById(demoId)
  const Active = demo.Component

  useEffect(() => {
    const onHash = () => setDemoId(readDemoIdFromHash())
    window.addEventListener('hashchange', onHash)
    writeDemoIdToHash(demoId)
    return () => window.removeEventListener('hashchange', onHash)
  }, [demoId])

  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-5 pb-16 pt-8 sm:px-8">
      <div className="rise border-b border-[var(--line)] pb-6">
        <p className="mono text-xs uppercase tracking-[0.22em] text-[var(--copper)]">
          AI-Learning · weekly demos
        </p>
        <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-3xl font-semibold tracking-tight text-[var(--foam)] sm:text-4xl">
              CRM Lab
            </h1>
            <p className="mt-2 max-w-xl text-sm text-[var(--muted)]">
              Switch weekly demos from the registry. New week = one page component +
              one registry entry.
            </p>
          </div>
          <nav className="flex flex-wrap gap-2" aria-label="Demo switcher">
            {DEMOS.map((entry) => {
              const active = entry.id === demo.id
              return (
                <button
                  key={entry.id}
                  type="button"
                  onClick={() => setDemoId(entry.id)}
                  className={`border px-3 py-2 text-left transition ${
                    active
                      ? 'border-[var(--copper)] bg-[var(--copper)] text-[var(--ink)]'
                      : 'border-[var(--line)] text-[var(--foam)] hover:border-[var(--copper)]'
                  }`}
                >
                  <div className="mono text-[10px] uppercase tracking-[0.16em] opacity-80">
                    Week {entry.week}
                  </div>
                  <div className="text-sm font-medium">{entry.title}</div>
                </button>
              )
            })}
          </nav>
        </div>
        <p className="mt-4 text-sm text-[var(--muted)]">{demo.blurb}</p>
      </div>

      <main className="mt-8 flex-1">
        <Active />
      </main>
    </div>
  )
}
