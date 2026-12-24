"""Read-only loader for the demo02 32-task gold set."""

from __future__ import annotations

import sys
from pathlib import Path

DEMO02_SRC = Path(__file__).resolve().parents[4] / "02-crm-multi-tool-eval" / "src"
if str(DEMO02_SRC) not in sys.path:
    sys.path.insert(0, str(DEMO02_SRC))

from crm_eval.evaluation.dataset import DATASET_VERSION, EVAL_DATASET, EvalTask, get_task

__all__ = ["DATASET_VERSION", "EVAL_DATASET", "EvalTask", "get_task"]
