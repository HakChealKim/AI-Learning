"""Configurable, repeatable fault injection for simulated MCP tools."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from crm_agent.schemas import ErrorType, ToolError


class FaultInjector:
    """Inject timeouts / permission errors based on per-tool attempt counts."""

    def __init__(self, scenarios: list[dict[str, Any]] | None = None) -> None:
        self.scenarios = scenarios or []
        self._attempts: dict[str, int] = defaultdict(int)
        self.enabled = bool(self.scenarios)

    def reset(self) -> None:
        self._attempts.clear()

    def maybe_raise(self, tool_name: str, args: dict[str, Any]) -> None:
        if not self.enabled:
            return

        self._attempts[tool_name] += 1
        attempt = self._attempts[tool_name]

        for scenario in self.scenarios:
            if scenario.get("tool_name") != tool_name:
                continue

            error_type = ErrorType(scenario["error_type"])

            # Validation faults are applied by mutating args before validation
            # in the runtime; skip here.
            if error_type == ErrorType.VALIDATION_ERROR:
                continue

            fail_n = int(scenario.get("fail_first_n_attempts", 1))
            if attempt <= fail_n:
                if error_type == ErrorType.TIMEOUT:
                    raise ToolError(
                        ErrorType.TIMEOUT,
                        "Tool execution timed out",
                        retryable=True,
                    )
                if error_type == ErrorType.PERMISSION_ERROR:
                    raise ToolError(
                        ErrorType.PERMISSION_ERROR,
                        "Permission denied for tool call",
                        retryable=False,
                    )
                if error_type == ErrorType.CONNECTION_ERROR:
                    raise ToolError(
                        ErrorType.CONNECTION_ERROR,
                        "Connection error talking to MCP tool",
                        retryable=True,
                    )
                raise ToolError(
                    error_type,
                    f"Injected fault: {error_type.value}",
                    retryable=False,
                )

    def corrupt_args_if_needed(
        self, tool_name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        """Optionally corrupt args to trigger validation_error scenarios."""
        mutated = dict(args)
        for scenario in self.scenarios:
            if scenario.get("tool_name") != tool_name:
                continue
            if scenario.get("error_type") != ErrorType.VALIDATION_ERROR.value:
                continue
            field = scenario.get("invalid_field", "start_date")
            mutated[field] = scenario.get("invalid_value", "not-a-date")
        return mutated
