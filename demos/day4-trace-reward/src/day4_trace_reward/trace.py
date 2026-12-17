"""Multi-turn trace records (§4.2) with redaction."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SENSITIVE_KEYS = {
    "token",
    "password",
    "secret",
    "api_key",
    "authorization",
    "access_key",
}


def redact_args(args: dict[str, Any] | None) -> dict[str, Any] | None:
    if args is None:
        return None
    out: dict[str, Any] = {}
    for key, value in args.items():
        if key.lower() in SENSITIVE_KEYS:
            out[key] = "***"
        elif isinstance(value, dict):
            out[key] = redact_args(value)
        else:
            out[key] = value
    return out


def summarize_state(
    *,
    intent: str,
    customer_id: str,
    has_profile: bool,
    has_orders: bool,
    has_opps: bool,
    stop_reason: str | None,
    errors: list[str],
) -> str:
    parts = [
        f"intent={intent}",
        f"customer={customer_id}",
        f"profile={'Y' if has_profile else 'N'}",
        f"orders={'Y' if has_orders else 'N'}",
        f"opps={'Y' if has_opps else 'N'}",
    ]
    if errors:
        parts.append("errors=" + ",".join(errors))
    if stop_reason:
        parts.append(f"stop={stop_reason}")
    return "; ".join(parts)


def make_step(
    *,
    trace_id: str,
    task_id: str,
    turn_index: int,
    policy_version: str,
    state_summary: str,
    action: str,
    tool_name: str | None,
    arguments: dict[str, Any] | None,
    observation: Any,
    reward: float,
    termination_reason: str | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "trace_id": trace_id,
        "task_id": task_id,
        "turn_index": turn_index,
        "policy_version": policy_version,
        "state": state_summary,
        "action": action,
        "tool_name": tool_name,
        "arguments": redact_args(arguments),
        "observation": observation,
        "reward": reward,
        "termination_reason": termination_reason,
    }
    if extra:
        row["extra"] = extra
    return row


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path
