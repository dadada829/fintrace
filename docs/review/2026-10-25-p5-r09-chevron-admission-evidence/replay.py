"""Chevron 真实快照的两项来源资格及商誉/合并权益独立重放，不选择阈值。"""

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


def validate(artifact):
    expected = primary_expected("CVX")
    source = case_spec("CVX")["source"]
    if len(artifact.snapshot.facts) != 2 or artifact.snapshot.gaps:
        raise ValueError("必须有两项完整主表事实且没有快照缺口")
    values, identities = {}, {}
    for fact in artifact.snapshot.facts:
        candidate = expected.get(fact.metric_code)
        if candidate is None or (
            fact.value != Decimal(candidate["value"])
            or fact.scale != 1_000_000
            or fact.currency != "USD"
            or fact.scope != "consolidated"
            or fact.source_authority != "statement"
            or fact.source_format != "html_table"
            or fact.period_precision != "exact"
            or fact.period.kind != "point_in_time"
            or fact.period.start is not None
            or str(fact.period.end) != "2025-12-31"
            or fact.source.file_sha256 != source["sha256"]
            or fact.source.table_ordinal != candidate["source_table_ordinal"]
            or [fact.source.row, fact.source.col] != candidate["source_cell"]
            or fact.source.chunk_id is None
            or fact.source.raw_sha256 != sha(fact.source.raw_text.encode("utf-8"))
            or Decimal(str(fact.source.cell_value)) != fact.value
        ):
            raise ValueError("快照原值、时点、口径或 HTML 源格不符")
        values[fact.metric_code] = fact.value * fact.scale
        identities[fact.metric_code] = str(fact.fact_id)
    if set(values) != {"goodwill", "total_equity"}:
        raise ValueError("两项指标缺失或重复")
    if values["total_equity"] <= 0:
        raise ValueError("合并权益必须为正")
    with localcontext() as context:
        context.prec = 28
        ratio = values["goodwill"] / values["total_equity"]
        fraction = Fraction(values["goodwill"]) / Fraction(values["total_equity"])
        if ratio != Decimal(fraction.numerator) / Decimal(fraction.denominator):
            raise ValueError("Decimal28 与 Fraction 独立重放不一致")
    return {
        "ticker": "CVX",
        "qualified_primary_facts": 2,
        "goodwill_to_consolidated_equity_decimal": str(ratio),
        "independent_fraction": str(fraction),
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
        or len(receipt["cases"]) != 1
        or receipt["cases"][0]["ticker"] != "CVX"
    ):
        raise ValueError("实际工程身份或单案批次绑定不符")
    artifact = SnapshotArtifact.model_validate_json((OUT / "CVX/snapshot.json").read_bytes())
    record = receipt["cases"][0]
    if (
        str(artifact.snapshot.analysis.entity_id) != record["entity_id"]
        or len(artifact.snapshot.analysis.documents) != 1
        or str(artifact.snapshot.analysis.documents[0].doc_id) != record["doc_id"]
    ):
        raise ValueError("快照主体或文档身份不符")
    return encoded(validate(artifact))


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
    sys.stdout.write(encoded({"facts": 2, "snapshots": 1, "calculation_sha256": sha(raw)}).decode())


if __name__ == "__main__":
    main()
