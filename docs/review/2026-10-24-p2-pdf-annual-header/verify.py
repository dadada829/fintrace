"""新候选的真实完整 PDF 和原页回归；旧阶段证据不改写。"""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_document, parse_pdf  # noqa: E402
from app.ingest.periods import detect_period_columns  # noqa: E402


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bindings():
    paths = sorted((ROOT / "backend/app/ingest").glob("*.py")) + sorted(
        (ROOT / "backend/app/facts").glob("*.py")
    )
    paths += [
        BASE / "capture.py",
        BASE / "verify.py",
        ROOT / "backend/tests/test_pdf_annual_header.py",
        ROOT / "backend/tests/fixtures/p2/pdf-annual-header.json",
        BASE.parent / "2026-10-24-p5-r10-source-completion/native-probe.json",
        BASE.parent / "2026-10-24-p5-r10-source-completion/rubrik-source.json",
    ]
    return {
        "pymupdf_version": pymupdf.VersionBind,
        "sha256": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths},
    }


def source_records():
    records = []
    for directory in (
        "2026-10-24-p5-r10-source-completion",
        "2026-10-24-p5-r10-peer-admission-research",
    ):
        records.extend(json.loads((BASE.parent / directory / "sources.json").read_bytes()))
    return records


def run():
    initial_bindings = bindings()
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    sources = source_records()
    records = []
    for ticker, source_id, page, full in (
        ("RBRK", "rbrk-annual", 84, True),
        ("S", "s-annual-pdf", 87, False),
        ("OKTA", "okta-annual-issuer", 153, False),
    ):
        source = next(s for s in sources if s["source_id"] == source_id)
        if source["entity_key"] in protected:
            raise ValueError("保护主体禁止读取")
        path = (ROOT / source["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise ValueError("来源路径越界")
        raw = path.read_bytes()
        if sha(raw) != source["sha256"]:
            raise ValueError("来源漂移")
        sys.stdout.write(f"processing {ticker} full={full}\n")
        sys.stdout.flush()
        parsed = (
            parse_document(raw, filename=path.name)
            if full
            else parse_pdf(raw, filename=path.name, page_numbers={page})
        )
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
        metrics = {"total_revenue", "cost_of_revenue", "gross_profit"}
        current = [
            f
            for f in facts
            if f.metric_code in metrics
            and str(f.period_end) == "2026-01-31"
            and str(f.period_start) == "2025-02-01"
        ]
        records.append(
            {
                "ticker": ticker,
                "source_id": source_id,
                "source_sha256": source["sha256"],
                "full_original": full,
                "selected_original_pages": None if full else [page],
                "tables": len(parsed.tables),
                "warnings": list(parsed.warnings),
                "complete_current_candidates": sum(f.is_complete() for f in current),
                "statement_page_periods": [
                    {
                        "ordinal": t.ordinal,
                        "extractor": t.extractor.value,
                        "periods": {
                            str(col): {
                                "end": str(p.period_end),
                                "start": str(p.period_start) if p.period_start else None,
                                "precision": p.precision,
                            }
                            for col, p in detect_period_columns(t).items()
                        },
                    }
                    for t in parsed.tables
                    if page in t.pages
                ],
                "exact_current_candidates": [
                    {
                        "metric": f.metric_code,
                        "value": str(f.value),
                        "scale": f.scale,
                        "currency": f.currency,
                        "authority": f.source_authority,
                        "precision": f.period_precision,
                        "scope": f.scope,
                        "table_ordinal": f.source_table_ordinal,
                        "source_cell": f.source_cell,
                        "source_pages": next(
                            t.pages for t in parsed.tables if t.ordinal == f.source_table_ordinal
                        ),
                        "unit": f.unit,
                        "missing_fields": list(f.missing()),
                    }
                    for f in current
                ],
            }
        )
    old = json.loads(
        (BASE.parent / "2026-10-24-p5-r10-source-completion/native-probe.json").read_bytes()
    )
    if bindings() != initial_bindings:
        raise ValueError("测量过程中实现或输入变化，不能封存成绩")
    return {
        "baseline_commit": "5806a39",
        "baseline_exact_current_candidates": old["three_metrics_exact_annual_candidates"],
        "bindings": initial_bindings,
        "records": records,
        "database_writes": 0,
        "model_send_attempts": 0,
        "peers_admitted": 0,
        "new_gold": 0,
        "protected_overlap": 0,
    }


def validate(result):
    reference = json.loads(
        (BASE.parent / "2026-10-24-p5-r10-source-completion/rubrik-source.json").read_bytes()
    )
    rubrik = next(r for r in result["records"] if r["ticker"] == "RBRK")
    main = [c for c in rubrik["exact_current_candidates"] if 84 in c["source_pages"]]
    expected = {
        (c["metric"], c["current_display_value"], c["scale"]) for c in reference["source_cells"]
    }
    if {(c["metric"], c["value"], c["scale"]) for c in main} != expected:
        raise ValueError("主表准确年度候选金额与已核验源格不符")
    for record in result["records"]:
        if record["complete_current_candidates"] != 0:
            raise ValueError("本轮缺口边界变化，需重新评估事实准入")
        for table in record["statement_page_periods"]:
            actual = {(p["start"], p["end"], p["precision"]) for p in table["periods"].values()}
            expected_periods = {
                (f"{y - 1}-02-01", f"{y}-01-31", "exact") for y in (2026, 2025, 2024)
            }
            if actual != expected_periods:
                raise ValueError("主表年度期间与明确列头不符")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = BASE / "results.json"
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本探针禁止网络")):
        fixture = ROOT / "backend/tests/fixtures/p2/pdf-annual-header.json"
        if runpy.run_path(str(BASE / "capture.py"))["capture"]() != fixture.read_bytes():
            raise ValueError("原页快照不一致")
        if args.run:
            result = run()
            validate(result)
            output.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
        else:
            result = json.loads(output.read_bytes())
            if result["bindings"] != bindings():
                raise ValueError("新候选代码/依赖/原页绑定变化，须补跑")
            validate(result)
    sys.stdout.write(
        json.dumps({r["ticker"]: len(r["exact_current_candidates"]) for r in result["records"]})
        + "\n"
    )


if __name__ == "__main__":
    main()
