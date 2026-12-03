"""分两步拟合/验证并导出运行时校准；不调用模型，也不改变默认注册表。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.rag.calibration import (
    CalibrationArtifact,
    CalibrationBinding,
    CalibrationMetrics,
    TableLexicalBinding,
    TableRerankBinding,
)

from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_score_calibration import fit_train, validate_dev, validate_rows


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
        if (
            row.get("config_ref") != binding["config_ref"]
            or row.get("model") != binding["model"]
        ):
            raise ValueError("评分样本与冻结模型、配置或语料身份不匹配")
        if row["path"] != path or not row.get("issuer_group"):
            raise ValueError("评分路径或发行人分组缺失")
        if row["status"] == "executed" and row.get("text_coverage") not in {
            "complete",
            "incomplete",
        }:
            raise ValueError("评分成功样本缺少所选原文的覆盖判定")


def check_path_binding(binding: dict, path: str) -> None:
    config = binding["config_ref"]
    if path == "lexical":
        if binding["model"] is not None:
            raise ValueError("词法表格回退的校准不能绑定模型")
        TableLexicalBinding.model_validate(config)
        return
    if path != "rerank":
        raise ValueError("运行时校准仅支持词法和重排路径")
    binding_model = (
        TableRerankBinding
        if config.get("route") == "table_fallback"
        else CalibrationBinding
    )
    binding_model.model_validate(config)


def audit_lexical_receipts(rows: list[dict], binding: dict, receipt_dir: Path) -> dict:
    """Check measured numeric scores against the same-run response before fitting."""
    check_path_binding(binding, "lexical")
    check_binding(rows, binding, "lexical")
    for split in ("train", "dev"):
        validate_rows([row for row in rows if row["split"] == split], split)
    if any(row["split"] not in {"train", "dev"} for row in rows):
        raise ValueError("评分样本分组必须是 train 或 dev")
    audited = []
    for row in rows:
        filename = row["raw_receipt"]
        if Path(filename).name != filename:
            raise ValueError("回执文件必须位于指定目录")
        path = receipt_dir / filename
        if sha(path) != row["raw_sha256"]:
            raise ValueError(f"回执摘要不匹配 {filename}")
        receipt = load(path)
        if receipt["bindings"] != [binding["config_ref"]]:
            raise ValueError(f"回执绑定不匹配 {filename}")
        evidence = (receipt["response"].get("data") or {}).get("evidence") or {}
        ranking = evidence.get("ranking") or {}
        actual_path = ranking.get("scoring_path")
        if actual_path != row["actual_path"]:
            raise ValueError(f"回执评分路径不匹配 {filename}")
        if actual_path == "lexical" and any(
            ranking["config_ref"].get(key) != value
            for key, value in binding["config_ref"].items()
        ):
            raise ValueError(f"回执响应的词法配置不匹配 {filename}")
        if (receipt["status"] == 200) != (row["status"] == "executed"):
            raise ValueError(f"回执执行状态不匹配 {filename}")
        if ranking.get("calibration_ref") is not None:
            raise ValueError(f"回执已经应用校准 {filename}")
        table_rows = [
            item
            for item in evidence.get("items", ())
            if item["source_type"] == "table" and item["table_kind"] == "row"
        ]
        ranked_scores = [
            item["channel_scores"]["table_lexical"]
            for item in table_rows
            if "table_lexical" in item["channel_scores"]
        ]
        valued = [item for item in table_rows if item["value_source_tier"] is not None]
        identities = {
            (item["scope"], item["currency"], Decimal(item["value"]) * item["scale"])
            for item in valued
        }
        eligible = (
            actual_path == "lexical"
            and len(identities) == 1
            and len(evidence["constraints"]["allowed_doc_ids"]) == 1
        )
        scores = [
            item["channel_scores"]["table_lexical"]
            for item in valued
            if "table_lexical" in item["channel_scores"]
        ]
        observable = max(scores, default=None) if eligible else None
        if row["score"] is not None and row["score"] != observable:
            raise ValueError(f"题级分数不是同回执的可核验数值分数 {filename}")
        audited.append(
            {
                "query_id": row["query_id"],
                "support_label": row["support_label"],
                "actual_path": actual_path,
                "returned_table_score": max(ranked_scores, default=None),
                "numeric_score": observable,
                "registered_score": row["score"],
                "slots": len(evidence.get("answer_slots", ())),
                "reason_codes": evidence.get("reason_codes", ()),
            }
        )
    counts = Counter(
        "registered_score"
        if item["registered_score"] is not None
        else "unregistered_numeric_score"
        if item["numeric_score"] is not None
        else "only_ranked_score"
        if item["returned_table_score"] is not None
        else "no_score"
        for item in audited
    )
    return {"binding": binding, "counts": dict(counts), "observations": audited}


def fit(
    rows: list[dict], binding: dict, *, path: str, dataset_id: str, source_sha: str
) -> dict:
    check_path_binding(binding, path)
    check_binding(rows, binding, path)
    policy = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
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
    check_path_binding(train["binding"], path)
    check_binding(rows, train["binding"], path)
    if {row["issuer_group"] for row in rows} & set(train["issuer_groups"]):
        raise ValueError("Train/Dev 发行人交叉，不能作为独立验证")
    if {row["query_id"] for row in rows} & set(train["query_ids"]):
        raise ValueError("Train/Dev 问题身份交叉")
    policy = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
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
                    "train": metric_record(
                        fitted["train_metrics"], fitted["scored_counts"]
                    ),
                    "validation": metric_record(
                        result["metrics"], result["scored_counts"]
                    ),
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
    fitting.add_argument("--path", choices=["rerank", "lexical"], required=True)
    fitting.add_argument("--dataset-id", required=True)
    fitting.add_argument("--output", type=Path, required=True)
    checking = commands.add_parser("validate")
    checking.add_argument("--rows", type=Path, required=True)
    checking.add_argument("--train", type=Path, required=True)
    checking.add_argument("--output", type=Path, required=True)
    checking.add_argument("--artifact-output", type=Path, required=True)
    audit = commands.add_parser("audit-lexical-receipts")
    audit.add_argument("--rows", type=Path, required=True)
    audit.add_argument("--binding", type=Path, required=True)
    audit.add_argument("--receipt-dir", type=Path, required=True)
    audit.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "audit-lexical-receipts":
        save(
            args.output,
            audit_lexical_receipts(
                load(args.rows), load(args.binding), args.receipt_dir
            ),
        )
        return 0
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
