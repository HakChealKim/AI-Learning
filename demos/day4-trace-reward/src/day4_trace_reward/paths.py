from __future__ import annotations

import sys
from pathlib import Path

DAY4_ROOT = Path(__file__).resolve().parents[2]
DEMO02_SRC = DAY4_ROOT.parent / "02-crm-multi-tool-eval" / "src"
ARTIFACTS = DAY4_ROOT / "artifacts"
TRACES_DIR = ARTIFACTS / "traces"


def ensure_crm_eval_on_path() -> None:
    src = str(DEMO02_SRC)
    if src not in sys.path:
        sys.path.insert(0, src)
