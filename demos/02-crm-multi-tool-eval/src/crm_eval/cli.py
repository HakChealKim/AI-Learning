from __future__ import annotations

import argparse
import json

from crm_eval.agent.loop import run_agent
from crm_eval.evaluation.dataset import get_task
from crm_eval.schemas import tool_json_schemas


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CRM multi-tool eval agent")
    parser.add_argument("--task", help="Eval task id E001-E032")
    parser.add_argument("--schemas", action="store_true", help="Print tool JSON schemas")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.schemas:
        print(json.dumps(tool_json_schemas(), indent=2, ensure_ascii=False))
        return
    if not args.task:
        parser.error("Provide --task E00x or --schemas")

    task = get_task(args.task)
    result = run_agent(
        task_id=task.task_id,
        intent=task.intent,
        customer_id=task.customer_id,
        fault_pack=task.fault_pack,
        order_start=task.order_start,
        order_end=task.order_end,
        opportunity_status=task.opportunity_status,
        min_order_total_for_opps=task.min_order_total_for_opps,
        expected_facts=dict(task.expected_facts),
    )
    if args.json:
        print(
            json.dumps(
                {
                    "task_id": result.task_id,
                    "outcome": result.outcome.value,
                    "summary": result.summary,
                    "calls": [c.model_dump() for c in result.selected_calls],
                    "error_type": result.error_type,
                    "trace_id": result.trace_id,
                    "verification": {
                        "passed": result.verification.passed if result.verification else None,
                        "facts": result.verification.facts if result.verification else {},
                        "evidence_map": result.verification.evidence_map
                        if result.verification
                        else {},
                        "checks": result.verification.checks if result.verification else {},
                        "unsupported_claims": result.verification.unsupported_claims
                        if result.verification
                        else [],
                    },
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(f"[{result.outcome.value}] {result.summary}")
        print(f"steps={result.steps_used} trace={result.trace_id}")


if __name__ == "__main__":
    main()
