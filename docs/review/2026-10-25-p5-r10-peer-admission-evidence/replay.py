"""三份真实快照的来源资格与独立毛利算式，不选择业务画像或阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import (
    CIKS,
    OUT,
    case_spec,
    encoded,
    plan,
    primary_expected,
    sha,
    verify_runtime,
    write_new,
)

from app.diligence.contracts import SnapshotArtifact


def validate(artifact, ticker):
    expected = primary_expected(ticker)
    source = case_spec(ticker)["source"]
    if len(artifact.snapshot.facts) != 3 or artifact.snapshot.gaps:
        raise ValueError("必须有三项合格主表事实且没有快照缺口")
    values, identities = {}, {}
    for fact in artifact.snapshot.facts:
        c = expected.get(fact.metric_code)
        if c is None or (
            fact.value != Decimal(c["value"])
            or fact.scale != c["scale"]
            or fact.currency != "USD"
            or fact.source_authority != "statement"
            or fact.period_precision != "exact"
            or str(fact.scope) != "consolidated"
            or str(fact.period.start) != "2025-02-01"
            or str(fact.period.end) != "2026-01-31"
            or fact.source.file_sha256 != source["sha256"]
            or fact.source.table_ordinal != c["source_table_ordinal"]
            or [fact.source.row, fact.source.col] != c["source_cell"]
            or fact.source.page != source["statement_page"]
            or fact.source.bbox is None
        ):
            raise ValueError("快照原值、口径或主表源格不符")
        values[fact.metric_code] = fact.value * fact.scale
        identities[fact.metric_code] = str(fact.fact_id)
    if set(values) != set(expected):
        raise ValueError("指标身份缺失或重复")
    residual = values["total_revenue"] - values["cost_of_revenue"] - values["gross_profit"]
    if residual:
        raise ValueError("毛利算式残差非零")
    with localcontext() as ctx:
        ctx.prec = 28
        ratio = values["gross_profit"] / values["total_revenue"]
        fraction = Fraction(values["gross_profit"]) / Fraction(values["total_revenue"])
        if ratio != Decimal(fraction.numerator) / Decimal(fraction.denominator):
            raise ValueError("Decimal28 与 Fraction 独立重放不一致")
    return {
        "ticker": ticker,
        "qualified_primary_facts": 3,
        "gaap_residual_usd": str(residual),
        "gross_margin_decimal": str(ratio),
        "independent_fraction": str(fraction),
        "source_fact_ids": identities,
        "snapshot_sha256": artifact.snapshot_sha256,
        "new_gold": 0,
        "peers_admitted": 0,
        "model_send_attempts": 0,
    }


def build():
    verify_runtime()
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    if (
        receipt["actor"]["sid"] != plan()["engineering_sid"]
        or receipt["database_role"] != plan()["writer_role"]
    ):
        raise ValueError("没有登记工程令牌和受限 writer 的执行收据")
    if len(receipt["cases"]) != 3 or {r["ticker"] for r in receipt["cases"]} != set(CIKS):
        raise ValueError("实际批次案例不齐全")
    results = []
    for ticker in CIKS:
        artifact = SnapshotArtifact.model_validate_json(
            (OUT / ticker / "snapshot.json").read_bytes()
        )
        record = next(r for r in receipt["cases"] if r["ticker"] == ticker)
        if str(artifact.snapshot.analysis.entity_id) != record["entity_id"]:
            raise ValueError("快照主体与实际执行收据不同")
        results.append(validate(artifact, ticker))
    return encoded(results)


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = build()
    if args.write:
        write_new(OUT / "calculation.json", raw)
    elif (OUT / "calculation.json").read_bytes() != raw:
        raise ValueError("冻结算式漂移")
    sys.stdout.write(
        encoded({"qualified_facts": 9, "snapshots": 3, "calculation_sha256": sha(raw)}).decode()
    )


if __name__ == "__main__":
    main()
