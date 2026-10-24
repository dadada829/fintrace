"""重放既有 R10 三候选的官方完整期间、GAAP 源格和画像/成本补证；不批准同业。"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import socket
import sys
from dataclasses import asdict
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest
from app.facts.extractor import extract_facts
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_document

from scripts.p3_public_corpus import inventory

PROFILES = {
    "team-2025": {
        "entity_key": "1650372",
        "target": "msft-2025",
        "period": ("2024-07-01", "2025-06-30"),
        "filing_date": "2025-08-15",
        "table": 30,
        "col": 6,
        "rows": (7, 8, 9),
        "values": ("5215304", "894851", "4320453"),
        "scale": 1000,
        "blocks": (
            (275, "We derive a majority"),
            (633, "Cost of revenues primarily"),
            (845, "The accompanying consolidated"),
        ),
        "context_summary": "主要收入来自 Jira、Confluence 和 Jira Service Management；成本包括员工及股份薪酬、云托管、折旧、支持、无形资产摊销与分摊费用，使用 U.S. GAAP。",
    },
    "otex-2025": {
        "entity_key": "1002638",
        "target": "msft-2025",
        "period": ("2024-07-01", "2025-06-30"),
        "filing_date": "2025-08-07",
        "table": 89,
        "col": 3,
        "rows": (8, 15, 16),
        "values": ("5168405", "1434118", "3734287"),
        "scale": 1000,
        "blocks": (
            (120, "OpenText is an Information"),
            (1107, "Non-GAAP-based net income"),
            (1984, "These Consolidated Financial Statements"),
        ),
        "context_summary": "信息管理软件与服务，含云、支持、许可证及专业服务；GAAP 毛利与剔除技术无形资产摊销和股份薪酬的 Non-GAAP 毛利分开，不能以调整后毛利替代。主表以美元和 U.S. GAAP 编制。",
    },
    "w-2025": {
        "entity_key": "1616707",
        "target": "amzn-2025",
        "period": ("2025-01-01", "2025-12-31"),
        "filing_date": "2026-02-19",
        "table": 28,
        "col": 18,
        "cols": (19, 18, 18),
        "rows": (5, 6, 7),
        "values": ("12457", "8692", "3765"),
        "scale": 1_000_000,
        "blocks": (
            (114, "Wayfair is the destination"),
            (722, "Our financial statements are"),
            (880, "Product Costs:"),
            (881, "Shipping and Fulfillment Costs:"),
        ),
        "context_summary": "家居商品电商并经营实体店；商品成本含返利抵减，运输/履约成本含设施租金、折旧及人员股份薪酬，并受供应商物流服务费抵减。GAAP 口径不等同于调整后毛利或 Amazon 的合并成本分类。",
    },
}
METRICS = ("total_revenue", "cost_of_revenue", "gross_profit")
CONCEPTS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "CostOfGoodsAndServicesSold",
    "GrossProfit",
)
TARGET_CONTEXT = {
    "msft-2025": ((86, "We operate our business"), (864, "Cost of revenue includes:")),
    "amzn-2025": (
        (59, "We have organized our operations"),
        (376, "Cost of sales primarily"),
        (383, "Fulfillment costs primarily"),
    ),
}


def encoded(value):
    return (
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n"
    ).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def visible(raw):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def read(spec):
    path = (ROOT / spec["local_path"]).resolve()
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("本批只读已登记的开发原件缓存")
    raw = path.read_bytes()
    if sha(raw) != spec.get("sha256", spec.get("source_sha256")):
        raise ValueError("原件摘要变化")
    if "bytes" in spec and len(raw) != spec["bytes"]:
        raise ValueError("原件字节数变化")
    return raw


def blocks(parsed, specs):
    result = []
    for ordinal, anchor in specs:
        text = parsed.blocks[ordinal].text or ""
        if not text.startswith(anchor):
            raise ValueError("实际核对的画像/成本/GAAP 段落变化")
        result.append(
            {
                "block_ordinal": ordinal,
                "block_sha256": sha(text.encode()),
                "anchor": anchor,
            }
        )
    return result


def monetary_cell(raw, table, source, profile, index):
    row = profile["rows"][index]
    col = profile.get("cols", (profile["col"],) * 3)[index]
    loc = (row, col)
    start, end = profile["period"]
    value = parse_number(table.raw_text_at(*loc))
    context_id = table.cell_context_refs.get(loc)
    context = re.search(
        r'<xbrli:context\s+id="'
        + re.escape(context_id or "")
        + r'".*?</xbrli:context>',
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if context is None:
        raise ValueError("源格缺 inline XBRL 期间上下文")
    context = context.group()
    identifier = re.search(
        r"<xbrli:identifier\b[^>]*>\s*(\d+)\s*</xbrli:identifier>",
        context,
        re.IGNORECASE,
    )
    if (
        value != Decimal(profile["values"][index])
        or table.source_authority != "statement"
        or table.scale != profile["scale"]
        or table.currency != "USD"
        or table.cell_currencies.get(loc) != "USD"
        or table.cell_periods.get(loc) != (end, start)
        or table.cell_concepts.get(loc) != CONCEPTS[index]
        or identifier is None
        or identifier[1].lstrip("0") != source["entity_key"].lstrip("0")
        or f"<xbrli:startDate>{start}</xbrli:startDate>" not in context
        or f"<xbrli:endDate>{end}</xbrli:endDate>" not in context
        or re.search(
            r"<xbrli:segment\b|<xbrldi:(?:explicit|typed)member\b",
            context,
            re.IGNORECASE,
        )
    ):
        raise ValueError("源格概念/金额/合并主体/完整期间/美元倍率不一致")
    return {
        "metric": METRICS[index],
        "table_ordinal": table.ordinal,
        "row": row,
        "col": col,
        "raw_text": table.raw_text_at(*loc),
        "row_sha256": sha(encoded(table.grid[row])),
        "display_value": str(value),
        "currency": "USD",
        "unit": table.unit,
        "scale": table.scale,
        "context_id": context_id,
        "context_sha256": sha(context.encode()),
        "concept": CONCEPTS[index],
    }


def build():
    source_specs = json.loads((BASE / "sources.json").read_bytes())
    if len(source_specs) != 6 or {
        (s["source_id"], s["kind"]) for s in source_specs
    } != {(key, kind) for key in PROFILES for kind in ("annual", "filing_index")}:
        raise ValueError("本批只接受既有三候选的三原件和三份索引")
    for spec in source_specs:
        if spec["entity_key"] != PROFILES[spec["source_id"]]["entity_key"] or not spec[
            "url"
        ].startswith(
            "https://www.sec.gov/Archives/edgar/data/" + spec["entity_key"] + "/"
        ):
            raise ValueError("候选主体或官方来源不符")
    screening_path = (
        ROOT
        / "docs/review/2026-10-18-p5-development-expansion/followup-v1/peer-source-screening.json"
    )
    screening = json.loads(screening_path.read_bytes())
    original_pairs = {(r["source_id"], r["target"]) for r in screening["records"]}
    if original_pairs != {(key, p["target"]) for key, p in PROFILES.items()}:
        raise ValueError("既有候选集合已变，不能沿用本批预先选择范围")
    target_specs = {
        s["source_id"]: s for s in json.loads((BASE / "targets.json").read_bytes())
    }
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if any(s["entity_key"] in protected for s in source_specs):
        raise ValueError("候选与受保护主体重合")
    target_data = {}
    for key, spec in target_specs.items():
        raw = read(spec)
        parsed = parse_document(raw, filename=key + ".html")
        snapshot_raw = (ROOT / spec["snapshot_path"]).read_bytes()
        artifact = json.loads(snapshot_raw)
        input_raw = (ROOT / spec["snapshot_path"]).with_name("inputs.json").read_bytes()
        inputs = json.loads(input_raw)
        if inputs["target"]["snapshot_sha256"] != artifact["snapshot_sha256"]:
            raise ValueError("目标快照与既有完整输入不一致")
        if spec["source_sha256"] not in {
            d["file_sha256"] for d in artifact["snapshot"]["analysis"]["documents"]
        }:
            raise ValueError("目标原件与既有开发快照不一致")
        target_data[key] = {
            "artifact": artifact,
            "snapshot_file_sha256": sha(snapshot_raw),
            "input_file_sha256": sha(input_raw),
            "information_cutoff": inputs["policy"]["information_cutoff"],
            "revenue_metric": inputs["policy"]["revenue_metric"],
            "context_blocks": blocks(parsed, TARGET_CONTEXT[key]),
        }
    cases = []
    for key, profile in PROFILES.items():
        source = next(
            s for s in source_specs if s["source_id"] == key and s["kind"] == "annual"
        )
        index_spec = next(
            s
            for s in source_specs
            if s["source_id"] == key and s["kind"] == "filing_index"
        )
        data, index_raw = read(source), read(index_spec).decode("utf-8")
        index_text = visible(index_raw)
        filing_date = re.search(r"Filing Date (\d{4}-\d{2}-\d{2})", index_text)[1]
        period_end = re.search(r"Period of Report (\d{4}-\d{2}-\d{2})", index_text)[1]
        if filing_date != profile["filing_date"] or period_end != profile["period"][1]:
            raise ValueError("SEC 申报日期或报告期变化")
        filename = source["url"].rsplit("/", 1)[-1]
        index_row = next(
            r
            for r in re.findall(
                r"<tr\b[^>]*>.*?</tr>", index_raw, re.IGNORECASE | re.DOTALL
            )
            if filename in r and "10-K" in r
        )
        indexed_bytes = int(visible(index_row).split()[-1])
        # SEC 传输页面会追加安全脚本；保留实收原文，不用索引大小冒充实收字节数。
        scripts = re.findall(
            rb"<script\b[^>]*>.*?</script>", data, re.IGNORECASE | re.DOTALL
        )
        script_bytes = sum(len(s) for s in scripts)
        if (
            len(data) - script_bytes != indexed_bytes
            or len(scripts) != 1
            or data.rsplit(scripts[0], 1)[1].strip() != b"</body></html>"
        ):
            raise ValueError("索引与实收字节差异不能由末端脚本解释")
        raw = data.decode("utf-8")
        parsed = parse_document(data, filename=filename)
        table = next(t for t in parsed.tables if t.ordinal == profile["table"])
        evidence = [monetary_cell(raw, table, source, profile, i) for i in range(3)]
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
        native = [
            f
            for f in facts
            if f.source_authority == "statement"
            and f.source_table_ordinal == table.ordinal
            and f.metric_code in METRICS
            and str(f.period_start) == profile["period"][0]
            and str(f.period_end) == profile["period"][1]
        ]
        native = json.loads(json.dumps([asdict(f) for f in native], default=str))
        if len(native) != (2 if key == "w-2025" else 3):
            raise ValueError("原生规则抽取覆盖变化，应重评来源准入")
        revenue, cost, gross = [
            Decimal(e["display_value"]) * e["scale"] for e in evidence
        ]
        prior_revenue = next(
            Decimal(r["candidate_revenue_usd"])
            for r in screening["records"]
            if r["source_id"] == key and "candidate_revenue_usd" in r
        )
        if revenue != prior_revenue:
            raise ValueError("SEC 主表收入与此前独立格式原件筛查值不同")
        if Fraction(revenue) - Fraction(cost) != Fraction(gross):
            raise ValueError("收入-成本与 GAAP 毛利不平衡")
        period = {
            "kind": "duration",
            "start": profile["period"][0],
            "end": profile["period"][1],
        }
        target = target_data[profile["target"]]
        target_snapshot = target["artifact"]["snapshot"]
        if period not in target_snapshot["analysis"]["periods"]:
            raise ValueError("目标与候选的完整年度期间不一致")
        target_revenue_metric = target["revenue_metric"]
        target_revenue = [
            f
            for f in target_snapshot["facts"]
            if f["period"] == period and f["metric_code"] == target_revenue_metric
        ]
        if len(target_revenue) != 1:
            raise ValueError("目标收入缺失或歧义")
        target_gp = [
            f
            for f in target_snapshot["facts"]
            if f["period"] == period and f["metric_code"] == "gross_profit"
        ]
        with localcontext() as context:
            context.prec = 28
            size_ratio = (
                Decimal(target_revenue[0]["value"])
                * target_revenue[0]["scale"]
                / revenue
            )
        blockers = [
            "independent_profile_receipts_missing",
            "size_band_policy_unconfigured",
            "business_mix_comparability_unreviewed",
            "cost_classification_comparability_unreviewed",
            "peer_statistical_policy_unconfigured",
        ]
        if not target_gp:
            blockers.append("target_gross_profit_missing")
        if key == "w-2025":
            blockers.append("native_peer_total_revenue_missing_net_revenue_label")
        cases.append(
            {
                "source_id": key,
                "target": profile["target"],
                "source_sha256": source["sha256"],
                "filing_date": filing_date,
                "filing_index_sha256": index_spec["sha256"],
                "information_cutoff": target["information_cutoff"],
                "available_at_cutoff": date.fromisoformat(filing_date)
                <= date.fromisoformat(target["information_cutoff"]),
                "period": period,
                "same_complete_period": True,
                "actual_period_days": (
                    date.fromisoformat(period["end"])
                    - date.fromisoformat(period["start"])
                ).days
                + 1,
                "sec_index_document_bytes": indexed_bytes,
                "received_original_bytes": len(data),
                "delivery_script_bytes": script_bytes,
                "stored_original_modified": False,
                "gaap_source_cells": evidence,
                "revenue_minus_cost_equals_gross_profit": True,
                "same_revenue_as_prior_screened_original": True,
                "native_statement_candidates": native,
                "context_blocks": blocks(parsed, profile["blocks"]),
                "assistant_context_summary": profile["context_summary"],
                "target_snapshot_sha256": target["artifact"]["snapshot_sha256"],
                "target_input_file_sha256": target["input_file_sha256"],
                "target_context_blocks": target["context_blocks"],
                "target_current_gross_profit_count": len(target_gp),
                "target_to_candidate_revenue_ratio": str(size_ratio),
                "blockers": blockers,
                "business_peer_admitted": False,
                "profile_review_receipt": None,
                "rule_gold": None,
                "runtime_input_changed": False,
            }
        )
    dataset = json.loads(
        (
            ROOT
            / "docs/review/2026-10-24-p5-r09-counterclass-candidates/dataset-with-r09.json"
        ).read_bytes()
    )
    for source in source_specs:
        if source["kind"] != "annual":
            continue
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(NAMESPACE_URL, source["url"] + "#sha256=" + source["sha256"])
                ),
                "file_sha256": source["sha256"],
                "family": source["family"],
                "split": "dev",
                "roles": ["peer", "annotation"],
                "content_exposed": True,
                "public_source_url": source["url"],
                "license_basis": "SEC 公开申报，仅本地开发核对。",
                "dependency_keys": [
                    source["family"],
                    f"entity:{source['entity_key']}:development-consumed",
                ],
            }
        )
    dataset = DatasetManifest.model_validate(dataset)
    summary = {
        "candidate_pairs": len(cases),
        "complete_period_matches": sum(c["same_complete_period"] for c in cases),
        "filing_dates_verified": len(cases),
        "gaap_equations_verified": len(cases),
        "raw_financial_cells_verified": sum(len(c["gaap_source_cells"]) for c in cases),
        "native_statement_candidates": sum(
            len(c["native_statement_candidates"]) for c in cases
        ),
        "new_annual_source_files": 3,
        "new_filing_index_metadata_files": 3,
        "new_annual_original_bytes": sum(
            s["bytes"] for s in source_specs if s["kind"] == "annual"
        ),
        "consumed_files": len(dataset.documents),
        "report_families": len({d.family for d in dataset.documents}),
        "business_peers_admitted": 0,
        "new_gold": 0,
        "cumulative_development_gold": 69,
        "database_writes": 0,
        "model_send_attempts": 0,
        "holdout_bodies_read": 0,
        "protected_entity_overlap": 0,
        "business_policy_changed": False,
        "prior_candidate_screening_sha256": sha(screening_path.read_bytes()),
    }
    paths = sorted((ROOT / "backend/app/ingest").glob("*.py")) + sorted(
        (ROOT / "backend/app/facts").glob("*.py")
    )
    implementation = {
        p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths
    }
    return {
        name: encoded(value)
        for name, value in {
            "cases.json": cases,
            "dataset-with-peer-followup.json": dataset.model_dump(mode="json"),
            "summary.json": summary,
            "implementation.json": implementation,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(
        socket.socket, "connect", side_effect=AssertionError("离线补证禁止网络")
    ):
        payloads = build()
    for name, raw in payloads.items():
        if args.write:
            (BASE / name).write_bytes(raw)
        elif (BASE / name).read_bytes() != raw:
            raise ValueError(f"R10 来源/期间/语境/台账变化：{name}")
    print(
        "R10: 3 complete-period matches, 3 filing dates, 9 source cells, 8 native candidates; peers admitted 0"
    )


if __name__ == "__main__":
    main()
