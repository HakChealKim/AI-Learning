from __future__ import annotations

import sys
from pathlib import Path

DAY6_ROOT = Path(__file__).resolve().parents[2]
DEMOS = DAY6_ROOT.parent
DEMO02_SRC = DEMOS / "02-crm-multi-tool-eval" / "src"
DAY4_SRC = DEMOS / "day4-trace-reward" / "src"
DAY5_SRC = DEMOS / "day5-evidence-verifier" / "src"
ARTIFACTS = DAY6_ROOT / "artifacts"
REPORTS_DIR = ARTIFACTS / "reports"


def ensure_import_paths() -> None:
    for src in (str(DEMO02_SRC), str(DAY4_SRC), str(DAY5_SRC)):
        if src not in sys.path:
            sys.path.insert(0, src)
