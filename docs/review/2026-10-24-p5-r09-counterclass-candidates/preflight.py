"""用既有 P2 解析和规则抽取只读预检五份原件，不写库或放宽资格。"""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from verify import BASE, ORIGINALS, build, encoded

from scripts.p3_public_corpus import inventory


def expected() -> dict:
    cases = {c["display_id"]: c for c in build()}
    sources = json.loads((BASE / "sources.json").read_bytes())
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if any(s["cik"] in protected for s in sources):
        raise ValueError("开发候选与受保护主体重合")
    records = []
    for source in sources:
        case = cases[source["id"]]
        parsed = parse_document(
            (ORIGINALS / source["file"]).read_bytes(), filename=source["file"]
        )
        facts, gaps = extract_facts(parsed.tables, parsed.blocks)
        selected = [
            f
            for f in facts
            if f.metric_code in ("goodwill", "total_equity")
            and str(f.period_end) == source["period_end"]
        ]
        blockers = []
        for metric, spec in (
            ("goodwill", case["goodwill"]),
            ("total_equity", case["consolidated_equity"]),
        ):
            matches = [f for f in selected if f.metric_code == metric]
            if len(matches) != 1:
                blockers.append(f"{metric}:missing_or_ambiguous")
                continue
            fact = matches[0]
            if fact.source_authority != "statement":
                blockers.append(f"{metric}:nonstatement_authority")
            if (
                str(fact.value) != spec["value_million_usd"]
                or fact.scale != 1_000_000
                or fact.currency != "USD"
                or str(fact.scope) != "consolidated"
                or str(fact.period_type) != "point_in_time"
                or str(fact.period_precision) != "exact"
                or fact.source_cell is None
            ):
                blockers.append(f"{metric}:value_or_scope_incomparable")
        if not blockers and len({f.source_table_ordinal for f in selected}) != 1:
            blockers.append("not_same_balance_sheet")
        records.append(
            {
                "display_id": source["id"],
                "source_sha256": source["sha256"],
                "blocks": len(parsed.blocks),
                "tables": len(parsed.tables),
                "fact_candidates": len(facts),
                "extraction_gaps": len(gaps),
                "current_r09_candidates": [asdict(f) for f in selected],
                "offline_preflight_eligible": not blockers,
                "blockers": blockers,
                "database_ingested": False,
                "runtime_snapshot_admitted": False,
            }
        )
    # Decimal/date/Enum 按模型实际文本保存，不以 float 换算金融数值。
    records = json.loads(json.dumps(records, ensure_ascii=False, default=str))
    paths = sorted((ROOT / "backend/app/ingest").glob("*.py"))
    paths += sorted((ROOT / "backend/app/facts").glob("*.py"))
    implementation = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }
    return {
        "schema_version": "p5-r09-p2-offline-preflight-v1",
        "implementation": implementation,
        "sources": records,
        "eligible": sum(r["offline_preflight_eligible"] for r in records),
        "blocked": sum(not r["offline_preflight_eligible"] for r in records),
        "protected_entity_overlap": 0,
        "holdout_bodies_read": 0,
        "model_send_attempts": 0,
        "database_writes": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(
        socket.socket, "connect", side_effect=AssertionError("离线预检禁止网络")
    ):
        value = expected()
    path = BASE / "preflight.json"
    if args.write:
        path.write_bytes(encoded(value))
    elif path.read_bytes() != encoded(value):
        raise ValueError("P2 预检结果或实现绑定变化")
    print(f"R09 P2 preflight: {value['eligible']} eligible, {value['blocked']} blocked")


if __name__ == "__main__":
    main()
