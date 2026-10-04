"""候审 gold 的独立原格回读；不运行生产解析、查询或业务评分。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import Any, cast

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p2_annotate_sec_core import original_amount
from scripts.p2_gold_contract import load_manifest
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p2_prepare_core_data import digest, write_json
from scripts.p2_validate_legacy_labels import cell_text, number


def audit(manifest_path: Path) -> dict:
    manifest, manifest_sha256 = load_manifest(manifest_path)
    manifest.verify_artifacts(ROOT)
    cases: list[dict[str, Any]] = []
    for document in manifest.documents:
        facts = [f for f in manifest.facts if f.document_id == document.document_id]
        if document.source_kind == "html_filing":
            dom = OriginalDOM(document.artifact.read(ROOT))
            tables = list(dom.root.iter("table"))
            locations = {
                ordinal: {at: cell for cell, at in dom.table_locations(tables[ordinal]).items()}
                for ordinal in {s.table_ordinal for f in facts for s in f.sources}
            }
            for fact in facts:
                sources = []
                for source in fact.sources:
                    cell = locations[source.table_ordinal][source.row, source.col]
                    value, sign_proof = original_amount(dom, cell)
                    sources.append(
                        {
                            "source": source.model_dump(),
                            "raw_text": text_of(cell),
                            "original_value": str(value),
                            "sign_proof": sign_proof,
                            "match": value == Decimal(cast(str, fact.value)),
                        }
                    )
                cases.append(
                    {"case_id": fact.case_id, "market": document.market, "sources": sources}
                )
        else:
            with pymupdf.open(ROOT / document.artifact.path) as pdf:
                pages = {
                    page: pdf[page - 1].get_text("words")
                    for page in {cast(int, s.page) for f in facts for s in f.sources}
                }
                for fact in facts:
                    sources = []
                    for source in fact.sources:
                        raw = cell_text(
                            pages[cast(int, source.page)], cast(list[float], source.bbox)
                        )
                        value = number(raw)
                        sources.append(
                            {
                                "source": source.model_dump(),
                                "raw_text": raw,
                                "original_value": str(value),
                                "match": value == Decimal(cast(str, fact.value)),
                            }
                        )
                    cases.append(
                        {"case_id": fact.case_id, "market": document.market, "sources": sources}
                    )
    source_count = sum(len(c["sources"]) for c in cases)
    mismatch = [c for c in cases if not c["sources"] or not all(s["match"] for s in c["sources"])]
    return {
        "schema_version": "p2-original-cell-audit-v1",
        "status": "original_cells_verified" if not mismatch else "original_cell_mismatch",
        "manifest_sha256": manifest_sha256,
        "auditor_sha256": digest(Path(__file__)),
        "counts": {
            "facts": len(cases),
            "sources": source_count,
            "per_market": dict(Counter(c["market"] for c in cases)),
            "mismatch": len(mismatch),
        },
        "boundary": (
            "仅独立回读原格数值和 HTML 格坐标/PDF 原词几何；"
            "PDF 逻辑续表坐标须首次生产评测验证；不替代人工口径确认或业务评分"
        ),
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.manifest)
    write_json(args.out, result)
    print(json.dumps({k: v for k, v in result.items() if k != "cases"}, ensure_ascii=False))
    return 0 if result["counts"]["mismatch"] == 0 else 1


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
