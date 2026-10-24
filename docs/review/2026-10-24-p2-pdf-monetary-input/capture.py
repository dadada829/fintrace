"""保存百分比表、MD&A 与主表的真实原页及明确币种声明。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.ingest.html_authority import section_authority  # noqa: E402
from app.ingest.pdf_numbers import repair_pdf_numeric_cells  # noqa: E402
from app.ingest.pdf_tables import _extract_page_tables  # noqa: E402


def capture():
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    sources = []
    for directory in (
        "2026-10-24-p5-r10-source-completion",
        "2026-10-24-p5-r10-peer-admission-research",
    ):
        sources.extend(json.loads((ROOT / "docs/review" / directory / "sources.json").read_bytes()))
    cases = []
    for ticker, source_id, page in (
        ("RBRK-MDA", "rbrk-annual", 71),
        ("RBRK-PERCENT", "rbrk-annual", 72),
        ("RBRK-PRIMARY", "rbrk-annual", 84),
        ("S-PERCENT", "s-annual-pdf", 75),
        ("OKTA-PERCENT", "okta-annual-issuer", 138),
    ):
        source = next(s for s in sources if s["source_id"] == source_id)
        if source["entity_key"] in protected:
            raise ValueError("保护主体禁止读取")
        path = (ROOT / source["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise ValueError("来源路径越界")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("来源摘要漂移")
        with pymupdf.open(stream=raw, filetype="pdf") as document:
            initial_authority = "unknown"
            for prior in list(document)[: page - 1]:
                for text in prior.get_text().splitlines():
                    if (declared := section_authority(text)) is not None:
                        initial_authority = declared
            original = document[page - 1]
            tables, _ = _extract_page_tables(original, page, start_ordinal=0)
            snapshots = []
            for table in tables:
                repair_pdf_numeric_cells(table, original.get_text("words"))
                snapshots.append(
                    {
                        "grid": table.grid,
                        "extractor": table.extractor.value,
                        "table_bbox": asdict(table.table_bbox),
                        "cell_bboxes": {
                            f"{r},{c}": asdict(box) for (r, c), box in table.cell_bboxes.items()
                        },
                        "raw_overrides": {
                            f"{r},{c}": v for (r, c), v in table.raw_overrides.items()
                        },
                        "spans": {f"{r},{c}": v for (r, c), v in table.spans.items()},
                        "source_fragments": table.source_fragments,
                    }
                )
            cases.append(
                {
                    "ticker": ticker,
                    "source_sha256": source["sha256"],
                    "source_url": source["url"],
                    "original_page": page,
                    "initial_authority": initial_authority,
                    "report_currency_text": document[78].get_text()
                    if source_id == "rbrk-annual"
                    else None,
                    "tables": snapshots,
                    "page_dict": original.get_text(
                        "dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
                    ),
                }
            )
    return (json.dumps(cases, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = ROOT / "backend/tests/fixtures/p2/pdf-monetary-input.json"
    raw = capture()
    if args.write:
        output.write_bytes(raw)
    elif output.read_bytes() != raw:
        raise ValueError("公开原页快照发生变化")
    cases = json.loads(raw)
    sys.stdout.write(
        f"checked {len(cases)} public pages / {sum(len(c['tables']) for c in cases)} tables\n"
    )


if __name__ == "__main__":
    main()
