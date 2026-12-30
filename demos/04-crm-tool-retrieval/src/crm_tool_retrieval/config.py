from __future__ import annotations

from functools import lru_cache
from typing import Any

import yaml

from crm_tool_retrieval.paths import KEYWORDS_PATH, RETRIEVAL_CONFIG_PATH


@lru_cache(maxsize=1)
def load_retrieval_config() -> dict[str, Any]:
    with RETRIEVAL_CONFIG_PATH.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data


@lru_cache(maxsize=1)
def load_keyword_dictionary() -> dict[str, list[str]]:
    with KEYWORDS_PATH.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    terms = data.get("terms") or {}
    return {str(k): [str(x) for x in (v or [])] for k, v in terms.items()}


def default_permissions() -> list[str]:
    cfg = load_retrieval_config()
    return list(cfg.get("default_permissions") or [])
