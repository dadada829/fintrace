"""四份完整原件的原生解析/抽取诊断；不连接数据库，不构造运行事实。"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import socket
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_document  # noqa: E402
from scripts.p3_public_corpus import inventory  # noqa: E402

METRICS = {"total_revenue", "cost_of_revenue", "gross_profit"}
PERIOD = ("2025-02-01", "2026-01-31")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def protected_entities():
    _, plan = inventory()
    return {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }


def read_source(source):
    if source["entity_key"] in protected_entities():
        raise ValueError("禁止读取保护主体")
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件缓存路径越界")
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or sha(raw) != source["sha256"]:
        raise ValueError("原件字节或摘要漂移")
    return raw


def bindings():
    paths = (
        sorted((ROOT / "backend/app/ingest").glob("*.py"))
        + sorted((ROOT / "backend/app/facts").glob("*.py"))
        + sorted((ROOT / "backend/app/facts").glob("*.yaml"))
        + [
            BASE / "probe_native.py",
            ROOT / "backend/uv.lock",
            ROOT / "backend/tests/test_pdf_text_alignment.py",
            ROOT / "backend/tests/fixtures/p2/pdf-text-alignment.json",
        ]
    )
    return {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths}


def probe(source):
    initial_bindings = bindings()
    raw = read_source(source)
    parsed = parse_document(raw, filename=Path(source["local_path"]).name)
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    tables = {t.ordinal: t for t in parsed.tables}
    selected = [f for f in facts if f.metric_code in METRICS]
    exact = [f for f in selected if (str(f.period_start), str(f.period_end)) == PERIOD]
    statement_page = source["statement_page"]
    statement_tables = [t for t in parsed.tables if statement_page in (t.pages or [t.page_no])]
    statement_ordinals = {t.ordinal for t in statement_tables}
    complete = [
        f
        for f in exact
        if f.is_complete()
        and f.source_authority == "statement"
        and str(f.scope) == "consolidated"
        and f.currency == "USD"
        and str(f.period_precision) == "exact"
        and f.scale == source["statement_scale"]
        and f.source_table_ordinal in statement_ordinals
    ]
    details = []
    for f in selected:
        t = tables[f.source_table_ordinal]
        details.append(
            {
                **asdict(f),
                "missing": list(f.missing()),
                "pdf_pages": t.pages or [t.page_no],
                "raw_source_cell": (
                    t.grid[f.source_cell[0]][f.source_cell[1]] if f.source_cell else None
                ),
            }
        )
    if initial_bindings != bindings():
        raise ValueError("诊断期间实现绑定变化，禁止封存")
    import pymupdf

    return {
        "ticker": source["ticker"],
        "source_sha256": source["sha256"],
        "tables": len(parsed.tables),
        "parser_warnings": list(parsed.warnings),
        "three_metrics_all_periods": dict(sorted(Counter(f.metric_code for f in selected).items())),
        "exact_annual_candidates": len(exact),
        "complete_primary_candidates": dict(
            sorted(Counter(f.metric_code for f in complete).items())
        ),
        "candidates": details,
        "statement_page_tables": [
            {
                "ordinal": t.ordinal,
                "title": t.title,
                "pages": t.pages or [t.page_no],
                "statement_kind": str(t.statement_kind),
                "quality": t.quality.as_dict(),
                "unit": t.unit,
                "scale": t.scale,
                "currency": t.currency,
                "header_rows": t.header_rows,
                "grid": t.grid,
            }
            for t in statement_tables
        ],
        "statement_page_extraction_gaps": [
            asdict(g) for g in gaps if g.table_ordinal in statement_ordinals
        ],
        "implementation_sha256": initial_bindings,
        "python_version": platform.python_version(),
        "pymupdf_version": pymupdf.VersionBind,
        "database_writes": 0,
        "model_send_attempts": 0,
        "production_input": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, action="store_true")
    parser.add_argument("--ticker", required=True, choices=("S", "OKTA", "CRWD", "RBRK"))
    args = parser.parse_args()
    source = next(
        s for s in json.loads((BASE / "sources.json").read_bytes()) if s["ticker"] == args.ticker
    )
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本批诊断禁止网络")):
        result = probe(source)
    (BASE / f"native-{args.ticker.lower()}.json").write_bytes(encoded(result))
    sys.stdout.write(
        encoded(
            {
                k: result[k]
                for k in (
                    "ticker",
                    "tables",
                    "exact_annual_candidates",
                    "complete_primary_candidates",
                )
            }
        ).decode()
    )


if __name__ == "__main__":
    main()
