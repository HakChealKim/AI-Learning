"""Bounded retry middleware with exponential backoff."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from crm_agent.config import load_retry_config
from crm_agent.schemas import ErrorType, ToolError


@dataclass
class RetryPolicy:
    max_retries: int = 2
    initial_delay_ms: int = 50
    max_delay_ms: int = 200
    exponential_backoff: bool = True
    total_budget_ms: int = 5000
    retryable_errors: tuple[str, ...] = ("timeout", "connection_error")

    @classmethod
    def from_config(cls, overrides: dict[str, Any] | None = None) -> RetryPolicy:
        cfg = load_retry_config()
        if overrides:
            cfg = {**cfg, **overrides}
        return cls(
            max_retries=int(cfg["max_retries"]),
            initial_delay_ms=int(cfg["initial_delay_ms"]),
            max_delay_ms=int(cfg["max_delay_ms"]),
            exponential_backoff=bool(cfg.get("exponential_backoff", True)),
            total_budget_ms=int(cfg.get("total_budget_ms", 5000)),
            retryable_errors=tuple(cfg.get("retryable_errors") or []),
        )

    def is_retryable(self, error: ToolError) -> bool:
        return error.error_type.value in self.retryable_errors and error.retryable

    def delay_ms(self, attempt: int) -> int:
        if not self.exponential_backoff:
            return self.initial_delay_ms
        delay = self.initial_delay_ms * (2 ** max(0, attempt - 1))
        return min(delay, self.max_delay_ms)


def with_retry(
    func: Callable[[], Any],
    *,
    policy: RetryPolicy,
    on_attempt: Callable[[int, Exception | None], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Execute func with bounded retries for retryable ToolErrors."""
    started = time.perf_counter()
    attempt = 0
    last_error: ToolError | None = None

    while True:
        attempt += 1
        try:
            if on_attempt:
                on_attempt(attempt, None)
            return func()
        except ToolError as exc:
            last_error = exc
            if on_attempt:
                on_attempt(attempt, exc)

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            can_retry = (
                policy.is_retryable(exc)
                and attempt <= policy.max_retries
                and elapsed_ms < policy.total_budget_ms
            )
            if not can_retry:
                raise

            delay = policy.delay_ms(attempt) / 1000.0
            sleep(delay)

    assert last_error is not None
    raise last_error
