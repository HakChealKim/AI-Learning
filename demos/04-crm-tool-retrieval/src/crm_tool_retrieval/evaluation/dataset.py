"""Week 4 retrieval benchmark loader. Independent of demo02 gold `2026-03-14.agentbench.v1`."""

from __future__ import annotations

import json
from typing import Any

from crm_tool_retrieval.paths import BENCHMARK_PATH

DATASET_VERSION = "2026-12-30.crm-retrieval.v1"


def load_benchmark() -> list[dict[str, Any]]:
    payload = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    if payload.get("dataset_version") != DATASET_VERSION:
        raise ValueError(
            f"benchmark version mismatch: {payload.get('dataset_version')} != {DATASET_VERSION}"
        )
    questions = list(payload.get("questions") or [])
    if len(questions) < 100:
        raise ValueError(f"benchmark must contain at least 100 questions, got {len(questions)}")
    return questions
