"""仅复放已曝光原件和已复核Gold，生成成本边界与标签缺额。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
CONTROL = ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence"
GOLD = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/combined-development-gold.json"
sys.path.insert(0, str(ROOT / "backend"))
from app.diligence.evaluation import RULES, RuleGold


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def module():
    spec = importlib.util.spec_from_file_location("control_build", CONTROL / "build.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def witness(text, exact):
    if text.count(exact) != 1:
        raise ValueError("成本证据必须唯一命中，缺失或歧义拒绝继续")
    start = text.index(exact)
    return {"start": start, "end": start + len(exact), "exact": exact}


def labels(raw):
    gold = [RuleGold.model_validate(row) for row in json.loads(raw)]
    if len({row.case_id for row in gold}) != len(gold):
        raise ValueError("重复Gold身份")
    real = [row for row in gold if row.kind == "real_financial"]
    rows = []
    for code in RULES:
        cases = [row for row in real if row.rule_code == code]
        positive = sum(row.triggered for row in cases)
        negative = len(cases) - positive
        rows.append(
            {
                "rule": code,
                "positive": positive,
                "negative": negative,
                "positive_gap": max(0, 5 - positive),
                "negative_gap": max(0, 5 - negative),
                "minimum_count_ready": min(positive, negative) >= 5,
            }
        )
    return {
        "source": GOLD.relative_to(ROOT).as_posix(),
        "source_sha256": sha(raw),
        "real_gold": len(real),
        "positive": sum(row.triggered for row in real),
        "negative": sum(not row.triggered for row in real),
        "engineering_fixture_excluded": len(gold) - len(real),
        "rules": rows,
        "minimum_count_ready_rules": [row["rule"] for row in rows if row["minimum_count_ready"]],
        "positive_gap": sum(row["positive_gap"] for row in rows),
        "negative_gap": sum(row["negative_gap"] for row in rows),
        "independent_cases_added": 0,
        "threshold_calibration_executed": False,
        "note": "逐规则标签计数不代表不同文件或独立集团数量，也不代表阈值校准通过",
    }


def build():
    helper = module().helper
    catalog = json.loads((CONTROL / "source-catalog.json").read_bytes())
    definitions = json.loads((BASE / "definitions.json").read_bytes())
    results = []
    for ticker in ("S", "RBRK"):
        source = next(row for row in catalog if row["key"] == "annual:" + ticker)
        raw = gzip.decompress((ROOT / source["archive"]).read_bytes())
        text = helper.document_text(raw)
        if sha(raw) != source["source_sha256"] or sha(text.encode()) != source["text_sha256"]:
            raise ValueError("冻结原件或规范文本SHA变化")
        results.append(
            {
                "source": source,
                "witnesses": [
                    {**row, **witness(text, row["exact"])}
                    for row in definitions
                    if row["ticker"] == ticker
                ],
                "business_admitted": False,
                "full_profile_receipt_issued": False,
            }
        )
    return {
        "cost_sources": results,
        "labels": labels(GOLD.read_bytes()),
        "network_requests": 0,
        "database_writes": 0,
        "model_calls": 0,
        "new_human_decisions": 0,
        "peer_minimum_policy": None,
        "iqr_multiplier_policy": None,
    }


if __name__ == "__main__":
    result = build()
    encoded = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    target = BASE / "result.json"
    if "--verify" in sys.argv:
        if target.read_bytes() != encoded:
            raise ValueError("封存结果与当前回放不同")
    else:
        with target.open("xb") as stream:
            stream.write(encoded)
    print(json.dumps(result["labels"], ensure_ascii=False))
