"""Rubrik/SentinelOne 真实失败页与 Okta 迁移页：英文年度标题和年份列关联。"""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.ingest.models import BBox, Extractor, TableData
from app.ingest.parser import _enrich_table
from app.ingest.pdf_context import annotate_pdf_context
from app.ingest.periods import detect_period_columns


@pytest.fixture
def cases():
    return json.loads((Path(__file__).parent / "fixtures/p2/pdf-annual-header.json").read_bytes())


def restore(raw, page):
    table = TableData(
        grid=deepcopy(raw["grid"]),
        extractor=Extractor(raw["extractor"]),
        table_bbox=BBox(**raw["table_bbox"]),
        cell_bboxes={
            tuple(map(int, k.split(","))): BBox(**v) for k, v in raw["cell_bboxes"].items()
        },
        raw_overrides={tuple(map(int, k.split(","))): v for k, v in raw["raw_overrides"].items()},
        spans={tuple(map(int, k.split(","))): tuple(v) for k, v in raw["spans"].items()},
        source_fragments=tuple(raw["source_fragments"]),
    )
    annotate_pdf_context(table, page)
    return _enrich_table(table)


@pytest.mark.parametrize("index", [0, 1, 2], ids=["RBRK", "S", "OKTA-transfer"])
def test_actual_annual_heading_supplies_exact_period_and_keeps_amounts(cases, index):
    case = cases[index]
    current = []
    for raw in case["tables"]:
        table = restore(raw, case["page_dict"])
        # 期间补证不改写原始金额，也不绕过既有事实质量门。
        assert table.grid == raw["grid"]
        periods = detect_period_columns(table)
        # 一个物理金额列可有独立的 $／金额网格槽；它们必须仍只有三个期间。
        assert len(set(periods.values())) == 3
        assert {p.period_end for p in periods.values()} == {
            date(2026, 1, 31),
            date(2025, 1, 31),
            date(2024, 1, 31),
        }
        assert all(p.precision == "exact" for p in periods.values())
        assert all(p.period_start == date(p.period_end.year - 1, 2, 1) for p in periods.values())
        current.extend(c for c in extract_table(table).candidates if c.period_end.year == 2026)
    metrics = ("total_revenue", "cost_of_revenue", "gross_profit")
    if index == 0:
        for code, amount in zip(metrics, ("1316191", "261877", "1054314"), strict=True):
            assert {c.value for c in current if c.metric_code == code} == {Decimal(amount)}
    elif index == 1:
        # 共享几何期间修复了 $／金额槽错位；原页三指标及勾稽均必须正确，不能只放行。
        for code, amount in zip(metrics, ("1001278", "259177", "742101"), strict=True):
            assert {c.value for c in current if c.metric_code == code} == {Decimal(amount)}
        assert Decimal("1001278") - Decimal("259177") == Decimal("742101")
    else:
        # Okta 的旧低质量视图继续拒收；新对齐视图另有真实原页回归。
        assert not [c for c in current if c.metric_code in metrics]


@pytest.mark.parametrize(
    "heading",
    [
        "Three Months Ended January 31,",
        "As of January 31,",
        "Year Ended January 32,",
    ],
)
def test_nonannual_or_invalid_heading_never_upgrades_year_precision(cases, heading):
    case = cases[0]
    page = deepcopy(case["page_dict"])
    for block in page["blocks"]:
        for line in block.get("lines", []):
            if "Year Ended January 31," in " ".join(s["text"] for s in line["spans"]):
                line["spans"] = [{"text": heading}]
    table = restore(case["tables"][0], page)
    assert not any(p.precision == "exact" for p in detect_period_columns(table).values())


@pytest.mark.parametrize("change", ["conflicting", "distant", "off_column"])
def test_ambiguous_or_unrelated_annual_heading_is_not_borrowed(cases, change):
    case = cases[0]
    page = deepcopy(case["page_dict"])
    for block in page["blocks"]:
        for line in list(block.get("lines", [])):
            if "Year Ended January 31," not in " ".join(s["text"] for s in line["spans"]):
                continue
            if change == "conflicting":
                duplicate = deepcopy(line)
                duplicate["spans"] = [{"text": "Three Months Ended January 31,"}]
                block["lines"].append(duplicate)
            elif change == "distant":
                line["bbox"][1] -= 60
                line["bbox"][3] -= 60
            else:
                line["bbox"][0] -= 300
                line["bbox"][2] -= 300
    table = restore(case["tables"][0], page)
    assert all(p.precision == "year" for p in detect_period_columns(table).values())


def test_conflicting_column_month_days_are_not_overridden_by_shared_annual_heading(cases):
    case = cases[0]
    page = deepcopy(case["page_dict"])
    for block in page["blocks"]:
        for line in list(block.get("lines", [])):
            if " ".join(s["text"] for s in line["spans"]) == "2026":
                x0, _y0, x1, y1 = line["bbox"]
                for text in ("1月31日", "2月28日"):
                    block["lines"].append(
                        {
                            "spans": [{"text": text}],
                            "bbox": [x0, y1 + 1, x1, y1 + 4],
                        }
                    )
    table = restore(case["tables"][0], page)
    periods = detect_period_columns(table)
    assert len(set(periods.values())) == 3
    assert periods[min(periods)].precision == "year"
