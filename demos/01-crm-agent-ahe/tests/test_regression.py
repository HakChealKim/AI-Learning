from crm_agent.evaluation.evaluator import evaluate_dataset
from crm_agent.evaluation.report import compare_metrics


def test_baseline_passes_all_ten_tasks():
    result = evaluate_dataset(name="pytest_baseline", write_diagnoses=False)
    assert result["metrics"].total_tasks == 10
    assert result["metrics"].failed_tasks == []
    assert result["metrics"].task_pass_rate == 1.0
    # Validation/permission failures must not be blindly retried.
    assert result["metrics"].invalid_retry_rate == 0.0


def test_compare_detects_regression_and_rollback():
    baseline = evaluate_dataset(name="pytest_cmp_baseline", write_diagnoses=False)
    broken = evaluate_dataset(
        name="pytest_cmp_broken",
        retry_overrides={"retryable_errors": ["connection_error"]},
        write_diagnoses=False,
    )
    restored = evaluate_dataset(name="pytest_cmp_restored", write_diagnoses=False)

    comparison = compare_metrics(baseline["metrics"], broken["metrics"])
    restore_cmp = compare_metrics(broken["metrics"], restored["metrics"])

    assert comparison.regression_count >= 1
    assert "T005" in comparison.regressions
    assert restored["metrics"].task_pass_rate >= broken["metrics"].task_pass_rate
    assert "T005" in restore_cmp.improvements
