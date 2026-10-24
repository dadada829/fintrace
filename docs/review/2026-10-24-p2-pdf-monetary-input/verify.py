"""货币金额输入门的真实原件复核；旧候选与旧诊断保持原样。"""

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

from app.facts.authority import candidate_order_key  # noqa: E402
from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.normalize import detect_report_currency  # noqa: E402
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
        ROOT / "backend/tests/test_pdf_monetary_input.py",
        ROOT / "backend/tests/test_pdf_annual_header.py",
        ROOT / "backend/tests/fixtures/p2/pdf-monetary-input.json",
        BASE.parent / "2026-10-24-p2-pdf-annual-header/results.json",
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
            else parse_pdf(
                raw, filename=path.name, page_numbers={75, 87} if ticker == "S" else {138, 153}
            )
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
        for metric in metrics:
            ordered = sorted(
                (f for f in current if f.metric_code == metric), key=candidate_order_key
            )
            if ticker == "RBRK" and ordered:
                pages = next(
                    t.pages for t in parsed.tables if t.ordinal == ordered[0].source_table_ordinal
                )
                if 84 not in pages:
                    raise ValueError("主表候选未按既有权威度优先于 MD&A")
        currency_declaration = None
        if ticker == "RBRK":
            with pymupdf.open(stream=raw, filetype="pdf") as document:
                declaration_text = document[78].get_text()
            excerpt = "Our reporting currency is the U.S. dollar"
            if excerpt not in " ".join(declaration_text.split()):
                raise ValueError("报告币种原文锚点变化")
            currency_declaration = {
                "original_page": 79,
                "page_text_sha256": sha(declaration_text.encode()),
                "excerpt": excerpt,
                "detected_currency": detect_report_currency(declaration_text),
            }
        records.append(
            {
                "ticker": ticker,
                "source_id": source_id,
                "source_sha256": source["sha256"],
                "full_original": full,
                "selected_original_pages": None
                if full
                else [75, 87]
                if ticker == "S"
                else [138, 153],
                "tables": len(parsed.tables),
                "warnings": list(parsed.warnings),
                "report_currency_declaration": currency_declaration,
                "complete_current_candidates": sum(f.is_complete() for f in current),
                "percentage_tables": [
                    {"ordinal": t.ordinal, "pages": t.pages, "reason": t.context_error}
                    for t in parsed.tables
                    if t.context_error and "百分比" in t.context_error
                ],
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
    old = json.loads((BASE.parent / "2026-10-24-p2-pdf-annual-header/results.json").read_bytes())
    if bindings() != initial_bindings:
        raise ValueError("测量过程中实现或输入变化，不能封存成绩")
    return {
        "baseline_commit": "d467a9f",
        "baseline_exact_current_candidates": len(
            next(r for r in old["records"] if r["ticker"] == "RBRK")["exact_current_candidates"]
        ),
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
        if record["ticker"] == "RBRK":
            if not main or any(
                c["missing_fields"] or c["currency"] != "USD" or c["authority"] != "statement"
                for c in main
            ):
                raise ValueError("主表完整口径或权威度未通过")
            if any(
                c["authority"] != "mda"
                for c in record["exact_current_candidates"]
                if 71 in c["source_pages"]
            ):
                raise ValueError("MD&A 汇总被误作主表")
            if any(72 in c["source_pages"] for c in record["exact_current_candidates"]):
                raise ValueError("百分比表泄漏为金额候选")
        elif record["exact_current_candidates"]:
            raise ValueError("迁移案例其他抽取缺口尚未修复，不应冒记事实准入")
        if not record["percentage_tables"]:
            raise ValueError("真实百分比原页未触发拒收")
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
        fixture = ROOT / "backend/tests/fixtures/p2/pdf-monetary-input.json"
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
