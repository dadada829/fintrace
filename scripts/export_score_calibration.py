"""分两步拟合/验证并导出运行时校准；不调用模型，也不改变默认注册表。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.rag.calibration import (
    CalibrationArtifact,
    CalibrationBinding,
    CalibrationMetrics,
    TableRerankBinding,
)
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_score_calibration import fit_train, validate_dev


def load(path: Path):
    return json.loads(path.read_bytes())


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, value) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def metric_record(result: dict, counts: dict) -> dict:
    return CalibrationMetrics(
        **{
            key: result[key]
            for key in [
                "positive",
                "negative",
                "true_positive",
                "false_positive",
                "failed",
                "unlabeled",
            ]
        },
        scored_positive=counts["positive"],
        scored_negative=counts["negative"],
    ).model_dump()


def check_binding(rows: list[dict], binding: dict, path: str) -> None:
    for row in rows:
        if row.get("config_ref") != binding["config_ref"] or row.get("model") != binding["model"]:
            raise ValueError("评分样本与冻结模型、配置或语料身份不匹配")
        if row["path"] != path or not row.get("issuer_group"):
            raise ValueError("评分路径或发行人分组缺失")
        if row["status"] == "executed" and row.get("text_coverage") not in {
            "complete",
            "incomplete",
        }:
            raise ValueError("评分成功样本缺少所选原文的覆盖判定")


def fit(rows: list[dict], binding: dict, *, path: str, dataset_id: str, source_sha: str) -> dict:
    config = binding["config_ref"]
    binding_model = (
        TableRerankBinding if config.get("route") == "table_fallback" else CalibrationBinding
    )
    binding_model.model_validate(config)
    check_binding(rows, binding, path)
    policy = load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json").calibration
    return {
        "schema_version": "score-calibration-train-v1",
        "path": path,
        "binding": binding,
        "dataset_id": dataset_id,
        "rows_sha256": source_sha,
        "issuer_groups": sorted({row["issuer_group"] for row in rows}),
        "query_ids": sorted({row["query_id"] for row in rows}),
        "frozen": fit_train(rows, policy),
    }


def validate(
    rows: list[dict], train: dict, *, train_sha: str, dev_sha: str
) -> tuple[dict, dict | None]:
    path = train["path"]
    check_binding(rows, train["binding"], path)
    if {row["issuer_group"] for row in rows} & set(train["issuer_groups"]):
        raise ValueError("Train/Dev 发行人交叉，不能作为独立验证")
    if {row["query_id"] for row in rows} & set(train["query_ids"]):
        raise ValueError("Train/Dev 问题身份交叉")
    policy = load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json").calibration
    checked = validate_dev(rows, train["frozen"], policy)
    result = checked["paths"][path]
    report = {
        "schema_version": "score-calibration-validation-v1",
        "path": path,
        "passed": result["passed"],
        "result": result,
        "train_sha256": train_sha,
        "validation_sha256": dev_sha,
        "issuer_groups": sorted({row["issuer_group"] for row in rows}),
        "threshold_changed_on_dev": False,
    }
    fitted = train["frozen"]["paths"][path]
    if not result["passed"] or fitted["threshold"] is None:
        return report, None
    artifact = CalibrationArtifact.model_validate(
        {
            "schema_version": "score-calibration-artifact-v2",
            "gate_ref": "p3-calibration-gates-v2",
            "entries": [
                {
                    "scoring_path": path,
                    "model": train["binding"]["model"],
                    "threshold": fitted["threshold"],
                    "config_ref": train["binding"]["config_ref"],
                    "trained_on": train["dataset_id"],
                    "train_sha256": train_sha,
                    "validation_sha256": dev_sha,
                    "train": metric_record(fitted["train_metrics"], fitted["scored_counts"]),
                    "validation": metric_record(result["metrics"], result["scored_counts"]),
                }
            ],
        }
    )
    return report, artifact.model_dump(mode="json")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fitting = commands.add_parser("fit")
    fitting.add_argument("--rows", type=Path, required=True)
    fitting.add_argument("--binding", type=Path, required=True)
    fitting.add_argument("--path", choices=["rerank"], required=True)
    fitting.add_argument("--dataset-id", required=True)
    fitting.add_argument("--output", type=Path, required=True)
    checking = commands.add_parser("validate")
    checking.add_argument("--rows", type=Path, required=True)
    checking.add_argument("--train", type=Path, required=True)
    checking.add_argument("--output", type=Path, required=True)
    checking.add_argument("--artifact-output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "fit":
        save(
            args.output,
            fit(
                load(args.rows),
                load(args.binding),
                path=args.path,
                dataset_id=args.dataset_id,
                source_sha=sha(args.rows),
            ),
        )
        return 0
    report, artifact = validate(
        load(args.rows),
        load(args.train),
        train_sha=sha(args.train),
        dev_sha=sha(args.rows),
    )
    save(args.output, report)
    if artifact is None:
        print("独立验证未达标：已保留报告，未生成可加载校准。")
        return 1
    save(args.artifact_output, artifact)
    print(f"已导出校准，SHA-256: {sha(args.artifact_output)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
