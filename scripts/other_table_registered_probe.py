"""ADR-0069：测量已登记且已冻结预期的批次，禁止覆盖原结果。"""

import argparse
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.note_semantics import qualify_note
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--output", default="independent-result.json")
    parser.add_argument("--expected", default="independent-expected.json")
    args = parser.parse_args()
    output = args.batch / args.output
    if output.exists():
        raise ValueError("保留历史结果；请登记新的测量文件")
    code = producer_digest()
    registration = json.loads((args.batch / "registration.json").read_bytes())
    expected_path = args.batch / args.expected
    expected_bytes = expected_path.read_bytes()
    if expected_path.suffix == ".gz":
        expected_bytes = gzip.decompress(expected_bytes)
    expected = json.loads(expected_bytes)
    required = defaultdict(set)
    for ref in expected["references"]:
        required[ref["source"]].add(ref["table_ordinal"])
    tables = {}
    for source in registration["independent_sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("原件摘要漂移")
        if ordinals := required.get(source["path"]):
            tables[source["path"]] = {
                t.ordinal: t for t in parse_html_filing(raw).tables if t.ordinal in ordinals
            }
    results = []
    for ref in expected["references"]:
        value, reason = qualify_note(
            tables[ref["source"]][ref["table_ordinal"]], ref["row"], ref["col"]
        )
        actual = {"qualified": value is not None, "reason": reason}
        if value is not None:
            actual.update(
                {
                    "metric_code": value.metric_code,
                    "value": str(value.value),
                    "period_start": value.period_start.isoformat() if value.period_start else None,
                    "period_end": value.period_end.isoformat(),
                    "unit": value.unit,
                    "scale": value.scale,
                    "currency": value.currency,
                }
            )
        correct = (not ref["expected_qualified"] and value is None) or (
            ref["expected_qualified"]
            and value is not None
            and all(
                actual[key] == ref[key]
                for key in (
                    "metric_code",
                    "value",
                    "period_start",
                    "period_end",
                    "unit",
                    "scale",
                    "currency",
                )
            )
        )
        results.append({"expected": ref, "actual": actual, "correct": correct})
    positives = [r for r in results if r["expected"]["expected_qualified"]]
    negatives = [r for r in results if not r["expected"]["expected_qualified"]]
    if producer_digest() != code:
        raise ValueError("测量期间应用代码变化，拒绝保存为同候选结果")
    result = {
        "app_sha256": code,
        "expected_sha256": hashlib.sha256(expected_bytes).hexdigest(),
        "positives": len(positives),
        "correct_positive": sum(r["correct"] for r in positives),
        "negatives": len(negatives),
        "correct_rejections": sum(r["correct"] for r in negatives),
        "rows": results,
        "formal_unseen": False,
        "database_calls": 0,
        "model_calls": 0,
        "sample_role": (
            "See registration and later role transitions; a replay is not a new independent trial"
        ),
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}))


if __name__ == "__main__":
    main()
