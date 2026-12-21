# CRM Agent AHE Lab (LangChain Learning Demo)

Minimal **Agentic Harness Engineering** closed loop for a CRM customer-analysis Agent:

**execute → observe (Trace) → diagnose → targeted fix → regression eval**

This repo implements the MVP from `CRM-Agent-AHE-Exercise.md` with **LangChain StructuredTools** and a **deterministic planner** so the 10-task eval suite runs without an LLM API key.

## What you can do

1. Call three simulated MCP tools: `customer.get_profile`, `order.list`, `opportunity.list`
2. Inject faults (timeout / invalid date / permission denied)
3. Retry only retryable errors with a bounded policy
4. Persist JSONL traces under `artifacts/traces/`
5. Run fixed tasks T001–T010, emit diagnosis YAML, and compare before/after metrics

## Web playground

Published app shell with a **demo registry** (`web/src/demos/registry.ts`):

- Week 01: interactive AHE harness playground
- Week 02: online baseline eval viewer (metrics, trajectories, report)
- Week 03: static Phase 1 Agent System Lab artifacts (session, intent, three tools, trace)

Add a weekly demo by creating `DemoNN*.tsx` and appending one entry to the registry.

```bash
cd web
npm install
npm run dev
```


## Quick start (Python lab)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Single task
python -m crm_agent.agent --task T004

# Baseline evaluation (10 tasks)
python -m crm_agent.evaluation.evaluator --baseline

# Regression demo: disable timeout retry → detect regressions → rollback
python -m crm_agent.evaluation.evaluator --compare

pytest
```


Optional SiliconFlow LLM mode (OpenAI-compatible). Deterministic `--task` / eval still need no key:

```bash
cp .env.example .env
# set SILICONFLOW_API_KEY=...  (default model: Pro/deepseek-ai/DeepSeek-R1)

# Stream raw chat (same pattern as SiliconFlow docs)
python -m crm_agent.agent --prompt "推理模型会给市场带来哪些新的机会" --stream

# CRM tools + model (may vary by model tool-calling support)
python -m crm_agent.agent --prompt "Summarize CUST-001 orders and opportunities"
```

## Layout

```text
config/                 # agent + retry + fault scenario packs
src/crm_agent/
  agent.py              # deterministic runner (+ optional LLM tools)
  planner.py            # task intent → tool sequence
  tools/                # simulated MCP tools as LangChain StructuredTools
  middleware/           # validation, fault injection, retry
  observability/        # TraceEvent + JSONL store
  evaluation/           # fixed dataset, metrics, diagnosis, compare
artifacts/              # traces, reports, evaluations
tests/
```

## Fixed eval tasks

| ID | Scenario | Expected |
|----|----------|----------|
| T001 | Profile | success |
| T002 | Orders | success |
| T003 | Opportunities | success |
| T004 | Composite summary | success |
| T005 | Order timeout once | retry → success |
| T006 | Invalid date | validation_error, no retry |
| T007 | Inverted date range | validation_error |
| T008 | Missing customer | not_found |
| T009 | Permission denied | permission_error, no retry |
| T010 | Composite + timeout | recover (or degrade) |

## AHE answers (MVP)

1. **Where failures come from**: in this harness they are mostly **tool execution / validation**, not planner mistakes (the planner is deterministic).
2. **Timeout retry**: enabling timeout retries recovers T005/T010; disabling them regresses those tasks and raises pass-rate drop (see `--compare` report). Latency rises slightly due to retries.
3. **Why validation ≠ timeout retry**: validation errors are deterministic; retrying the same bad args wastes budget and can amplify bad traffic.
4. **Partial MCP outage**: for composite analyze, optional tools can **degrade** with explicit `missing` evidence instead of inventing facts; required single-tool tasks should **fail clearly**.
5. **No fabricated facts**: summaries only use returned tool payloads; missing tools are listed in `missing` and called out in text.
6. **Avoid overfitting**: keep a versioned fixed set for regression, add a holdout set later, and change one harness variable per experiment.

## Notes

- Fake CRM data only (`CUST-001`, `CUST-002`); `CUST-999` is intentionally missing.
- Real MCP / Postgres traces are out of MVP scope; adapters can replace `tools/*` execute functions later without changing eval.
