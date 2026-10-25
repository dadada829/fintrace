"""只重放真实冻结快照及独立毛利算式，不选择同业或业务阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, encoded, plan, sha, spec, verify_runtime, write_new

from app.diligence.contracts import SnapshotArtifact


def validate(artifact):
    expected = {c["metric"]: c for c in spec()["expected"] if c["authority"] == "statement"}
    facts = artifact.snapshot.facts
    if len(facts) != 3 or artifact.snapshot.gaps:
        raise ValueError("本批必须恰有三项合格主表事实且没有快照缺口")
    values, identities = {}, {}
    for fact in facts:
        c = expected.get(fact.metric_code)
        if c is None or (
            fact.value != Decimal(c["value"])
            or fact.scale != 1000
            or fact.currency != "USD"
            or fact.source_authority != "statement"
            or fact.period_precision != "exact"
            or str(fact.scope) != "consolidated"
            or str(fact.period.start) != "2025-02-01"
            or str(fact.period.end) != "2026-01-31"
            or fact.source.file_sha256 != spec()["source"]["sha256"]
            or fact.source.table_ordinal != c["table_ordinal"]
            or [fact.source.row, fact.source.col] != c["source_cell"]
            or fact.source.page != 84
            or fact.source.bbox is None
        ):
            raise ValueError("冻结事实的原值、口径或主表源格不符")
        values[fact.metric_code] = fact.value * fact.scale
        identities[fact.metric_code] = str(fact.fact_id)
    if set(values) != set(expected):
        raise ValueError("指标身份重复或缺失")
    residual = values["total_revenue"] - values["cost_of_revenue"] - values["gross_profit"]
    if residual != 0:
        raise ValueError("毛利算式与主表金额不一致")
    with localcontext() as ctx:
        ctx.prec = 28
        ratio = values["gross_profit"] / values["total_revenue"]
        independent = Fraction(values["gross_profit"]) / Fraction(values["total_revenue"])
        if ratio != Decimal(independent.numerator) / Decimal(independent.denominator):
            raise ValueError("Decimal28 与独立有理数算式不符")
    return {
        "qualified_primary_facts": 3,
        "gaap_residual_usd": str(residual),
        "gross_margin_decimal": str(ratio),
        "independent_fraction": str(independent),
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
        raise ValueError("没有同一工程令牌与登记写入角色收据")
    artifact = SnapshotArtifact.model_validate_json((OUT / "snapshot.json").read_bytes())
    result = validate(artifact)
    if str(artifact.snapshot.analysis.entity_id) != receipt["entity_id"]:
        raise ValueError("快照主体与实际摄取不一致")
    return encoded(result)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build()
    path = OUT / "calculation.json"
    if args.write:
        write_new(path, payload)
    elif path.read_bytes() != payload:
        raise ValueError("独立算式与冻结快照不一致")
    sys.stdout.write(
        encoded(
            {"snapshot_replay": "passed", "qualified_facts": 3, "calculation_sha256": sha(payload)}
        ).decode()
    )


if __name__ == "__main__":
    main()
