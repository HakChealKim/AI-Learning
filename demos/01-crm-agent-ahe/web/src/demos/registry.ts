import type { ComponentType } from 'react'
import Demo01CrmAhe from './Demo01CrmAhe'
import Demo02MultiToolEval from './Demo02MultiToolEval'
import Demo03Week3AgentLab from './Demo03Week3AgentLab'

export type DemoEntry = {
  id: string
  week: string
  title: string
  blurb: string
  Component: ComponentType
}

/**
 * Weekly demo registry for the published CRM AHE Lab app.
 * To add a new week: create DemoNN*.tsx, then append one entry here.
 */
export const DEMOS: DemoEntry[] = [
  {
    id: '01-crm-ahe',
    week: '01',
    title: 'CRM AHE Lab',
    blurb: 'Harness loop: fault injection, retry, traces, regression compare.',
    Component: Demo01CrmAhe,
  },
  {
    id: '02-multi-tool-eval',
    week: '02',
    title: 'Multi-Tool Eval',
    blurb: 'AgentBench-style 32-task suite, verifier metrics, trajectories.',
    Component: Demo02MultiToolEval,
  },
  {
    id: '03-agent-system-lab',
    week: '03',
    title: 'Agent System Lab',
    blurb: 'Phase 6 recorded runs: CRM, mock RAG search, and mock SEO page analysis.',
    Component: Demo03Week3AgentLab,
  },
]

export function getDemoById(id: string | null | undefined): DemoEntry {
  return DEMOS.find((d) => d.id === id) ?? DEMOS[0]
}

export function readDemoIdFromHash(): string {
  const raw = window.location.hash.replace(/^#\/?/, '')
  if (raw.startsWith('demo/')) return raw.slice('demo/'.length)
  return DEMOS[0].id
}

export function writeDemoIdToHash(id: string) {
  const next = `#demo/${id}`
  if (window.location.hash !== next) {
    window.location.hash = next
  }
}
