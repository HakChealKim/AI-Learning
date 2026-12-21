"""LLM provider abstraction. Phase 1 default path does not call a model."""

from __future__ import annotations

from typing import Protocol


class LLMProvider(Protocol):
    def complete(self, *, messages: list[dict], schema: dict | None = None) -> str: ...

    @property
    def model_id(self) -> str: ...

    @property
    def provider_id(self) -> str: ...


class UnconfiguredLLMProvider:
    """Stand-in that refuses to invent model output."""

    provider_id = "unconfigured"
    model_id = "none"

    def complete(self, *, messages: list[dict], schema: dict | None = None) -> str:
        raise RuntimeError(
            "No LLM provider is configured. Phase 1 uses the rule-based intent recognizer."
        )
