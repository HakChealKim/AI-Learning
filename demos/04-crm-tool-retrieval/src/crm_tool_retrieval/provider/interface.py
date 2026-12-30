"""MCP / CRM execution stays behind this interface. Retrieval does not call it."""

from __future__ import annotations

from typing import Any, Protocol


class ToolProvider(Protocol):
    source: str

    def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        ...
