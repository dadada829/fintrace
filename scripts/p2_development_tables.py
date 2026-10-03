"""已消费开发主表诊断与真实网格回归加载；选页诊断不能代替完整生产评测。"""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.authority import table_authority
from app.facts.extractor import extract_table, resolve_scopes
from app.facts.models import Scope
from app.ingest.models import BBox, Extractor, ExtractQuality, StatementKind, TableData
from app.ingest.parser import parse_document, parse_pdf
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p2_gold_contract import load_manifest


def encoded(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            ",".join(map(str, k)) if isinstance(k, tuple) else str(k): encoded(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [encoded(v) for v in value]
    return value


def restored_table(raw: dict[str, Any]) -> TableData:
    values = deepcopy(raw)
    for field in (
        "spans",
        "cell_bboxes",
        "raw_overrides",
        "cell_unit_refs",
        "cell_context_refs",
        "cell_periods",
        "cell_currencies",
        "cell_concepts",
    ):
        values[field] = {tuple(map(int, k.split(","))): v for k, v in values[field].items()}
    values["cell_bboxes"] = {k: BBox(**v) for k, v in values["cell_bboxes"].items()}
    for field in ("spans", "cell_periods"):
        values[field] = {k: tuple(v) for k, v in values[field].items()}
    values["table_bbox"] = BBox(**values["table_bbox"]) if values["table_bbox"] else None
    values["row_bboxes"] = [[BBox(**v) if v else None for v in row] for row in values["row_bboxes"]]
    values["quality"] = ExtractQuality(**values["quality"])
    values["statement_kind"] = StatementKind(values["statement_kind"])
    values["extractor"] = Extractor(values["extractor"])
    for field in ("period_labels", "numeric_column_edges"):
        values[field] = {int(k): v for k, v in values[field].items()}
    values["invalid_period_columns"] = set(values["invalid_period_columns"])
    if values["filing_period_end"]:
        values["filing_period_end"] = date.fromisoformat(values["filing_period_end"])
    return TableData(**values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--document", action="append")
    args = parser.parse_args()
    manifest, digest = load_manifest(args.manifest)
    if manifest.purpose != "pilot" or any(
        d.split != "development" or not d.previously_consumed for d in manifest.documents
    ):
        raise ValueError("仅接受已消费开发集；禁止保留报告进入调参诊断")
    candidate = fingerprint()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    for document in manifest.documents:
        if args.document and document.document_id not in args.document:
            continue
        facts = [f for f in manifest.facts if f.document_id == document.document_id]
        raw = document.artifact.read(ROOT)
        if document.source_kind == "native_pdf":
            parsed = parse_pdf(
                raw,
                filename=Path(document.artifact.path).name,
                page_numbers={s.page for f in facts for s in f.sources if s.page is not None},
            )
            tables = parsed.tables
        else:
            parsed = parse_document(raw, filename=Path(document.artifact.path).name)
            ordinals = {s.table_ordinal for f in facts for s in f.sources}
            tables = [t for t in parsed.tables if t.ordinal in ordinals]
        scopes = resolve_scopes(parsed.tables, parsed.blocks)
        records = []
        for table in tables:
            scope = scopes.get(table.ordinal)
            extracted = extract_table(table, scope=scope)
            records.append(
                {
                    "table": encoded(asdict(table)),
                    "scope": Scope(scope) if scope else None,
                    "authority": table_authority(table),
                    "candidates": [asdict(c) for c in extracted.candidates],
                    "gaps": [asdict(g) for g in extracted.gaps],
                }
            )
        target = args.out_dir / f"{document.document_id}.json"
        target.write_text(
            json.dumps(
                {
                    "document": document.model_dump(),
                    "manifest_sha256": digest,
                    "production_sha256": candidate,
                    "tables": records,
                    "boundary": "PDF 选页产生派生 ordinal，仅诊断原主表，不作为完整生产分数",
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            json.dumps(
                {
                    "document": document.document_id,
                    "tables": len(records),
                    "candidates": sum(len(r["candidates"]) for r in records),
                    "gaps": sum(len(r["gaps"]) for r in records),
                    "result": target.as_posix(),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    if fingerprint() != candidate:
        raise ValueError("诊断途中生产代码发生变化")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
