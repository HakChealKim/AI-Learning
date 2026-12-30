from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
FIXTURES_DIR = ROOT / "fixtures"
ARTIFACTS_DIR = ROOT / "artifacts"
INDEX_DIR = ARTIFACTS_DIR / "indexes"
REPORTS_DIR = ARTIFACTS_DIR / "reports"
EVALUATIONS_DIR = ARTIFACTS_DIR / "evaluations"
TRACES_DIR = ARTIFACTS_DIR / "traces"
BENCHMARK_PATH = FIXTURES_DIR / "benchmark" / "crm_retrieval_v1.json"
KEYWORDS_PATH = CONFIG_DIR / "keywords.yaml"
RETRIEVAL_CONFIG_PATH = CONFIG_DIR / "retrieval.yaml"
