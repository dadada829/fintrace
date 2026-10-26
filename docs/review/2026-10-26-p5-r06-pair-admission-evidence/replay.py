"""Alphabet／NVIDIA 真实快照的双年度来源资格及收入/CFO 增速独立重放，不选择阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, case_spec, encoded, plan, primary_expected, sha, verify_runtime, write_new

from app.diligence.contracts import SnapshotArtifact


def validate(artifact, ticker):
    expected = primary_expected(ticker)
    source = case_spec(ticker)["source"]
    if len(artifact.snapshot.facts) != 4 or artifact.snapshot.gaps:
        raise ValueError("必须有双年度四项完整主表事实且没有快照缺口")
    values, identities = {}, {}
    for fact in artifact.snapshot.facts:
        candidate = expected.get((fact.metric_code, str(fact.period.end)))
        if candidate is None or (
            fact.value != Decimal(candidate["value"])
            or fact.scale != 1_000_000
            or fact.currency != "USD"
            or fact.scope != "consolidated"
            or fact.source_authority != "statement"
            or fact.source_format != "html_table"
            or fact.period_precision != "exact"
            or fact.period.kind != "duration"
            or str(fact.period.start) != candidate["period_start"]
            or str(fact.period.end) != candidate["period_end"]
            or fact.source.file_sha256 != source["sha256"]
            or fact.source.table_ordinal != candidate["source_table_ordinal"]
            or [fact.source.row, fact.source.col] != candidate["source_cell"]
            or fact.source.chunk_id is None
            or fact.source.raw_sha256 != sha(fact.source.raw_text.encode("utf-8"))
            or Decimal(str(fact.source.cell_value)) != fact.value
        ):
            raise ValueError("快照原值、时点、口径或 HTML 源格不符")
        key = (fact.metric_code, str(fact.period.end))
        if key in values:
            raise ValueError("指标年度缺失或重复")
        values[key] = fact.value * fact.scale
        identities["/".join(key)] = str(fact.fact_id)
    ends = [p["end"] for p in case_spec(ticker)["periods"]]
    wanted = {(m, y) for m in ("total_revenue", "cfo_operating") for y in ends}
    if set(values) != wanted:
        raise ValueError("指标年度缺失或重复")
    with localcontext() as context:
        context.prec = 28
        growth = {}
        fractions = {}
        for metric in ("total_revenue", "cfo_operating"):
            previous, current = values[(metric, ends[0])], values[(metric, ends[1])]
            if previous <= 0:
                raise ValueError("增速分母必须为正")
            growth[metric] = (current - previous) / previous
            fractions[metric] = (Fraction(current) - Fraction(previous)) / Fraction(previous)
        difference = growth["total_revenue"] - growth["cfo_operating"]
        exact = fractions["total_revenue"] - fractions["cfo_operating"]
        once = Decimal(exact.numerator) / Decimal(exact.denominator)
        delta = difference - once
        if abs(delta) > Decimal("1e-26"):
            raise ValueError("Decimal28 与 Fraction 差异超过舍入边界")
    return {
        "ticker": ticker,
        "qualified_primary_facts": 4,
        "growth_decimal": {m: str(v) for m, v in growth.items()},
        "growth_difference_decimal": str(difference),
        "independent_fraction": str(exact),
        "fraction_decimal28": str(once),
        "sequential_rounding_delta": str(delta),
        "source_fact_ids": identities,
        "snapshot_sha256": artifact.snapshot_sha256,
        "new_gold": 0,
        "threshold_selected": False,
        "model_send_attempts": 0,
    }


def build():
    verify_runtime()
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    if (
        receipt["actor"]["sid"] != plan()["engineering_sid"]
        or receipt["database"] != plan()["database"]
        or receipt["database_role"] != plan()["writer_role"]
        or {c["ticker"] for c in receipt["cases"]} != {"GOOG", "NVDA"}
    ):
        raise ValueError("实际两案工程身份或批次不符")
    results = []
    for record in receipt["cases"]:
        ticker = record["ticker"]
        artifact = SnapshotArtifact.model_validate_json(
            (OUT / ticker / "snapshot.json").read_bytes()
        )
        if (
            str(artifact.snapshot.analysis.entity_id) != record["entity_id"]
            or str(artifact.snapshot.analysis.documents[0].doc_id) != record["doc_id"]
        ):
            raise ValueError("快照主体或文档身份不符")
        results.append(validate(artifact, ticker))
    return encoded(
        {"cases": results, "new_gold": 0, "threshold_selected": False, "model_send_attempts": 0}
    )


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = build()
    if args.write:
        write_new(OUT / "calculation.json", raw)
    elif (OUT / "calculation.json").read_bytes() != raw:
        raise ValueError("冻结算式与实际快照不同")
    sys.stdout.write(encoded({"facts": 8, "snapshots": 2, "calculation_sha256": sha(raw)}).decode())


if __name__ == "__main__":
    main()
