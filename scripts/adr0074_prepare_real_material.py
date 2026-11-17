"""为 ADR0074 离线准备真实公开材料；不写业务库、不签发授权或准入回执。"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import httpx

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from app.rules.catalog import rule_catalog
from scripts.p1_fetch_samples import UA

OUT = ROOT / "docs/implementation/2026-11-16-adr0074-m1-evidence/tsmc-fy2025-v1"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK0001046179.json"
REPORT_END = "2025-12-31"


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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "extraction.json").exists():
        raise SystemExit("已完成抽取；保留原始结果，不覆盖")
    with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=False) as client:
        metadata = json.loads(acquire(client, SUBMISSIONS, "submissions.json"))
        recent = metadata["filings"]["recent"]
        positions = [
            i
            for i, form in enumerate(recent["form"])
            if form == "20-F" and recent["reportDate"][i] == REPORT_END
        ]
        if len(positions) != 1:
            raise ValueError("目标财年20-F不唯一")
        index = positions[0]
        accession = recent["accessionNumber"][index]
        primary = recent["primaryDocument"][index]
        url = (
            "https://www.sec.gov/Archives/edgar/data/1046179/"
            + accession.replace("-", "")
            + "/"
            + primary
        )
        raw = acquire(client, url, "tsmc-fy2025.htm")
    parsed = parse_document(raw, filename=primary)
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    required = [r for r in rule_catalog() if r.code in {"R01", "R02", "R03", "R04", "R06", "R09"}]
    metrics = {m for rule in required for role in rule.inputs for m in role.metric_codes}
    selected = [f for f in facts if f.metric_code in metrics]
    ordinals = {f.source_table_ordinal for f in selected}
    save(
        "extraction.json",
        {
            "classification": "real_source_candidate_not_acceptance_qualified",
            "issuer": metadata["name"],
            "cik": "1046179",
            "report_end": REPORT_END,
            "filing_date": recent["filingDate"][index],
            "accession": accession,
            "official_url": url,
            "source_sha256": sha(raw),
            "source_bytes": len(raw),
            "parser_sha256": sha((ROOT / "backend/app/ingest/parser.py").read_bytes()),
            "extractor_sha256": sha((ROOT / "backend/app/facts/extractor.py").read_bytes()),
            "table_count": len(parsed.tables),
            "block_count": len(parsed.blocks),
            "fact_candidate_count": len(facts),
            "selected_candidates": [asdict(f) | {"missing": f.missing()} for f in selected],
            "gaps": [asdict(g) for g in gaps],
            "warnings": parsed.warnings,
            "database_writes": 0,
            "new_model_calls": 0,
            "new_model_cost_cny": "0",
            "m1_passed": False,
        },
    )
    save(
        "source-tables.json",
        [
            {
                "ordinal": t.ordinal,
                "title": t.title,
                "statement_kind": t.statement_kind,
                "grid": t.grid,
                "unit": t.unit,
                "scale": t.scale,
                "currency": t.currency,
                "raw_overrides": {str(k): v for k, v in t.raw_overrides.items()},
            }
            for t in parsed.tables
            if t.ordinal in ordinals
        ],
    )
    print(
        json.dumps(
            {
                "output": str(OUT),
                "tables": len(parsed.tables),
                "fact_candidates": len(facts),
                "selected": len(selected),
            }
        )
    )


if __name__ == "__main__":
    main()
