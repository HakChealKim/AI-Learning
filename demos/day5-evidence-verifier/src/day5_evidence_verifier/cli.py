from __future__ import annotations

import argparse
import json
import sys

from day5_evidence_verifier.paths import ARTIFACTS, ensure_import_paths
from day5_evidence_verifier.runner import DEFAULT_TASKS, run_suite, run_task


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Day5: structured evidence report + claim/record_id verifier"
    )
    parser.add_argument("--task", action="append", dest="tasks", help="Task id (repeatable)")
    parser.add_argument(
        "--negative",
        choices=["missing_record_ids", "unsupported"],
        help="Inject a failing report to show verifier catch",
    )
    parser.add_argument("--suite", action="store_true", help="Run default Day5 suite")
    args = parser.parse_args(argv)

    ensure_import_paths()

    if args.suite or not args.tasks:
        suite = run_suite(args.tasks or list(DEFAULT_TASKS))
        _print_suite(suite)
        index_path = ARTIFACTS / "day5_suite.json"
        ARTIFACTS.mkdir(parents=True, exist_ok=True)
        slim = {
            "average_evidence_coverage": suite["average_evidence_coverage"],
            "runs": [
                {
                    "task_id": r["task_id"],
                    "trace_id": r["trace_id"],
                    "passed": r["verification"]["passed"],
                    "evidence_coverage": r["verification"]["evidence_coverage"],
                    "unsupported": r["verification"]["unsupported_claims"],
                    "report_path": r.get("report_path"),
                    "jsonl_path": r.get("jsonl_path"),
                    "reward_total": r["reward"]["total"],
                    "evidence_completeness": r["reward"]["evidence_completeness"],
                }
                for r in suite["runs"]
            ],
            "negatives": [
                {
                    "task_id": r["task_id"],
                    "negative": r["negative"],
                    "passed": r["verification"]["passed"],
                    "unsupported": r["verification"]["unsupported_claims"],
                    "report_path": r.get("report_path"),
                }
                for r in suite["negatives"]
            ],
        }
        index_path.write_text(json.dumps(slim, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"suite_index: {index_path}")
        return

    for tid in args.tasks:
        result = run_task(tid, negative=args.negative)
        v = result["verification"]
        print(
            f"[{tid}] verifier_passed={v['passed']} "
            f"coverage={v['evidence_coverage']} "
            f"confidence={result['report']['confidence']}"
        )
        print(f"  conclusion: {result['report']['conclusion']}")
        print(f"  unsupported: {v['unsupported_claims']}")
        print(f"  report: {result.get('report_path')}")
        print(f"  jsonl: {result.get('jsonl_path')}")
        print(json.dumps(result["report"], ensure_ascii=False, indent=2))


def _print_suite(suite: dict) -> None:
    print(f"average_evidence_coverage={suite['average_evidence_coverage']}")
    for r in suite["runs"]:
        v = r["verification"]
        print(
            f"[{r['task_id']}] passed={v['passed']} coverage={v['evidence_coverage']} "
            f"empty_vs_failure={v['empty_vs_failure']} "
            f"reward={r['reward']['total']} evidence_dim={r['reward']['evidence_completeness']}"
        )
        print(f"  report={r.get('report_path')}")
    print("negatives:")
    for r in suite["negatives"]:
        print(
            f"  [{r['task_id']}/{r['negative']}] passed={r['verification']['passed']} "
            f"unsupported={r['verification']['unsupported_claims']}"
        )


if __name__ == "__main__":
    main(sys.argv[1:])
