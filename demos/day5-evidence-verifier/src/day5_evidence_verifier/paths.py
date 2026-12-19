from __future__ import annotations

import sys
from pathlib import Path

DAY5_ROOT = Path(__file__).resolve().parents[2]
REPO_DEMOS = DAY5_ROOT.parent
DEMO02_SRC = REPO_DEMOS / "02-crm-multi-tool-eval" / "src"
DAY4_SRC = REPO_DEMOS / "day4-trace-reward" / "src"
ARTIFACTS = DAY5_ROOT / "artifacts"
REPORTS_DIR = ARTIFACTS / "reports"
TRACES_DIR = ARTIFACTS / "traces"


def ensure_import_paths() -> None:
    for src in (str(DEMO02_SRC), str(DAY4_SRC)):
        if src not in sys.path:
            sys.path.insert(0, src)
