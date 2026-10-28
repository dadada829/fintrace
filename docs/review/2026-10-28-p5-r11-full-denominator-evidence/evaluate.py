"""全部11条既有R11开发Gold，同版本离线运行，图片未评估保留全分母。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import hashlib
import json
import socket
import sys
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
GOLD = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/combined-development-gold.json"
NEGATIVE = ROOT / "docs/review/2026-10-18-p5-development-expansion/r11-admission-v1"
POSITIVE = ROOT / "docs/review/2026-10-23-p5-r11-admission-evidence"
SUNPOWER = ROOT / "docs/review/2026-10-28-p5-r11-sunpower-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.contracts import DecimalPolicy
from app.diligence.evaluation import RuleGold, RuleScore, ratio
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules
from app.rules.equations import decimal_context


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def input_path(gold):
    origin, source_id, *_ = gold.case_id.split(":")
    if origin == "dev":
        return NEGATIVE / source_id / "inputs.json"
    if source_id == "spwr-2022-amendment":
        return SUNPOWER / "after-inputs.json"
    if source_id in ("ffie-2023", "goev-2023", "muln-2023", "agba-2023"):
        return POSITIVE / source_id / "inputs.json"
    if source_id == "ltry-2022":
        return None
    raise ValueError("没有登记的R11输入，不按标签生成预测")


def select_result(gold, bundle):
    docs = bundle.target.snapshot.analysis.documents
    matching = [doc for doc in docs if doc.file_sha256 == gold.source_sha256]
    if len(matching) != 1:
        raise ValueError("Gold与真实输入原件SHA不符")
    end = gold.case_id.rsplit(":", 1)[-1]
    results = [
        row for row in evaluate_rules(bundle, codes=("R11",)) if row.period.end.isoformat() == end
    ]
    if len(results) != 1:
        raise ValueError("Gold期间没有唯一原生规则结果")
    result = results[0]
    if not any(
        item.receipt.sha256 in result.qualification_hashes
        and item.source.file_sha256 == gold.source_sha256
        and item.period == result.period
        for item in bundle.disclosures
    ):
        raise ValueError("原生结果没有绑定本原件及期间的合格审计意见")
    return result, matching[0]


def score(gold, rows):
    if len({row["case_id"] for row in rows}) != len(rows) or {row["case_id"] for row in rows} != {
        item.case_id for item in gold
    }:
        raise ValueError("全分母案例重复、缺失或超范围")
    actual = {row["case_id"]: row["outcome"] for row in rows}
    tp = sum(item.triggered and actual[item.case_id] == "triggered" for item in gold)
    fn = sum(item.triggered and actual[item.case_id] != "triggered" for item in gold)
    fp = sum(not item.triggered and actual[item.case_id] == "triggered" for item in gold)
    tn = sum(not item.triggered and actual[item.case_id] == "clear" for item in gold)
    unassessed = sum(value == "unassessed" for value in actual.values())
    policy = DecimalPolicy(
        precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
    )
    with localcontext(decimal_context(policy)):
        precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else Decimal(0)
    return RuleScore(
        rule_code="R11",
        positive_gold=sum(item.triggered for item in gold),
        negative_gold=sum(not item.triggered for item in gold),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        unassessed=unassessed,
        missing=0,
        precision=precision,
        recall=recall,
        f1=f1,
        ready=(
            not unassessed
            and sum(item.triggered for item in gold) >= 5
            and sum(not item.triggered for item in gold) >= 5
        ),
    )


def build():
    gold = [
        item
        for row in json.loads(GOLD.read_bytes())
        if (item := RuleGold.model_validate(row)).rule_code == "R11"
    ]
    records = json.loads((POSITIVE / "sources.json").read_bytes())
    rows, predictions = [], {}
    for item in gold:
        path = input_path(item)
        if path is None:
            rows.append(
                {
                    "case_id": item.case_id,
                    "outcome": "unassessed",
                    "reason": "image_opinion_has_no_qualified_runtime_text",
                    "prediction_produced": False,
                    "gold_doc_id": str(item.doc_id),
                    "source_sha256": item.source_sha256,
                }
            )
            continue
        raw = path.read_bytes()
        bundle = DiligenceInputs.model_validate_json(raw)
        result, doc = select_result(item, bundle)
        if item.case_id.startswith("supplement:"):
            native = next(record for record in records if record["case_id"] == item.case_id)
            if str(doc.doc_id) != native["store"]["doc_id"]:
                raise ValueError("原件匹配但不是已归档的真实来源doc_id")
        elif doc.doc_id != item.doc_id:
            raise ValueError("原开发输入doc_id与Gold不符")
        predictions[item.case_id] = result.model_dump(mode="json")
        rows.append(
            {
                "case_id": item.case_id,
                "outcome": str(result.outcome),
                "prediction_produced": True,
                "gold_doc_id": str(item.doc_id),
                "actual_doc_id": str(doc.doc_id),
                "source_sha256": doc.file_sha256,
                "inputs_path": path.relative_to(ROOT).as_posix(),
                "inputs_bytes_sha256": sha(raw),
                "inputs_sha256": bundle.sha256,
                "result_sha256": result.sha256,
                "policy_sha256": bundle.policy.sha256,
            }
        )
    result = score(gold, rows)
    implementation = {
        path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
        for directory in (ROOT / "backend/app/diligence", ROOT / "backend/app/rules")
        for path in sorted(directory.rglob("*.py"))
    }
    implementation["backend/app/grounding/text.py"] = sha(
        (ROOT / "backend/app/grounding/text.py").read_bytes()
    )
    return {
        "scope": "development_r11_only_not_frozen_full_p5_quality_run",
        "gold_path": GOLD.relative_to(ROOT).as_posix(),
        "gold_sha256": sha(GOLD.read_bytes()),
        "cases": rows,
        "native_results": predictions,
        "score": result.model_dump(mode="json"),
        "implementation": implementation,
        "same_implementation_all_executable_inputs": True,
        "same_business_policy_all_inputs": False,
        "business_policy_scope": "各案原有资格白名单及限定保留，未合成统一正式政策",
        "new_human_decisions": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
        "m4_m5_passed": False,
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本批禁止联网")):
        result = build()
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    path = BASE / "result.json"
    if "--verify" in sys.argv:
        if path.read_bytes() != raw:
            raise ValueError("完整分母结果与重放不同")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    print(json.dumps(result["score"], ensure_ascii=False))
