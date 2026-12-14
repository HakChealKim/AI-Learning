from crm_eval.evaluation.dataset import EVAL_DATASET
from crm_eval.evaluation.runner import run_suite


def test_dataset_has_at_least_30_tasks():
    assert len(EVAL_DATASET) >= 30
    cats = {t.category for t in EVAL_DATASET}
    assert cats >= {"single", "dual", "triple", "dynamic", "failure"}


def test_full_suite_passes():
    suite = run_suite(name="pytest_suite")
    metrics = suite["metrics"]
    assert metrics["total_tasks"] == len(EVAL_DATASET)
    assert metrics["failed_tasks"] == []
    assert metrics["task_success_rate"] == 1.0
    assert metrics["tool_selection_accuracy"] == 1.0
    assert metrics["parameter_accuracy"] == 1.0
