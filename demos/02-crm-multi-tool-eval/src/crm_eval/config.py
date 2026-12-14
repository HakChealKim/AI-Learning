from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
ARTIFACTS_DIR = ROOT / "artifacts"


def load_eval_config() -> dict[str, Any]:
    with (CONFIG_DIR / "eval.yaml").open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError("eval.yaml must be a mapping")
    return data


def resolve_fault_pack(name: str | None) -> list[dict[str, Any]]:
    if not name:
        return []
    packs = load_eval_config().get("fault_packs") or {}
    if name not in packs:
        raise KeyError(f"Unknown fault pack: {name}")
    return deepcopy(packs[name])
