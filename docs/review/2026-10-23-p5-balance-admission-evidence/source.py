"""把已复核开发格子清单转换成 P2 候选；不改变通用抽取器和业务政策。"""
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
PRIVATE = ROOT / "backend/var/p5-balance-admission-20261023"
PACKET = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1"
REVIEW = ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes
from scripts.p5_development_data import write_new as write_new

from app.diligence.evaluation import RuleGold
from app.facts.authority import table_authority
from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource
from app.ingest.normalize import parse_number

ROLE_METRIC = {
    "goodwill": "goodwill",
    "total_equity": "total_equity",
    "prior_opening": "inventories",
    "shared_balance": "inventories",
    "current_closing": "inventories",
    "prior_amount": "cost_of_revenue",
    "current_amount": "cost_of_revenue",
}
CONCEPTS = {
    "goodwill": "Goodwill",
    "total_equity": "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "inventories": "InventoryNet",
    "cost_of_revenue": "CostOfGoodsAndServicesSold",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_implementation():
    manifest = json.loads((OUT / "input-manifest.json").read_bytes())
    hashes = manifest["production_implementation"]
    if sha(json_bytes(hashes)) != manifest["production_implementation_sha256"]:
        raise ValueError("生产实现清单摘要不符")
    for name, digest in hashes.items():
        path = (ROOT / name).resolve()
        if (
            not path.is_relative_to((ROOT / "backend").resolve())
            or sha(path.read_bytes()) != digest
        ):
            raise ValueError("生产摄取/计算实现已变化，不能复用本批资格")
    if (
        sha((REVIEW / "review.json").read_bytes()) != manifest["independent_review_sha256"]
        or sha((PACKET / "cases.json").read_bytes()) != manifest["reviewed_cases_sha256"]
    ):
        raise ValueError("本批绑定的原始本人意见或展示已变化")


def load():
    for entry in json.loads((REVIEW / "SHA256SUMS.json").read_bytes())["files"]:
        path = (ROOT / entry["path"]).resolve()
        if not path.is_relative_to(ROOT) or sha(path.read_bytes()) != entry["sha256"]:
            raise ValueError("既有展示/本人意见证据已变化")
    cases = json.loads((PACKET / "cases.json").read_bytes())[:4]
    if [c["display_id"] for c in cases] != ["S1", "S2", "S3", "S4"]:
        raise ValueError("只接受已展示四案")
    reviews = {r["case_id"]: r for r in json.loads((REVIEW / "review.json").read_bytes())}
    gold = {
        g["case_id"]: RuleGold.model_validate(g)
        for g in json.loads((REVIEW / "development-gold.json").read_bytes())
    }
    review_sha = sha((REVIEW / "review.json").read_bytes())
    for case in cases:
        r, g = reviews[case["case_id"]], gold[case["case_id"]]
        if (
            r["review_actor"] != "user"
            or not r["review_label"]
            or not g.triggered
            or g.review_receipt_sha256 != review_sha
            or g.source_sha256 != case["source_sha256"]
            or r["packet_case_sha256"] != sha(json_bytes(case))
        ):
            raise ValueError("来源清单未绑定既有本人复核正例")
    specs = {s["source_id"]: s for s in json.loads((PACKET / "sources.json").read_bytes())}
    selected = {
        cell.get("source_id", c["source_id"])
        for c in cases
        for role, cell in c["source_cells"].items()
        if role in ROLE_METRIC
    }
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    for key in selected:
        spec = specs[key]
        if spec["entity_key"] in protected or not spec["source_url"].startswith(
            "https://www.sec.gov/Archives/edgar/data/" + spec["entity_key"] + "/"
        ):
            raise ValueError("来源与保护主体或官方登记不符")
    return cases, {key: specs[key] for key in sorted(selected)}, gold


def read_original(spec):
    path = (ROOT / spec["local_path"]).resolve()
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件超出已曝光缓存范围")
    raw = path.read_bytes()
    if sha(raw) != spec["source_sha256"]:
        raise ValueError("已曝光原件摘要变化")
    return raw


def rows_for_source(cases, source_id):
    rows = {}
    for case in cases:
        for role, cell in case["source_cells"].items():
            if role not in ROLE_METRIC or cell.get("source_id", case["source_id"]) != source_id:
                continue
            key = (cell["table_ordinal"], cell["row"], cell["col"], ROLE_METRIC[role])
            rows.setdefault(key, (role, cell))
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
