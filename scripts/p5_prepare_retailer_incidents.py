"""补充实际零售库存事件，区分业务问题、周转方向与独立规则 gold。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest
from app.ingest.layout import html_blocks
from app.ingest.normalize import parse_number
from scripts import p5_expand_turnover_history as history
from scripts import p5_prepare_inventory_incident as parent
from scripts import p5_prepare_turnover_review as turnover
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r08-retailer-incidents-v1"
SELECTION = (
    {
        "current": "jwn-2022",
        "prior": "jwn-2021",
        "cik": "72333",
        "end": "2023-01-28",
        "cost_concept": "CostOfSalesAndRelatedBuyingAndOccupancyCosts",
        "subtracted_cost": True,
        "blocks": (347, 381),
        "quote": "clearing through excess inventory",
        "basis": "当期年报披露清理过剩库存、折扣超过原计划及其对毛利率的影响。",
        "cost_basis": "销售成本及相关采购、占用成本；按其自身两期一致口径核对。",
    },
    {
        "current": "kss-2022",
        "prior": "kss-2021",
        "cik": "885639",
        "end": "2023-01-28",
        "cost_concept": "CostOfGoodsAndServicesSold",
        "subtracted_cost": False,
        "blocks": (320, 317),
        "quote": "address inventory levels",
        "basis": "当期年报将毛利率下降的原因之一明确列为处理库存水平而增加永久折扣。",
        "cost_basis": "商品销售成本；采购及配送中心成本列在 SG&A，不能与包含这些成本的其他公司直接合并校准。",  # noqa: E501
    },
    {
        "current": "dg-2024",
        "prior": "dg-2023",
        "cik": "29534",
        "end": "2025-01-31",
        "cost_concept": "CostOfGoodsAndServicesSold",
        "subtracted_cost": False,
        "blocks": (1240, 528),
        "quote": "inventory markdowns",
        "basis": "当期已为预计随后关闭的门店确认库存折扣；毛利率说明亦提及折扣、商品结构及库存损坏。",  # noqa: E501
        "cost_basis": "商品销售成本；原格为千美元，按 inline XBRL 的 scale=3 转为美元。",
    },
)


def numeric_cell(parsed, spec, table, loc, concept, subtracted_cost=False):
    _, contexts, tags = parsed
    displayed = parse_number(table.grid[loc[0]][loc[1]])
    context = table.cell_context_refs.get(loc)
    period = table.cell_periods.get(loc)
    if (
        displayed is None
        or table.cell_concepts.get(loc) != concept
        or not context
        or context not in contexts
        or not period
        or table.cell_currencies.get(loc) != "USD"
        or re.search(
            r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b",
            contexts[context],
            re.IGNORECASE,
        )
    ):
        raise ValueError("源格缺少合格金额、美元币种或无分部日期上下文")
    options = []
    for (ctx, code, value), attributes in tags.items():
        if ctx != context or code != concept or value is None:
            continue
        for attrs in attributes:
            # 仅处理原 tag 明确为正的金额；不对真实负成本取绝对值。
            if (
                attrs.get("sign")
                or attrs.get("scale") not in {"3", "6"}
                or attrs.get("unitref") != table.cell_unit_refs.get(loc)
                or value < 0
            ):
                continue
            adjustment = "none"
            if displayed != value:
                if not (subtracted_cost and displayed < 0 and value > 0 and displayed == -value):
                    continue
                adjustment = "subtracted_cost_display_confirmed_by_positive_inline_value"
            options.append((value, int(attrs["scale"]), adjustment, attrs["name"]))
    if not options or len(set(options)) != 1:
        raise ValueError("显示值与 inline 原值、符号或倍率不一致")
    value, scale, adjustment, full_concept = options[0]
    return {
        "source_id": spec["source_id"],
        "source_sha256": spec["source_sha256"],
        "table_ordinal": table.ordinal,
        "row": loc[0],
        "col": loc[1],
        "raw_text": table.raw_overrides.get(loc, table.grid[loc[0]][loc[1]]),
        "display_value": str(displayed),
        "inline_value": str(value),
        "inline_scale": scale,
        "presentation_adjustment": adjustment,
        "inline_concept": full_concept,
        "currency": "USD",
        "value": str(value * (Decimal(10) ** scale)),
        "value_unit": "USD",
        "period": {
            "kind": "duration" if period[1] else "point_in_time",
            "start": period[1],
            "end": period[0],
        },
        "row_text": table.grid[loc[0]],
        "row_sha256": sha(json_bytes(table.grid[loc[0]])),
        "table_sha256": sha(json_bytes(table.grid)),
        "context_ref": context,
        "context_sha256": sha(contexts[context].encode()),
    }


def select(pool, end, concept, *, cost=False, subtracted_cost=False):
    cells = []
    for spec, parsed in pool:
        for table in parsed[0]:
            if cost and "EarningsPerShareDiluted" not in table.cell_concepts.values():
                continue
            if not cost and not history.is_balance_table(table):
                continue
            for loc, code in table.cell_concepts.items():
                period = table.cell_periods.get(loc)
                if code != concept or not period or period[0] != end or bool(period[1]) != cost:
                    continue
                if (
                    cost
                    and not 360
                    <= (date.fromisoformat(end) - date.fromisoformat(period[1])).days + 1
                    <= 371
                ):
                    continue
                cells.append(
                    numeric_cell(parsed, spec, table, loc, concept, subtracted_cost and cost)
                )
    return history.consensus(cells, "retailer_source_or_period_conflict")


def prepare_case(selection, pool, current_raw, display_id):
    current = select(
        pool,
        selection["end"],
        selection["cost_concept"],
        cost=True,
        subtracted_cost=selection["subtracted_cost"],
    )
    prior_end = str(date.fromisoformat(current["period"]["start"]) - timedelta(days=1))
    prior = select(
        pool,
        prior_end,
        selection["cost_concept"],
        cost=True,
        subtracted_cost=selection["subtracted_cost"],
    )
    periods = [prior["period"], current["period"]]
    lengths = [
        (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1 for p in periods
    ]
    if lengths != [364, 364]:
        raise ValueError("本批只接受两期连续 52 周")
    cells = {
        "prior_opening": select(
            pool,
            str(date.fromisoformat(prior["period"]["start"]) - timedelta(days=1)),
            "InventoryNet",
        ),
        "shared_balance": select(pool, prior_end, "InventoryNet"),
        "current_closing": select(pool, current["period"]["end"], "InventoryNet"),
        "prior_amount": prior,
        "current_amount": current,
    }
    with localcontext(turnover.decimal_context(turnover.DECIMAL_POLICY)):
        before = turnover.turnover(
            Decimal(cells["prior_opening"]["value"]),
            Decimal(cells["shared_balance"]["value"]),
            Decimal(prior["value"]),
            prior["period"]["start"],
            prior["period"]["end"],
        )
        after = turnover.turnover(
            Decimal(cells["shared_balance"]["value"]),
            Decimal(cells["current_closing"]["value"]),
            Decimal(current["value"]),
            current["period"]["start"],
            current["period"]["end"],
        )
        difference = after - before
    blocks = html_blocks(current_raw.decode("utf-8"))
    text = blocks[selection["blocks"][0]].text
    if selection["quote"] not in text:
        raise ValueError("当期实际库存事件引文与绑定段落不符")
    start = text.index(selection["quote"])
    return {
        "display_id": display_id,
        "case_id": f"supplement:{selection['current']}:R08:{selection['end']}",
        "source_id": selection["current"],
        "target_rule_code": "R08",
        "source_sha256": sha(current_raw),
        "period": current["period"],
        "prior_period": prior["period"],
        "actual_period_days": lengths,
        "source_cells": cells,
        "cost_basis": selection["cost_basis"],
        "prior_turnover_days": str(before),
        "current_turnover_days": str(after),
        "days_increase": str(difference),
        "directional_judgment": "increased" if difference > 0 else "not_increased",
        "directional_candidate_label": difference > 0,
        "business_issue_candidate_label": True,
        "rule_gold_label": None,
        "basis": selection["basis"],
        "narrative_evidence": {
            "blocks": [
                {"block_ordinal": i, "full_block_sha256": sha(blocks[i].text.encode())}
                for i in selection["blocks"]
            ],
            "quote": selection["quote"],
            "start_char": start,
            "end_char": start + len(selection["quote"]),
        },
        "review_actor": "codex",
        "annotation_actor": "codex",
        "authorized_by": "user",
        "authorization_exact": "继续下一步",
        "independent_review": False,
        "is_gold": False,
        "included_in_original_192_cases": False,
        "runtime_input_admitted": False,
        "runtime_threshold": None,
    }


def build_payloads():
    parent_sha = frozen_files(parent.OUT)
    specs = json.loads((OUT / "sources.json").read_bytes())
    expected = {s[role] for s in SELECTION for role in ("current", "prior")}
    if {s["source_id"] for s in specs} != expected or len(specs) != len(expected):
        raise ValueError("补充原件范围不符")
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if protected & {s["entity_key"] for s in specs}:
        raise ValueError("补充主体与保护留出重合")
    dataset = json.loads((parent.OUT / "dataset-with-incident.json").read_bytes())
    for spec in specs:
        selection = next(s for s in SELECTION if spec["source_id"] in (s["current"], s["prior"]))
        if spec["entity_key"] != selection["cik"]:
            raise ValueError("来源主体与已选候选不符")
        path = ROOT / spec["local_path"]
        if (
            path.resolve() != (turnover.CACHE / (spec["source_id"] + ".html")).resolve()
            or sha(path.read_bytes()) != spec["source_sha256"]
        ):
            raise ValueError("原件路径或字节变化")
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(
                        NAMESPACE_URL,
                        spec["source_url"] + "#sha256=" + spec["source_sha256"],
                    )
                ),
                "file_sha256": spec["source_sha256"],
                "family": spec["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": spec["source_url"],
                "license_basis": "SEC 公开年报，仅本地研究核对。",
                "dependency_keys": [
                    spec["family"],
                    f"entity:{spec['entity_key']}:development-consumed",
                ],
            }
        )
    DatasetManifest.model_validate(dataset)
    cases = []
    for selection in SELECTION:
        pool, current_raw = [], None
        for spec in specs:
            if spec["source_id"] in (selection["current"], selection["prior"]):
                raw = (ROOT / spec["local_path"]).read_bytes()
                pool.append((spec, turnover.parsed_tables(raw)))
                if spec["source_id"] == selection["current"]:
                    current_raw = raw
        case = prepare_case(selection, pool, current_raw, f"M{len(cases) + 1}")
        case["source_url"] = next(
            s["source_url"] for s in specs if s["source_id"] == selection["current"]
        )
        cases.append(case)
    old_summary = json.loads((parent.OUT / "summary.json").read_bytes())
    old_case = json.loads((parent.OUT / "case.json").read_bytes())
    original = list(map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines()))
    if {c["case_id"] for c in cases} & ({c["case_id"] for c in original} | {old_case["case_id"]}):
        raise ValueError("新旧候选身份重复")
    summary = {
        "date_local": "2026-10-19",
        "new_business_issue_candidates": len(cases),
        "new_direction_increased": sum(c["directional_candidate_label"] for c in cases),
        "new_direction_not_increased": sum(not c["directional_candidate_label"] for c in cases),
        "supplemental_candidate_cases": old_summary["supplemental_candidate_cases"] + len(cases),
        "supplemental_increased_cases": int(old_case["directional_judgment"] == "increased")
        + sum(c["directional_candidate_label"] for c in cases),
        "rule_gold_added": 0,
        "original_packet_candidate_cases": len(original),
        "original_packet_reviewed_cases": old_summary["original_packet_reviewed_cases"],
        "original_packet_unreviewed_cases": old_summary["original_packet_unreviewed_cases"],
        "independent_gold_cases": old_summary["independent_gold_cases"],
        "new_sources": len(specs),
        "consumed_local_files": len(dataset["documents"]),
        "consumed_local_report_families": len({d["family"] for d in dataset["documents"]}),
        "parent_batch_manifest_sha256": parent_sha,
        "thresholds_calibrated": False,
        "runtime_reports_changed": False,
        "model_send_attempts": 0,
    }
    return {
        name: json_bytes(data)
        for name, data in {
            "cases.json": cases,
            "summary.json": summary,
            "dataset-with-retailers.json": dataset,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("零售案例核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("零售候选来源、披露或算式变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
