"""登记有实际库存处置披露的补充候选；不改原 192 项分母或冻结 gold。"""

from __future__ import annotations

import argparse
import json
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
from scripts import p5_expand_turnover_history as history
from scripts import p5_prepare_turnover_review as turnover
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r08-inventory-incident-v1"
QUOTE = "removing excess inventory, and cancelling purchase orders"


def build_payloads():
    parent_sha = frozen_files(history.OUT)
    specs = json.loads((OUT / "sources.json").read_bytes())
    if {s["source_id"] for s in specs} != {"tgt-2022", "tgt-2021"} or len(specs) != 2:
        raise ValueError("仅登记两份 Target 原件")
    _, plan = inventory()
    if any(
        d.entity_key == "27419" and plan.index()[d.document_id].split == "holdout"
        for d in plan.roster.documents
    ):
        raise ValueError("补充主体与保护留出重合")
    pool, current_raw = [], None
    dataset = json.loads((history.OUT / "dataset-with-history.json").read_bytes())
    for spec in specs:
        path = ROOT / spec["local_path"]
        if (
            spec["entity_key"] != "27419"
            or path.resolve() != (turnover.CACHE / (spec["source_id"] + ".html")).resolve()
        ):
            raise ValueError("补充主体或原件路径不符")
        raw = path.read_bytes()
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("补充原件字节变化")
        pool.append((spec, turnover.parsed_tables(raw)))
        if spec["source_id"] == "tgt-2022":
            current_raw = raw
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
                    "entity:27419:development-consumed",
                ],
            }
        )
    DatasetManifest.model_validate(dataset)
    current = history.income(pool, "2023-01-28", "CostOfGoodsAndServicesSold")
    prior_end = str(date.fromisoformat(current["period"]["start"]) - timedelta(days=1))
    prior = history.income(pool, prior_end, "CostOfGoodsAndServicesSold")
    periods = [prior["period"], current["period"]]
    days = [
        (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1 for p in periods
    ]
    if days != [364, 364]:
        raise ValueError("本候选须为两期连续 52 周，不套用宽松期间政策")
    cells = {
        "prior_opening": history.balances(
            pool,
            str(date.fromisoformat(prior["period"]["start"]) - timedelta(days=1)),
            "InventoryNet",
        ),
        "shared_balance": history.balances(pool, prior_end, "InventoryNet"),
        "current_closing": history.balances(pool, current["period"]["end"], "InventoryNet"),
        "prior_amount": prior,
        "current_amount": current,
    }
    with localcontext(turnover.decimal_context(turnover.DECIMAL_POLICY)):
        prior_days = turnover.turnover(
            Decimal(cells["prior_opening"]["value"]),
            Decimal(cells["shared_balance"]["value"]),
            Decimal(prior["value"]),
            prior["period"]["start"],
            prior["period"]["end"],
        )
        current_days = turnover.turnover(
            Decimal(cells["shared_balance"]["value"]),
            Decimal(cells["current_closing"]["value"]),
            Decimal(current["value"]),
            current["period"]["start"],
            current["period"]["end"],
        )
        difference = current_days - prior_days
    if difference <= 0:
        raise ValueError("本候选的实算方向不是天数增加")
    blocks = html_blocks(current_raw.decode("utf-8"))
    text = blocks[251].text
    if QUOTE not in text or "inventory impairments" not in blocks[279].text:
        raise ValueError("实际库存处置与减值披露未匹配绑定段落")
    start = text.index(QUOTE)
    current_spec = next(s for s in specs if s["source_id"] == "tgt-2022")
    case = {
        "display_id": "L1",
        "case_id": "supplement:target-fy2022:R08:2023-01-28",
        "target_rule_code": "R08",
        "source_id": "tgt-2022",
        "source_sha256": current_spec["source_sha256"],
        "source_url": current_spec["source_url"],
        "prior_period": prior["period"],
        "period": current["period"],
        "actual_period_days": days,
        "source_cells": cells,
        "prior_turnover_days": str(prior_days),
        "current_turnover_days": str(current_days),
        "days_increase": str(difference),
        "directional_judgment": "increased",
        "inventory_issue_candidate_label": True,
        "rule_gold_label": None,
        "label_basis": "当期年报明确记载清仓、移除过剩库存、取消采购订单及库存减值对利润率的影响；助手提出业务正例候选，规则重大性标签及独立复核资格仍未闭合。",  # noqa: E501
        "narrative_evidence": {
            "action_block": {
                "block_ordinal": 251,
                "full_block_sha256": sha(text.encode()),
                "quote": QUOTE,
                "start_char": start,
                "end_char": start + len(QUOTE),
            },
            "impairment_block": {
                "block_ordinal": 279,
                "full_block_sha256": sha(blocks[279].text.encode()),
            },
        },
        "review_actor": "codex",
        "annotation_actor": "codex",
        "authorized_by": "user",
        "authorization_exact": "继续做下一步",
        "independent_review": False,
        "is_gold": False,
        "included_in_original_192_cases": False,
        "runtime_input_admitted": False,
        "runtime_threshold": None,
    }
    old_summary = json.loads((history.OUT / "summary.json").read_bytes())
    summary = {
        "date_local": "2026-10-19",
        "supplemental_candidate_cases": 1,
        "assistant_business_positive_candidates": 1,
        "rule_gold_added": 0,
        "original_packet_candidate_cases": 192,
        "original_packet_reviewed_cases": old_summary["total_reviewed_cases"],
        "original_packet_unreviewed_cases": old_summary["cases_without_any_review"],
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
        name: json_bytes(value)
        for name, value in {
            "case.json": case,
            "summary.json": summary,
            "dataset-with-incident.json": dataset,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("库存候选核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("库存候选来源、披露或算式变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
