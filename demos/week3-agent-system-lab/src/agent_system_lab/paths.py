from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS_DIR = ROOT / "artifacts"
TRACES_DIR = ARTIFACTS_DIR / "traces"
REPORTS_DIR = ARTIFACTS_DIR / "reports"
EVALUATIONS_DIR = ARTIFACTS_DIR / "evaluations"
DEFAULT_SQLITE = ARTIFACTS_DIR / "sessions" / "phase1.sqlite"
