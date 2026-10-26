"""由三份真实快照重放五组周转，保留共享事实身份，不选择阈值或新增 Gold。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import (
    BASE,
    CIKS,
    OUT,
    case_spec,
    document_spec,
    encoded,
    sha,
    verify_runtime,
    write_new,
)

from app.diligence.contracts import SnapshotArtifact


def validate(artifact, ticker):
    group = case_spec(ticker)
    expected = {
        (c["candidate"]["metric_code"], c["candidate"]["period_end"]): c for c in group["expected"]
    }
    if len(artifact.snapshot.facts) != len(expected) or artifact.snapshot.gaps:
        raise ValueError("完整事实分母或快照缺口不符")
    found = {}
    for fact in artifact.snapshot.facts:
        key = (fact.metric_code, str(fact.period.end))
        item = expected.get(key)
        if item is None or key in found:
            raise ValueError("指标年度缺失或重复")
        c = item["candidate"]
        source = document_spec(item["source_id"])["source"]
        if (
            fact.value != Decimal(c["value"])
            or fact.currency != "USD"
            or fact.scale != 1_000_000
            or fact.scope != "consolidated"
            or fact.source_authority != "statement"
            or fact.source_format != "html_table"
            or fact.period_precision != "exact"
            or fact.period.kind != c["period_type"]
            or (str(fact.period.start) if fact.period.start else None) != c["period_start"]
            or str(fact.period.end) != c["period_end"]
            or fact.source.file_sha256 != source["sha256"]
            or fact.source.table_ordinal != c["source_table_ordinal"]
            or [fact.source.row, fact.source.col] != c["source_cell"]
            or fact.source.chunk_id is None
            or fact.source.raw_sha256 != sha(fact.source.raw_text.encode())
            or Decimal(str(fact.source.cell_value)) != fact.value
        ):
            raise ValueError("事实原值、期间、单位或来源格不符")
        found[key] = fact
    return found


def calculate(case, facts):
    balance = "inventories" if case["rule_code"] == "R08" else "accounts_receivable_net"
    roles, values = {}, []
    for role in (
        "prior_opening",
        "shared_balance",
        "current_closing",
        "prior_amount",
        "current_amount",
    ):
        reference = case["source_cells"][role]
        metric = case["denominator_metric"] if role.endswith("amount") else balance
        fact = facts[(metric, reference["period"]["end"])]
        if (
            fact.value != Decimal(reference["value"])
            or (str(fact.period.start) if fact.period.start else None)
            != reference["period"]["start"]
        ):
            raise ValueError("快照事实不匹配原案例角色")
        roles[role] = {
            "fact_id": str(fact.fact_id),
            "source_file_sha256": fact.source.file_sha256,
            "table": fact.source.table_ordinal,
            "row": fact.source.row,
            "col": fact.source.col,
        }
        values.append(fact.value * fact.scale)
    days = [
        (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
        for p in (case["prior_period"], case["period"])
    ]
    if abs(days[0] - days[1]) > 1 or any(v <= 0 for v in values):
        raise ValueError("年度容差或周转分母不符")
    with localcontext() as context:
        context.prec = 28
        previous = ((values[0] + values[1]) / 2) / values[3] * days[0]
        current = ((values[1] + values[2]) / 2) / values[4] * days[1]
        delta = current - previous
        f = list(map(Fraction, values))
        exact = (f[1] + f[2]) * days[1] / (2 * f[4]) - (f[0] + f[1]) * days[0] / (2 * f[3])
        original = case["calculation"]
        if (previous, current, delta) != tuple(
            Decimal(original[k]) for k in ("prior_days", "current_days", "delta_days")
        ) or exact != Fraction(original["exact_delta_fraction"]):
            raise ValueError("真实快照算式与原复核算式不一致")
        once = Decimal(exact.numerator) / Decimal(exact.denominator)
        return {
            "display_id": case["display_id"],
            "case_id": case["case_id"],
            "rule_code": case["rule_code"],
            "prior_days": str(previous),
            "current_days": str(current),
            "delta_days": str(delta),
            "exact_delta_fraction": str(exact),
            "sequential_rounding_delta": str(delta - once),
            "source_roles": roles,
            "dependency_group": case["dependency_group"],
            "runtime_threshold": None,
        }


def build():
    verify_runtime()
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    facts, snapshots = {}, {}
    for ticker in CIKS:
        artifact = SnapshotArtifact.model_validate_json(
            (OUT / ticker / "snapshot.json").read_bytes()
        )
        if str(artifact.snapshot.analysis.entity_id) != receipt["entities"][ticker]:
            raise ValueError("快照主体不符")
        facts[ticker] = validate(artifact, ticker)
        snapshots[ticker] = artifact.snapshot_sha256
    cases = json.loads((BASE / "review-cases.json").read_bytes())
    records = [
        calculate(c, facts[{"Microsoft": "MSFT", "Walmart": "WMT", "Oracle": "ORCL"}[c["issuer"]]])
        for c in cases
    ]
    for left, right in ((records[0], records[1]), (records[2], records[3])):
        if (
            left["source_roles"]["shared_balance"]["fact_id"]
            != right["source_roles"]["prior_opening"]["fact_id"]
            or left["source_roles"]["current_closing"]["fact_id"]
            != right["source_roles"]["shared_balance"]["fact_id"]
            or left["source_roles"]["current_amount"]["fact_id"]
            != right["source_roles"]["prior_amount"]["fact_id"]
        ):
            raise ValueError("相邻年度未共用同一事实身份")
    return {
        "comparisons": records,
        "qualified_primary_facts": sum(map(len, facts.values())),
        "snapshots": snapshots,
        "shared_fact_identities_verified": True,
        "original_review_response_sha256": sha((BASE / "review-response.json").read_bytes()),
        "new_gold": 0,
        "threshold_selected": False,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = encoded(build())
    if args.write:
        write_new(OUT / "calculation.json", raw)
    elif not args.check or (OUT / "calculation.json").read_bytes() != raw:
        raise ValueError("冻结算式与真实快照不符")
    sys.stdout.write(
        encoded(
            {"facts": 19, "snapshots": 3, "comparisons": 5, "calculation_sha256": sha(raw)}
        ).decode()
    )
