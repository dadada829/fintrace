"""经验阈值的方向、严格并列、固定分母与 Train/Dev 隔离。"""

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.answer_m3_calibration import completed_training
from scripts.export_score_calibration import sha
from scripts.p3_adopted_protocol import ROOT, load_adopted
from scripts.p3_score_calibration import PATHS, fit_train, validate_dev, validate_rows


def test_resume_keeps_completed_training_on_the_same_candidate(tmp_path):
    cases = tmp_path / "cases.json"
    cases.write_text('{"cases": []}', encoding="utf-8")
    (tmp_path / "run.json").write_text(
        json.dumps(
            {
                "cases_sha256": sha(cases),
                "corpus_sha256": "corpus",
                "pipeline_sha256": "pipeline",
                "live": True,
            }
        ),
        encoding="utf-8",
    )
    rows = [
        {"query_id": "completed", "status": "executed"},
        {"query_id": "needs_recovery", "status": "failed"},
    ]
    (tmp_path / "train-scores.json").write_text(json.dumps(rows), encoding="utf-8")
    args = SimpleNamespace(cases=cases, resume_train_from=tmp_path)
    assert completed_training(args, "corpus", "pipeline") == {"completed": rows[0]}
    with pytest.raises(ValueError, match="frozen candidate and corpus"):
        completed_training(args, "corpus", "new-pipeline")
    cases.write_text('{"cases": [{}]}', encoding="utf-8")
    with pytest.raises(ValueError, match="frozen candidate and corpus"):
        completed_training(args, "corpus", "pipeline")


def policy():
    return load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json").calibration


def separated(split="train", count=20):
    rows = []
    for path in PATHS:
        for label in (0, 1):
            for index in range(count):
                score = (0.1 if label else 0.9) if path == "vector" else (0.9 if label else 0.1)
                rows.append(
                    {
                        "path": path,
                        "query_id": f"{split}-{label}-{index}",
                        "split": split,
                        "score": score,
                        "support_label": label,
                        "actual_path": path,
                        "status": "executed",
                    }
                )
    return rows


def test_train_thresholds_are_path_specific_and_dev_cannot_change_them():
    train = fit_train(separated(), policy())
    assert train["fitted_paths"] == 4
    assert train["paths"]["vector"]["threshold"] == 0.1
    assert all(train["paths"][p]["threshold"] == 0.9 for p in PATHS if p != "vector")
    original = copy.deepcopy(train)
    result = validate_dev(separated("dev", 10), train, policy())
    assert result["passed"] and train == original
    changed = separated("dev", 10)
    for row in changed:
        if row["support_label"] == 0:
            row["score"] = 0.01 if row["path"] == "vector" else 0.99
    failed = validate_dev(changed, train, policy())
    assert not failed["passed"] and train == original


def test_missing_negative_scores_are_not_imputed_and_minimum_is_not_relaxed():
    rows = separated()
    for row in rows:
        if row["support_label"] == 0 and row["query_id"].endswith("-19"):
            row.update(score=None, actual_path="none")
    result = fit_train(rows, policy())
    assert result["fitted_paths"] == 0
    assert all(p["scored_counts"]["negative"] == 19 for p in result["paths"].values())
    assert all(p["registered"] == 40 for p in result["paths"].values())


@pytest.mark.parametrize("fault", ["failed", "unlabeled"])
def test_failure_or_unlabeled_rows_preserve_population_and_prevent_acceptance(fault):
    train = fit_train(separated(), policy())
    rows = separated("dev", 11)
    for path in PATHS:
        row = next(r for r in rows if r["path"] == path)
        if fault == "failed":
            row.update(status="execution_error", score=None)
        else:
            row["support_label"] = None
    result = validate_dev(rows, train, policy())
    assert not result["passed"]
    assert all(p["metrics"]["registered"] == 22 for p in result["paths"].values())
    assert all(p["metrics"]["denominator_preserved"] for p in result["paths"].values())


def test_equal_scores_do_not_fabricate_a_separating_threshold():
    rows = separated()
    for row in rows:
        row["score"] = 0.5
    fitted = fit_train(rows, policy())
    assert all(p["reject_all"] for p in fitted["paths"].values())
    dev = separated("dev", 10)
    for row in dev:
        row["score"] = 0.5
    assert not validate_dev(dev, fitted, policy())["passed"]


@pytest.mark.parametrize("fault", ["duplicate", "dev_in_train", "nan", "contributing_only"])
def test_invalid_data_cannot_enter_train_fit(fault):
    rows = separated()
    if fault == "duplicate":
        rows.append(copy.deepcopy(rows[0]))
    elif fault == "dev_in_train":
        rows[0]["split"] = "dev"
    elif fault == "nan":
        rows[0]["score"] = float("nan")
    else:
        rows[0]["actual_path"] = "none"
    with pytest.raises(
        ValueError, match=r"duplicate_query_or_wrong_split|not_finite|not_actual_exit"
    ):
        validate_rows(rows, "train")
