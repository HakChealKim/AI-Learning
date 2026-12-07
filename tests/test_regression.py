from crm_agent.evaluation.evaluator import evaluate_dataset, run_compare_demo


def test_baseline_passes_all_ten_tasks():
    result = evaluate_dataset(name="pytest_baseline", write_diagnoses=False)
    assert result["metrics"].total_tasks == 10
    assert result["metrics"].failed_tasks == []
    assert result["metrics"].task_pass_rate == 1.0
    # Validation/permission failures must not be blindly retried.
    assert result["metrics"].invalid_retry_rate == 0.0


def test_compare_detects_regression_and_rollback():
    summary = run_compare_demo()
    assert summary["regression_count"] >= 1
    assert "T005" in summary["regressions_when_broken"]
    assert summary["restored_pass_rate"] >= summary["broken_pass_rate"]
    assert "T005" in summary["improvements_after_rollback"]
