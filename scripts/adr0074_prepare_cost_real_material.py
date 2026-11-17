"""Freeze and assess a public Costco FY2025 10-K candidate without P5/DB writes."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import httpx

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from scripts.p1_fetch_samples import UA

EVIDENCE_ROOT = ROOT / "docs/implementation/2026-11-16-adr0074-m1-evidence"
OUT = EVIDENCE_ROOT / "cost-fy2025-v2"
CIK = "0000909832"
REPORT_END = "2025-08-31"
SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def save(name: str, value: object) -> None:
    with (OUT / name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n")


def acquire(client: httpx.Client, url: str, name: str) -> bytes:
    archive, receipt_path = OUT / (name + ".gz"), OUT / (name + "-receipt.json")
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_bytes())
        if receipt["status"] != 200 or receipt["url"] != url:
            raise ValueError("保留既有失败，不自动重试或更换原件")
        raw = gzip.decompress(archive.read_bytes())
        if sha(raw) != receipt["sha256"] or len(raw) != receipt["bytes"]:
            raise ValueError("冻结原件变化")
        return raw
    response = client.get(url)
    raw = response.content
    save(
        name + "-receipt.json",
        {
            "url": url,
            "status": response.status_code,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "bytes": len(raw),
            "sha256": sha(raw),
            "automatic_retries": 0,
            "redirects": 0,
        },
    )
    with archive.open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0))
    response.raise_for_status()
    return raw


def enum_value(value) -> str:
    return str(getattr(value, "value", value))


def fact_record(fact) -> dict:
    return asdict(fact) | {"missing": fact.missing()}


def main() -> None:
    global CIK, OUT, REPORT_END, SUBMISSIONS_URL
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cik", default=CIK, help="SEC Central Index Key")
    parser.add_argument("--report-end", default=REPORT_END, help="Fiscal year-end YYYY-MM-DD")
    parser.add_argument("--slug", default="cost-fy2025-v2", help="New evidence output directory")
    args = parser.parse_args()
    CIK = args.cik.zfill(10)
    REPORT_END = args.report_end
    OUT = EVIDENCE_ROOT / args.slug
    SUBMISSIONS_URL = f"https://data.sec.gov/submissions/CIK{CIK}.json"
    OUT.mkdir(parents=True, exist_ok=True)
    if any(
        (OUT / name).exists()
        for name in ("candidate-assessment.json", "source-tables.json", "extraction.json")
    ):
        raise SystemExit("已有完整或部分评估产物；保留原结果，不覆盖")
    with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=False) as client:
        submissions = json.loads(acquire(client, SUBMISSIONS_URL, "submissions.json"))
        recent = submissions["filings"]["recent"]
        positions = [
            index
            for index, form in enumerate(recent["form"])
            if form == "10-K" and recent["reportDate"][index] == REPORT_END
        ]
        if len(positions) != 1:
            raise ValueError(f"目标财年 10-K 不唯一: {len(positions)}")
        index = positions[0]
        accession = recent["accessionNumber"][index]
        primary = recent["primaryDocument"][index]
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{int(CIK)}/"
            f"{accession.replace('-', '')}/{primary}"
        )
        original = acquire(client, url, "cost-fy2025.htm")

    parsed = parse_document(original, filename=primary)
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    revenue_codes = {"total_revenue", "net_sales", "total_operating_revenue"}
    target_date = datetime.fromisoformat(REPORT_END).date()
    revenue_prior_ends = {
        fact.period_end
        for fact in facts
        if fact.metric_code in revenue_codes
        and fact.period_type is not None
        and enum_value(fact.period_type) == "duration"
        and fact.period_end is not None
        and fact.period_end < target_date
        and enum_value(fact.scope) == "consolidated"
    }
    cfo_prior_ends = {
        fact.period_end
        for fact in facts
        if fact.metric_code == "cfo_operating"
        and fact.period_type is not None
        and enum_value(fact.period_type) == "duration"
        and fact.period_end is not None
        and fact.period_end < target_date
        and enum_value(fact.scope) == "consolidated"
    }
    prior_date = max(revenue_prior_ends & cfo_prior_ends, default=None)
    comparison_end = prior_date.isoformat() if prior_date else ""

    def matching(codes: set[str], end, kind: str) -> list:
        return [
            fact
            for fact in facts
            if fact.metric_code in codes
            and fact.period_end is not None
            and fact.period_end.isoformat() == end
            and fact.period_type is not None
            and enum_value(fact.period_type) == kind
            and enum_value(fact.scope) == "consolidated"
        ]

    roles = {
        "R01": {
            "assets": matching({"total_assets"}, REPORT_END, "point_in_time"),
            "liabilities": matching({"total_liabilities"}, REPORT_END, "point_in_time"),
            "equity": matching({"total_equity"}, REPORT_END, "point_in_time"),
        },
        "R02": {
            "assets": matching({"total_assets"}, REPORT_END, "point_in_time"),
            "current": matching({"total_current_assets"}, REPORT_END, "point_in_time"),
            "noncurrent": matching({"total_noncurrent_assets"}, REPORT_END, "point_in_time"),
        },
        "R03": {
            "liabilities": matching({"total_liabilities"}, REPORT_END, "point_in_time"),
            "current": matching({"total_current_liabilities"}, REPORT_END, "point_in_time"),
            "noncurrent": matching({"total_noncurrent_liabilities"}, REPORT_END, "point_in_time"),
        },
        "R04": {
            "revenue": matching(revenue_codes, REPORT_END, "duration"),
            "cost": matching({"cost_of_revenue"}, REPORT_END, "duration"),
            "gross_profit": matching({"gross_profit"}, REPORT_END, "duration"),
        },
        "R06": {
            "revenue_target": matching(revenue_codes, REPORT_END, "duration"),
            "revenue_comparison": matching(revenue_codes, comparison_end, "duration"),
            "cfo_target": matching({"cfo_operating"}, REPORT_END, "duration"),
            "cfo_comparison": matching({"cfo_operating"}, comparison_end, "duration"),
        },
        "R09": {
            "goodwill": matching({"goodwill"}, REPORT_END, "point_in_time"),
            "equity": matching({"total_equity"}, REPORT_END, "point_in_time"),
        },
    }

    all_selected = [
        fact for rule_roles in roles.values() for choices in rule_roles.values() for fact in choices
    ]
    selected = list({id(fact): fact for fact in all_selected}.values())
    table_ordinals = {fact.source_table_ordinal for fact in selected}
    role_status = {
        rule: {
            role: {
                "count": len(choices),
                "unique": len(choices) == 1,
                "candidates": [fact_record(fact) for fact in choices],
            }
            for role, choices in rule_roles.items()
        }
        for rule, rule_roles in roles.items()
    }

    def unique(rule: str, role: str):
        values = roles[rule][role]
        return values[0] if len(values) == 1 else None

    arithmetic = {}
    equations = {
        "R01": ("assets", "liabilities", "equity"),
        "R02": ("assets", "current", "noncurrent"),
        "R03": ("liabilities", "current", "noncurrent"),
        "R04": ("revenue", "cost", "gross_profit"),
    }
    for rule, labels in equations.items():
        values = [unique(rule, label) for label in labels]
        compatible = (
            all(values)
            and len({fact.currency for fact in values}) == 1
            and len({fact.scale for fact in values}) == 1
            and len({fact.unit for fact in values}) == 1
        )
        if compatible:
            numbers = [Decimal(str(fact.value)) for fact in values]
            arithmetic[rule] = {
                "compatible_currency_unit_scale": True,
                "residual": str(numbers[0] - numbers[1] - numbers[2]),
                "values": {
                    label: str(number) for label, number in zip(labels, numbers, strict=True)
                },
            }
        else:
            arithmetic[rule] = {"compatible_currency_unit_scale": False}

    current_cfo, prior_cfo = unique("R06", "cfo_target"), unique("R06", "cfo_comparison")
    comparisons = {}
    if current_cfo and prior_cfo:
        cfo_growth = Decimal(str(current_cfo.value)) / Decimal(str(prior_cfo.value)) - 1
        for revenue_metric in sorted(revenue_codes):
            current_revenue = matching({revenue_metric}, REPORT_END, "duration")
            prior_revenue = matching({revenue_metric}, comparison_end, "duration")
            if len(current_revenue) == len(prior_revenue) == 1:
                growth = (
                    Decimal(str(current_revenue[0].value)) / Decimal(str(prior_revenue[0].value))
                    - 1
                )
                comparisons[revenue_metric] = {
                    "revenue_growth": str(growth),
                    "cfo_growth": str(cfo_growth),
                    "divergence": str(growth - cfo_growth),
                    "candidate_threshold": "0.0000",
                }
    arithmetic["R06"] = {
        "periods": [comparison_end, REPORT_END] if comparison_end else [],
        "period_day_counts": {
            "comparison": (
                (prior_cfo.period_end - prior_cfo.period_start).days + 1
                if prior_cfo and prior_cfo.period_start
                else None
            ),
            "target": (
                (current_cfo.period_end - current_cfo.period_start).days + 1
                if current_cfo and current_cfo.period_start
                else None
            ),
        },
        "revenue_basis_candidates": comparisons,
        "qualification": "requires a frozen approved revenue basis and policy context",
    }

    goodwill, equity = unique("R09", "goodwill"), unique("R09", "equity")
    if goodwill and equity and Decimal(str(equity.value)) > 0:
        arithmetic["R09"] = {
            "goodwill_to_equity": str(Decimal(str(goodwill.value)) / Decimal(str(equity.value))),
            "threshold_used": "0.0500 (approved for non-production isolated validation only)",
        }
    else:
        arithmetic["R09"] = {"qualified_inputs_complete": False}

    save(
        "candidate-assessment.json",
        {
            "classification": "real_public_source_candidate_not_m1_acceptance",
            "issuer": submissions["name"],
            "cik": str(int(CIK)),
            "fiscal_year": int(REPORT_END[:4]),
            "report_end": REPORT_END,
            "filing_date": recent["filingDate"][index],
            "accession": accession,
            "official_url": url,
            "source_sha256": sha(original),
            "source_bytes": len(original),
            "parser_sha256": sha((ROOT / "backend/app/ingest/parser.py").read_bytes()),
            "extractor_sha256": sha((ROOT / "backend/app/facts/extractor.py").read_bytes()),
            "table_count": len(parsed.tables),
            "block_count": len(parsed.blocks),
            "fact_candidate_count": len(facts),
            "required_role_candidates": role_status,
            "arithmetic_preview": arithmetic,
            "unrelated_extraction_gaps": [asdict(gap) for gap in gaps],
            "new_database_writes": 0,
            "new_model_calls": 0,
            "new_model_cost_cny": "0",
            "m1_passed": False,
            "acceptance_gaps": [
                (
                    "the frozen candidate still requires M1 source qualifica"
                    "tion, product access, matched read-only binding, P5 inp"
                    "ut registration, grant readback and P7 acceptance"
                ),
                (
                    "preparation remains an offline source dossier until mat"
                    "ching P5 v3 source context, product access, read-only b"
                    "inding and grant evidence exist"
                ),
                (
                    "R06 revenue basis must be bound to an approved P5 polic"
                    "y; R06/R09 candidate thresholds are non-production isol"
                    "ated-validation values only"
                ),
            ],
        },
    )
    save(
        "source-tables.json",
        [
            {
                "ordinal": table.ordinal,
                "title": table.title,
                "statement_kind": table.statement_kind,
                "grid": table.grid,
                "unit": table.unit,
                "scale": table.scale,
                "currency": table.currency,
                "raw_overrides": {str(key): value for key, value in table.raw_overrides.items()},
            }
            for table in parsed.tables
            if table.ordinal in table_ordinals
        ],
    )
    save(
        "extraction.json",
        {
            "classification": "source_fact_candidates_not_registered_facts",
            "selected_candidates": [fact_record(fact) for fact in selected],
            "parser_warnings": parsed.warnings,
            "database_writes": 0,
            "new_model_calls": 0,
            "new_model_cost_cny": "0",
        },
    )
    print(
        json.dumps(
            {
                "output": str(OUT),
                "report_url": url,
                "source_sha256": sha(original),
                "fact_candidates": len(facts),
                "selected_candidates": len(selected),
                "required_roles": {
                    rule: {role: len(candidates) for role, candidates in items.items()}
                    for rule, items in roles.items()
                },
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
