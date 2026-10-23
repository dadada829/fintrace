"""四份已曝光 Amazon 原件的表格收入资格；不改变通用抽取器。"""

# ruff: noqa: E402
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r07-admission-20261023"
PACKET = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1"
REVIEW = ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes
from scripts.p5_development_data import write_new as write_new

from app.facts.authority import table_authority
from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource
from app.ingest.normalize import parse_number

ROLE_METRIC = {"revenue": "net_sales"}
CONCEPTS = {"net_sales": "RevenueFromContractWithCustomerExcludingAssessedTax"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_implementation():
    manifest = json.loads((OUT / "input-manifest.json").read_bytes())
    for name, digest in manifest["native_implementation"].items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("原生摄取实现变化: " + name)
    for name, digest in manifest["review_inputs"].items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("既有本人意见或来源变化: " + name)


def load():
    verify_implementation()
    for entry in json.loads((REVIEW / "SHA256SUMS.json").read_bytes())["files"]:
        p = (ROOT / entry["path"]).resolve()
        if not p.is_relative_to(ROOT) or sha(p.read_bytes()) != entry["sha256"]:
            raise ValueError("既有展示/复核变化")
    cases = json.loads((PACKET / "cases.json").read_bytes())[4:]
    if [c["display_id"] for c in cases] != ["S5", "S6", "S7"]:
        raise ValueError("仅接受已曝光三案")
    specs = {s["source_id"]: s for s in json.loads((PACKET / "sources.json").read_bytes())}
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    keys = ["amzn-2022", "amzn-2023", "amzn-2024", "amzn-2025"]
    for key in keys:
        if specs[key]["entity_key"] != "1018724" or specs[key]["entity_key"] in protected:
            raise ValueError("来源与已曝光主体不符")
    return cases, {k: specs[k] for k in keys}, None


def read_original(spec):
    p = (ROOT / spec["local_path"]).resolve()
    if not p.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件超出已曝光缓存")
    raw = p.read_bytes()
    if sha(raw) != spec["source_sha256"]:
        raise ValueError("原件摘要变化")
    return raw


def rows_for_source(cases, key):
    rows = {}
    for case in cases:
        for cell in case["source_cells"].values():
            if cell["source_id"] == key:
                rows.setdefault(
                    (cell["table_ordinal"], cell["row"], cell["col"]), ("revenue", cell)
                )
    return list(rows.values())


def candidate(parsed, raw, spec, role, cell):
    metric = ROLE_METRIC[role]
    table = next(t for t in parsed.tables if t.ordinal == cell["table_ordinal"])
    loc = cell["row"], cell["col"]
    period = cell["period"]
    context_ref = table.cell_context_refs.get(loc)
    contexts = dict(
        re.findall(
            r'<xbrli:context\s+id="([^"]+)"[^>]*>(.*?)</xbrli:context>',
            raw.decode("utf-8"),
            re.S | re.I,
        )
    )
    context = contexts.get(context_ref, "")
    identifier = re.search(
        r"<xbrli:identifier\b[^>]*>\s*(\d+)\s*</xbrli:identifier>", context, re.I
    )
    if (
        cell["source_sha256"] != spec["source_sha256"]
        or sha(json_bytes(table.grid)) != cell["table_sha256"]
        or sha(json_bytes(table.grid[loc[0]])) != cell["row_sha256"]
        or table.raw_text_at(*loc) != cell["raw_text"]
        or table.cell_concepts.get(loc) != CONCEPTS[metric]
        or table.cell_periods.get(loc) != (period["end"], period["start"])
        or table.cell_currencies.get(loc) != "USD"
        or (table.unit, table.scale, table.currency) != ("million", 1000000, "USD")
        or context_ref != cell["context_ref"]
        or sha(context.encode()) != cell["context_sha256"]
        or identifier is None
        or identifier[1].lstrip("0") != spec["entity_key"].lstrip("0")
        or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", context, re.I)
    ):
        raise ValueError("源格、合并主体、概念、完整期间或单位资格不符")
    value = parse_number(table.raw_text_at(*loc))
    expected = Decimal(cell["display_value"]) if "display_value" in cell else Decimal(cell["value"])
    if value != expected or (
        "value_unit" in cell and value * table.scale != Decimal(cell["value"])
    ):
        raise ValueError("显示金额与美元金额混淆；禁止二次换算倍率")
    return FactCandidate(
        metric_code=metric,
        value=value,
        source_table_ordinal=table.ordinal,
        source_cell=loc,
        label=next(
            (s for s in table.grid[loc[0]][: loc[1]] if s and parse_number(s) is None), metric
        ),
        period_end=date.fromisoformat(period["end"]),
        period_start=date.fromisoformat(period["start"]) if period["start"] else None,
        period_type=PeriodType(period["kind"]),
        scope=Scope.CONSOLIDATED,
        unit=table.unit,
        scale=table.scale,
        currency=table.currency,
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource(table.unit_source),
        confidence=Decimal("1"),
        source_authority=table_authority(table),
        source_format=table.extractor.value,
        source_concept=CONCEPTS[metric],
    )
