"""Generate structured failure diagnosis reports from Trace evidence only."""

from __future__ import annotations

from typing import Any

import yaml

from crm_agent.observability.trace_store import TraceStore
from crm_agent.schemas import AnalysisResult, ErrorType, EventType, Status


def analyze_failure(result: AnalysisResult) -> dict[str, Any]:
    """Build a diagnosis document grounded in persisted Trace events."""
    store = TraceStore()
    events = store.load(result.trace_id)
    failed = [
        e
        for e in events
        if e.status == Status.FAILED and e.event_type in {EventType.TOOL_RESULT, EventType.VALIDATION}
    ]

    evidence = [
        {
            "trace_id": e.trace_id,
            "step": e.step,
            "tool": e.tool_name,
            "error_type": e.error_type.value if e.error_type else None,
            "attempt": e.attempt,
            "error_message": e.error_message,
        }
        for e in failed
    ]

    primary = failed[0] if failed else None
    error_type = (
        result.error_type
        or (primary.error_type if primary else None)
        or ErrorType.UNKNOWN
    )

    root_cause, targeted_fix, impact = _map_fix(error_type, primary)

    report = {
        "task_id": result.task_id,
        "outcome": result.outcome.value,
        "failure_evidence": evidence,
        "root_cause": root_cause,
        "targeted_fix": targeted_fix,
        "predicted_impact": impact,
        "verification": {
            "status": "pending",
            "regression_test_required": True,
        },
    }
    return report


def _map_fix(
    error_type: ErrorType, primary: Any
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    tool = getattr(primary, "tool_name", None) or "unknown"

    if error_type == ErrorType.TIMEOUT:
        root = {
            "category": "middleware",
            "description": "Transient timeout observed; ensure retry covers timeout",
        }
        fix = {
            "component": "middleware/retry.py",
            "change": "Keep timeout in retryable_errors with bounded max_retries",
        }
        impact = {
            "expected_to_improve": ["T005", "T010"],
            "regression_risks": [
                "Average latency may increase",
                "Retry may increase MCP request volume",
            ],
        }
    elif error_type == ErrorType.VALIDATION_ERROR:
        root = {
            "category": "schema",
            "description": f"Invalid arguments rejected for {tool}",
        }
        fix = {
            "component": "middleware/validation.py",
            "change": "Surface field-level errors; do not retry validation_error",
        }
        impact = {
            "expected_to_improve": ["T006", "T007"],
            "regression_risks": [
                "Overly strict schema may reject borderline inputs",
            ],
        }
    elif error_type == ErrorType.PERMISSION_ERROR:
        root = {
            "category": "authorization",
            "description": f"Permission denied for {tool}",
        }
        fix = {
            "component": "agent.py",
            "change": "Stop on permission_error and report clearly",
        }
        impact = {
            "expected_to_improve": ["T009"],
            "regression_risks": ["No automatic recovery without credential fix"],
        }
    elif error_type == ErrorType.NOT_FOUND:
        root = {
            "category": "data",
            "description": "Referenced customer/resource does not exist",
        }
        fix = {
            "component": "tools/customer.py",
            "change": "Return explicit not_found; never invent missing records",
        }
        impact = {
            "expected_to_improve": ["T008"],
            "regression_risks": [],
        }
    else:
        root = {
            "category": "unknown",
            "description": "Insufficient evidence for a precise root cause",
        }
        fix = {
            "component": "observability/trace.py",
            "change": "Capture richer failure evidence before proposing a fix",
        }
        impact = {
            "expected_to_improve": [],
            "regression_risks": ["Blind changes without evidence"],
        }

    return root, fix, impact


def write_report(report: dict[str, Any], path: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(report, handle, sort_keys=False, allow_unicode=True)
