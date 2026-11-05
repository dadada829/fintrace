"""测量冻结 B3 参考格；保留全分母及原失败，不生成或改写预期。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.facts.note_semantics import qualify_note
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample-role", required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("保留历史测量；请使用新输出路径")
    raw = args.expected.read_bytes()
    references = json.loads(raw)["references"]
    code = producer_digest()
    rows, sources = [], []
    for path in dict.fromkeys(r["source"] for r in references):
        source = (ROOT / path).read_bytes()
        sources.append({"path": path, "sha256": hashlib.sha256(source).hexdigest()})
        parsed = parse_html_filing(source)
        tables = {t.ordinal: t for t in parsed.tables}
        for ref in (r for r in references if r["source"] == path):
            value, reason = qualify_note(tables[ref["table_ordinal"]], ref["row"], ref["col"])
            actual = {"qualified": value is not None, "reason": reason}
            correct = value is None and not ref["expected_qualified"]
            if value is not None:
                actual.update(
                    metric_code=value.metric_code,
                    value=str(value.value),
                    period_start=value.period_start.isoformat() if value.period_start else None,
                    period_end=value.period_end.isoformat(),
                    currency=value.currency,
                    unit=value.unit,
                    scale=value.scale,
                )
                correct = ref["expected_qualified"] and all(
                    actual[k] == ref[k]
                    for k in (
                        "metric_code",
                        "value",
                        "period_start",
                        "period_end",
                        "currency",
                        "unit",
                        "scale",
                    )
                )
            rows.append({"expected": ref, "actual": actual, "correct": correct})
    if producer_digest() != code:
        raise RuntimeError("测量期间产品代码发生变化")
    positives = [r for r in rows if r["expected"]["expected_qualified"]]
    negatives = [r for r in rows if not r["expected"]["expected_qualified"]]
    result = {
        "app_sha256": code,
        "expected_sha256": hashlib.sha256(raw).hexdigest(),
        "sample_role": args.sample_role,
        "sources": sources,
        "positives": len(positives),
        "correct_positive": sum(r["correct"] for r in positives),
        "negatives": len(negatives),
        "correct_rejections": sum(r["correct"] for r in negatives),
        "rows": rows,
        "database_calls": 0,
        "model_calls": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in {"rows", "sources"}}))


if __name__ == "__main__":
    main()
