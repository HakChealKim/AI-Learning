from __future__ import annotations

import argparse
import json
import sys

from day6_baseline_matrix.matrix import TASK_IDS, run_matrix, write_reports
from day6_baseline_matrix.paths import ensure_import_paths
from day6_baseline_matrix.policies import get_selector


def run_agent(policy: str = "rules", task_id: str = "E017", **kwargs):
    """
    Unified entry reserved for later policies.

    policy:
      - prompt: Prompt-only baseline
      - rules: ReactivePolicy + Day5 verifier
      - sft / rl / single_task_rl / multi_task_rl: reserved, not implemented
    """
    ensure_import_paths()
    get_selector(policy)  # validates policy name / reserved error
    from day6_baseline_matrix.matrix import run_one

    return run_one(task_id, policy)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Day6 Prompt-only vs rules baseline matrix")
    parser.add_argument("--policy", choices=["prompt", "rules", "sft", "rl"], default=None)
    parser.add_argument("--task", default="E017")
    args = parser.parse_args(argv)

    ensure_import_paths()
    if args.policy:
        if args.policy in {"sft", "rl"}:
            try:
                get_selector(args.policy)
            except NotImplementedError as exc:
                print(str(exc))
                return
        row = run_agent(policy=args.policy, task_id=args.task)
        print(json.dumps(row, ensure_ascii=False, indent=2))
        return

    suite = run_matrix(TASK_IDS)
    paths = write_reports(suite)
    pm, rm = suite["prompt"]["metrics"], suite["rules"]["metrics"]
    print(f"tasks={len(TASK_IDS)}")
    print(
        f"prompt  success={pm['task_success_rate']:.1%} select={pm['tool_selection_accuracy']:.1%} "
        f"param={pm['parameter_accuracy']:.1%} evidence={pm['evidence_coverage']:.1%} "
        f"calls={pm['average_tool_calls']:.2f}"
    )
    print(
        f"rules   success={rm['task_success_rate']:.1%} select={rm['tool_selection_accuracy']:.1%} "
        f"param={rm['parameter_accuracy']:.1%} evidence={rm['evidence_coverage']:.1%} "
        f"calls={rm['average_tool_calls']:.2f}"
    )
    print(f"json={paths['json']}")
    print(f"markdown={paths['markdown']}")


if __name__ == "__main__":
    main(sys.argv[1:])
