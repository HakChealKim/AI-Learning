from __future__ import annotations

import argparse
import json
import sys

from day4_trace_reward.paths import ensure_crm_eval_on_path
from day4_trace_reward.runner import run_many, run_task


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Day4: emit multi-turn JSONL traces + decomposable rewards"
    )
    parser.add_argument(
        "--task",
        action="append",
        dest="tasks",
        help="Task id (repeatable). Default: E015 E017",
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=None,
        help="Override agent max steps / turns",
    )
    parser.add_argument(
        "--print-rows",
        action="store_true",
        help="Print full JSONL rows to stdout",
    )
    args = parser.parse_args(argv)

    ensure_crm_eval_on_path()
    tasks = args.tasks or ["E015", "E017"]

    results = []
    for tid in tasks:
        result = run_task(tid, max_turns=args.max_turns)
        results.append(result)
        print(
            f"[{tid}] termination={result['termination_reason']} "
            f"reward_total={result['reward']['total']} "
            f"steps={result['steps']}"
        )
        print(f"  jsonl: {result.get('jsonl_path')}")
        print(f"  summary: {result.get('summary_path')}")
        comps = result["reward"]
        print(
            "  components: "
            f"task={comps['task_correctness']} "
            f"tool={comps['tool_param_legality']} "
            f"evidence={comps['evidence_completeness']} "
            f"perm={comps['permission_safety']} "
            f"cost={comps['cost_efficiency']} "
            f"invalid_pen={comps['invalid_call_penalty']} "
            f"max_turns_pen={comps['max_turns_penalty']}"
        )
        if args.print_rows:
            for row in result["rows"]:
                print(json.dumps(row, ensure_ascii=False))

    # Machine-readable index for the run
    index = [
        {
            "task_id": r["task_id"],
            "trace_id": r["trace_id"],
            "termination_reason": r["termination_reason"],
            "reward_total": r["reward"]["total"],
            "jsonl_path": r.get("jsonl_path"),
            "summary_path": r.get("summary_path"),
        }
        for r in results
    ]
    print(json.dumps({"runs": index}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
