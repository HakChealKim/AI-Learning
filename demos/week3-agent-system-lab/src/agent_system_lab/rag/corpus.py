"""Read-only loader for the local mock RAG/SEO corpus."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from agent_system_lab.paths import ROOT

CORPUS_PATH = ROOT / "fixtures" / "ragseo" / "corpus.json"
DATASET_VERSION = "2026-12-24.ragseo.v1"


@lru_cache(maxsize=1)
def load_corpus(path: str | None = None) -> dict[str, Any]:
    corpus_path = Path(path) if path else CORPUS_PATH
    payload = json.loads(corpus_path.read_text(encoding="utf-8"))
    if payload.get("dataset_version") != DATASET_VERSION:
        raise ValueError(f"unsupported ragseo dataset: {payload.get('dataset_version')}")
    return payload


def documents() -> list[dict[str, Any]]:
    return list(load_corpus()["documents"])


def pages() -> list[dict[str, Any]]:
    return list(load_corpus()["pages"])


def keywords() -> list[dict[str, Any]]:
    return list(load_corpus()["keywords"])


def page_by_id(page_id: str) -> dict[str, Any] | None:
    for item in pages():
        if item["page_id"] == page_id:
            return dict(item)
    return None


def keyword_by_id(keyword_id: str) -> dict[str, Any] | None:
    for item in keywords():
        if item["keyword_id"] == keyword_id:
            return dict(item)
    return None


def keyword_by_text(keyword: str) -> dict[str, Any] | None:
    needle = keyword.strip().lower()
    for item in keywords():
        if str(item["keyword"]).lower() == needle:
            return dict(item)
    return None
