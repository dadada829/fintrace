"""从四份已曝光 HTML 原件准备追加复核候选，保留空标签和真实来源。"""

# ruff: noqa: E402

from __future__ import annotations

import hashlib
import json
import socket
import sys
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory

from app.facts.authority import candidate_order_key, table_authority
from app.facts.extractor import extract_facts
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_document
from app.rules.catalog import REVENUE

PRIOR = ROOT / "docs/review/2026-10-24-p5-r09-counterclass-candidates"
EXPOSURE = (
    ROOT / "docs/review/2026-10-25-p5-r10-comparability-evidence/dataset-with-comparability.json"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("已有复核证据不一致，不覆盖")
    else:
        path.write_bytes(raw)


def read_source(case_id):
    source = next(
        s for s in json.loads((PRIOR / "sources.json").read_bytes()) if s["id"] == case_id
    )
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    exposed = [
        d
        for d in json.loads(EXPOSURE.read_bytes())["documents"]
        if d["file_sha256"] == source["sha256"]
    ]
    if (
        source["cik"] in protected
        or len(exposed) != 1
        or not exposed[0]["content_exposed"]
        or exposed[0]["split"] != "dev"
    ):
        raise ValueError("来源未获既有开发曝光资格，不读取正文")
    path = ROOT / "backend/var/p5-r09-research-20261024" / source["file"]
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or sha(raw) != source["sha256"]:
        raise ValueError("原件摘要变化")
    return source | {
        "local_path": path.relative_to(ROOT).as_posix(),
        "exposure_doc_id": exposed[0]["doc_id"],
    }, raw


def meta_source_revenue(parsed, end):
    """仅摘录 Meta 原表内显式概念/期间源格，不构造 FactCandidate。"""
    found = []
    for table in parsed.tables:
        if (
            table.title != "CONSOLIDATED STATEMENTS OF INCOME"
            or table_authority(table) != "statement"
            or table.currency != "USD"
            or table.scale != 1_000_000
        ):
            continue
        for (row, col), concept in table.cell_concepts.items():
            period = table.cell_periods.get((row, col))
            if (
                concept != "RevenueFromContractWithCustomerExcludingAssessedTax"
                or table.grid[row][0] != "Revenue"
                or period is None
                or period[0] != str(end)
                or period[1] is None
                or table.cell_currencies.get((row, col)) != "USD"
            ):
                continue
            value = parse_number(table.grid[row][col])
            if value is None:
                raise ValueError("原表数值不可解析")
            found.append(
                {
                    "role": "revenue",
                    "candidate": None,
                    "evidence_kind": "issuer_inline_xbrl_cell_only",
                    "measurement": {
                        "value": value,
                        "scale": table.scale,
                        "period_start": date.fromisoformat(period[1]),
                        "period_end": end,
                    },
                    "source_table_ordinal": table.ordinal,
                    "source_cell": [row, col],
                    "source_concept": concept,
                    "source_context_ref": table.cell_context_refs[(row, col)],
                    "raw_cell": table.grid[row][col],
                    "raw_row": table.grid[row],
                    "table_title": table.title,
                    "admission_blocker": (
                        "原生抽取器未对一对多概念及裸 Revenue 标签消歧，未产收入候选"
                    ),
                }
            )
    if len(found) != 1:
        raise ValueError("Meta 来源级收入源格不唯一")
    return found[0]


def prepare_growth(display_id, case_id):
    source, raw = read_source(case_id)
    parsed = parse_document(raw, filename=source["file"])
    all_facts, _ = extract_facts(parsed.tables, parsed.blocks)
    facts = [
        f
        for f in all_facts
        if f.metric_code in {*REVENUE, "cfo_operating"}
        and f.source_authority == "statement"
        and f.scope == "consolidated"
        and f.currency == "USD"
        and f.period_type == "duration"
        and f.period_precision == "exact"
        and f.is_complete()
    ]
    current_end = max(f.period_end for f in facts)
    if str(current_end) != source["period_end"]:
        raise ValueError("本期不是固定原件年度")
    previous_end = max(f.period_end for f in facts if f.period_end < current_end)
    chosen = []
    periods = []
    for end in (previous_end, current_end):
        for role, codes in (("revenue", set(REVENUE)), ("cfo", {"cfo_operating"})):
            candidates = sorted(
                [f for f in facts if f.period_end == end and f.metric_code in codes],
                key=candidate_order_key,
            )
            if not candidates and case_id == "N4" and role == "revenue":
                chosen.append(meta_source_revenue(parsed, end))
                continue
            if (
                not candidates
                or len({(f.value, f.scale, f.period_start, f.metric_code) for f in candidates}) != 1
            ):
                observed = [
                    (
                        f.metric_code,
                        str(f.value),
                        f.scale,
                        str(f.period_start),
                        f.source_table_ordinal,
                    )
                    for f in candidates
                ]
                raise ValueError(f"{case_id} {end} {role}：合并主表缺失或歧义 {observed}")
            fact = candidates[0]
            if fact.period_start is None:
                raise ValueError("年度起点缺失")
            table = next(t for t in parsed.tables if t.ordinal == fact.source_table_ordinal)
            row, col = fact.source_cell
            chosen.append(
                {
                    "role": role,
                    "candidate": asdict(fact),
                    "evidence_kind": "native_p2_candidate",
                    "measurement": {
                        "value": fact.value,
                        "scale": fact.scale,
                        "period_start": fact.period_start,
                        "period_end": fact.period_end,
                    },
                    "raw_cell": table.grid[row][col],
                    "raw_row": table.grid[row],
                    "table_title": table.title,
                }
            )
        if chosen[-1]["measurement"]["period_start"] != chosen[-2]["measurement"]["period_start"]:
            raise ValueError("同年度收入和现金流起点不一致")
        start = chosen[-1]["measurement"]["period_start"]
        periods.append(
            {
                "kind": "duration",
                "start": str(start),
                "end": str(end),
                "days": (end - start).days + 1,
            }
        )
    if (
        chosen[0]["measurement"]["period_end"] + timedelta(days=1)
        != chosen[2]["measurement"]["period_start"]
        or abs(periods[0]["days"] - periods[1]["days"]) > 1
    ):
        raise ValueError("连续完整年度或一天容差不符")
    amounts = [Fraction(c["measurement"]["value"]) * c["measurement"]["scale"] for c in chosen]
    if amounts[0] <= 0 or amounts[1] <= 0:
        raise ValueError("前期基数必须为正")
    rev = (amounts[2] - amounts[0]) / amounts[0]
    cfo = (amounts[3] - amounts[1]) / amounts[1]
    with localcontext() as context:
        context.prec = 28
        math = {
            name: {
                "fraction": str(v),
                "decimal28": str(Decimal(v.numerator) / Decimal(v.denominator)),
            }
            for name, v in (
                ("revenue_growth", rev),
                ("cfo_growth", cfo),
                ("growth_difference", rev - cfo),
            )
        }
    return {
        "display_id": display_id,
        "rule_code": "R06",
        "source": source,
        "periods": periods,
        "case_id": f"dev:sec-{source['cik']}-fy{source['fiscal_year']}:R06:{current_end}",
        "cells": chosen,
        "calculation": math,
        "proposed_label": None,
        "review_actor": None,
        "question": "就这两个完整年度的营收与经营现金流变化，是否值得按 R06 单独提醒？",
        "native_tables": len(parsed.tables),
        "native_input_status": "revenue_missing" if case_id == "N4" else "four_complete_candidates",
        "runtime_admitted": False,
    }


def prepare_policy():
    source, raw = read_source("N2")
    parsed = parse_document(raw, filename=source["file"])
    impact = (
        "The adoption of this ASU did not have an impact on the company's consolidated "
        "financial position or results of operations."
    )
    blocks = [b for b in parsed.blocks if impact in b.text]
    if len(blocks) != 1:
        raise ValueError("必须唯一定位 Chevron 实际采用及影响原文")
    block = blocks[0]
    if "2023-09" not in block.text or "has adopted" not in block.text:
        raise ValueError("采用事实不符")
    index = parsed.blocks.index(block)
    return {
        "display_id": "C4",
        "rule_code": "R12",
        "source": source,
        "case_id": "dev:sec-93410-fy2025:R12:asu-2023-09",
        "period": {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"},
        "event_key": "ASU-2023-09:SEC-93410:FY2025-adoption",
        "dependency_keys": ["standard:ASU-2023-09", "entity:93410:FY2025"],
        "source_block": asdict(block),
        "block_sha256": sha(block.text.encode()),
        "nearby_blocks": [asdict(b) for b in parsed.blocks[max(0, index - 1) : index + 2]],
        "source_supported_impact": "no_impact_on_financial_position_or_results_of_operations",
        "issuer_adoption_date": None,
        "disclosed_on": None,
        "classification": None,
        "material": None,
        "proposed_label": None,
        "review_actor": None,
        "question": (
            "已采用并扩展所得税披露，发行人声明对合并财务状况及经营结果无影响；"
            "此项是否值得按 R12 单独提醒？"
        ),
        "runtime_admitted": False,
        "qualification_open": ["精确首次披露日期未登记", "分类及重大性待实际复核"],
    }


def build():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("候选准备不允许网络")):
        cases = [
            prepare_growth(display, case)
            for display, case in (("C1", "N1"), ("C2", "N3"), ("C3", "N4"))
        ]
        cases.append(prepare_policy())
    return cases


def main():
    cases = build()
    write_new(BASE / "candidates.json", encoded(cases))
    runtime = [
        *sorted((ROOT / "backend/app/facts").glob("*.py")),
        *sorted((ROOT / "backend/app/ingest").glob("*.py")),
    ]
    write_new(
        BASE / "bindings.json",
        encoded({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in runtime}),
    )
    sys.stdout.write(
        encoded(
            [
                {"id": c["display_id"], "rule": c["rule_code"], "math": c.get("calculation")}
                for c in cases
            ]
        ).decode()
    )


if __name__ == "__main__":
    main()
