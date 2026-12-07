from crm_agent.middleware.retry import RetryPolicy, with_retry
from crm_agent.schemas import ErrorType, ToolError


def test_timeout_is_retried_then_succeeds():
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise ToolError(ErrorType.TIMEOUT, "timeout")
        return "ok"

    policy = RetryPolicy(
        max_retries=2,
        initial_delay_ms=1,
        max_delay_ms=1,
        exponential_backoff=False,
        retryable_errors=("timeout",),
    )
    result = with_retry(flaky, policy=policy, sleep=lambda _: None)
    assert result == "ok"
    assert attempts["n"] == 2


def test_validation_error_is_not_retried():
    attempts = {"n": 0}

    def always_bad():
        attempts["n"] += 1
        raise ToolError(
            ErrorType.VALIDATION_ERROR, "bad date", retryable=False
        )

    policy = RetryPolicy(
        max_retries=3,
        initial_delay_ms=1,
        max_delay_ms=1,
        retryable_errors=("timeout",),
    )
    try:
        with_retry(always_bad, policy=policy, sleep=lambda _: None)
        assert False, "expected ToolError"
    except ToolError as exc:
        assert exc.error_type == ErrorType.VALIDATION_ERROR
    assert attempts["n"] == 1
