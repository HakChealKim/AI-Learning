# CRM Multi-Tool Agent Evaluation Report

- Dataset: `2026-03-14.agentbench.v1`
- Run: `baseline` @ 2026-12-14T09:38:36.929550+00:00

## Metrics

| Metric | Value |
|--------|-------|
| Tool Selection Accuracy | 100.00% |
| Parameter Accuracy | 100.00% |
| Task Success Rate | 100.00% |
| Evidence Coverage | 100.00% |
| Average Tool Calls | 1.88 |
| Average Latency (ms) | 0.0 |
| Passed | 32/32 |

## Failed cases

_None_

## Optimization suggestions

1. Keep ReactivePolicy for regression; add LLM mode as a separate harness track.
2. Expand holdout tasks beyond the fixed 32 to avoid overfitting tool-selection rules.
3. When wiring real MCP, preserve schema + verifier; only replace tool executors.
4. Track Invalid Retry Rate alongside timeout recovery when enabling fault packs in LLM mode.
5. Strengthen verifier to reject any narrative claims not present in evidence_map.

