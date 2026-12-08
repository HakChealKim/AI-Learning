"""Load YAML configuration for agent, retry, and fault injection."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
ARTIFACTS_DIR = ROOT / "artifacts"


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config {path} must be a mapping")
    return data


def load_agent_config() -> dict[str, Any]:
    return _load_yaml(CONFIG_DIR / "agent.yaml")


def load_retry_config() -> dict[str, Any]:
    return _load_yaml(CONFIG_DIR / "retry.yaml")["retry"]


def resolve_fault_scenarios(
    pack_name: str | None = None,
    *,
    override_scenarios: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return fault injection scenarios for a named pack or explicit override."""
    if override_scenarios is not None:
        return deepcopy(override_scenarios)

    cfg = load_agent_config()
    if not pack_name:
        scenarios = cfg.get("fault_injection", {}).get("scenarios") or []
        return deepcopy(scenarios)

    packs = cfg.get("scenario_packs") or {}
    if pack_name not in packs:
        raise KeyError(f"Unknown scenario pack: {pack_name}")
    return deepcopy(packs[pack_name])
