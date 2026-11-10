"""冻结协议的四路经验阈值拟合；Dev 只能验证，缺值不填零。"""

from __future__ import annotations

import math
from collections import Counter
from fractions import Fraction
from typing import Any

PATHS = ("rerank", "rrf", "lexical", "vector")


def validate_rows(rows: list[dict[str, Any]], split: str) -> None:
    identities = set()
    for row in rows:
        identity = (row["path"], row["query_id"])
        if identity in identities or row["split"] != split or row["path"] not in PATHS:
            raise ValueError("calibration_duplicate_query_or_wrong_split")
        identities.add(identity)
        value = row["score"]
        if value is not None and (type(value) not in {int, float} or not math.isfinite(value)):
            raise ValueError("calibration_score_not_finite")
        if row["support_label"] not in (0, 1, None):
            raise ValueError("calibration_support_label_invalid")
        if value is not None and row["actual_path"] != row["path"]:
            raise ValueError("calibration_contributing_score_is_not_actual_exit")


def predict(row: dict[str, Any], threshold: float | None, path: str) -> bool:
    score = row["score"]
    if threshold is None or score is None or row["status"] != "executed":
        return False
    if row.get("text_coverage", "complete") != "complete":
        return False
    return score <= threshold if path == "vector" else score >= threshold


def metrics(rows: list[dict[str, Any]], threshold: float | None, path: str) -> dict[str, Any]:
    positive = [r for r in rows if r["support_label"] == 1]
    negative = [r for r in rows if r["support_label"] == 0]
    tp = sum(predict(r, threshold, path) for r in positive)
    fp = sum(predict(r, threshold, path) for r in negative)
    unknown = sum(r["support_label"] is None for r in rows)
    # 未标注不删分母；没有可靠类别不能凭空填标签，整路禁止通过。
    return {
        "registered": len(rows),
        "positive": len(positive),
        "negative": len(negative),
        "unlabeled": unknown,
        "failed": sum(r["status"] != "executed" for r in rows),
        "true_positive": tp,
        "false_positive": fp,
        "true_positive_rate": tp / len(positive) if positive else None,
        "false_positive_rate": fp / len(negative) if negative else None,
        "denominator_preserved": len(positive) + len(negative) + unknown == len(rows),
    }


def scored_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    valid = [r for r in rows if r["score"] is not None and r["status"] == "executed"]
    return {
        "positive": sum(r["support_label"] == 1 for r in valid),
        "negative": sum(r["support_label"] == 0 for r in valid),
    }


def fit_train(rows: list[dict[str, Any]], calibration: Any) -> dict[str, Any]:
    validate_rows(rows, "train")
    output = {}
    for path in PATHS:
        selected = [r for r in rows if r["path"] == path]
        counts = scored_counts(selected)
        minimum = calibration.min_positive_negative_per_path.train
        base = {
            "path": path,
            "scored_counts": counts,
            "registered": len(selected),
            "fitted": False,
            "threshold": None,
            "dev_used_for_selection": False,
        }
        if (
            counts["positive"] < minimum.positive
            or counts["negative"] < minimum.negative
            or any(r["status"] != "executed" or r["support_label"] is None for r in selected)
        ):
            output[path] = {**base, "status": "insufficient_or_invalid_train_samples"}
            continue
        thresholds = [None, *sorted({r["score"] for r in selected if r["score"] is not None})]
        grid = []
        limit = Fraction(str(calibration.optimization_target.subject_to_train_fpr_max))
        for threshold in thresholds:
            result = metrics(selected, threshold, path)
            if Fraction(result["false_positive"], result["negative"]) <= limit:
                grid.append({"threshold": threshold, "metrics": result})

        def order(candidate: dict[str, Any], scoring_path: str = path) -> tuple:
            threshold = candidate["threshold"]
            strictness = (
                math.inf
                if threshold is None
                else (-threshold if scoring_path == "vector" else threshold)
            )
            result = candidate["metrics"]
            return (result["true_positive_rate"], -result["false_positive_rate"], strictness)

        winner = max(grid, key=order)
        output[path] = {
            **base,
            "fitted": True,
            "status": "train_threshold_frozen",
            "threshold": winner["threshold"],
            "reject_all": winner["threshold"] is None,
            "train_metrics": winner["metrics"],
            "grid": grid,
        }
    return {
        "paths": output,
        "fit_split": "train",
        "dev_used_for_selection": False,
        "fitted_paths": sum(r["fitted"] for r in output.values()),
    }


def validate_dev(
    rows: list[dict[str, Any]], frozen: dict[str, Any], calibration: Any
) -> dict[str, Any]:
    validate_rows(rows, "dev")
    output = {}
    for path in PATHS:
        selected = [r for r in rows if r["path"] == path]
        counts = scored_counts(selected)
        minimum = calibration.min_positive_negative_per_path.dev
        train = frozen["paths"][path]
        result = metrics(selected, train["threshold"], path)
        valid = (
            train["fitted"]
            and counts["positive"] >= minimum.positive
            and counts["negative"] >= minimum.negative
            and not result["failed"]
            and not result["unlabeled"]
        )
        passed = valid and (
            Fraction(result["false_positive"], result["negative"])
            <= Fraction(str(calibration.dev_pass_thresholds.false_positive_rate_max))
            and Fraction(result["true_positive"], result["positive"])
            >= Fraction(str(calibration.dev_pass_thresholds.true_positive_rate_min))
        )
        output[path] = {
            "scored_counts": counts,
            "metrics": result,
            "passed": passed,
            "threshold": train["threshold"],
            "threshold_changed_on_dev": False,
        }
    return {
        "paths": output,
        "passed": all(p["passed"] for p in output.values()),
        "validate_split": "dev",
        "actual_path_counts": dict(Counter(r["actual_path"] for r in rows)),
        "formal_acceptance": False,
    }
