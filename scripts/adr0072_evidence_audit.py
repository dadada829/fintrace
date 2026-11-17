"""Check isolated report citations against retained PDF bytes and reader privileges."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import pymupdf
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.ingest import Table, TableCell
from app.diligence.analysis import DiligenceAnalysis
from app.diligence.inputs import DiligenceInputs
from app.runs.isolation import EnvironmentBinding, verify_environment
from scripts.adr0072_gate_closure import OUT, PRIVATE, save
from scripts.adr0072_handoff_probe import CASE


def compact(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split())


async def main() -> None:
    out = OUT / CASE
    report = DiligenceAnalysis.model_validate_json((out / "report-v1.json").read_bytes())
    inputs = DiligenceInputs.model_validate_json((out / "inputs-v1.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json((OUT / "reader-binding-v1.json").read_bytes())
    engine = create_async_engine(
        json.loads((PRIVATE / "readonly-connection.json").read_bytes())["url"]
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await verify_environment(factory, binding)
        denials = {}
        for label, sql in (
            (
                "default_readonly_update",
                "UPDATE documents SET filename=filename WHERE false",
            ),
            (
                "explicit_readwrite_update",
                "UPDATE documents SET filename=filename WHERE false",
            ),
            (
                "create_public_table",
                "CREATE TABLE public.adr0072_permission_probe(id int)",
            ),
        ):
            async with factory() as session:
                try:
                    if label != "default_readonly_update":
                        await session.execute(text("SET TRANSACTION READ WRITE"))
                    await session.execute(text(sql))
                except DBAPIError as exc:
                    code = getattr(exc.orig, "sqlstate", None)
                    denials[label] = {"rejected": True, "sqlstate": code}
                else:
                    raise ValueError(f"Reader unexpectedly allowed {label}")
                finally:
                    await session.rollback()
        checked = []
        pdfs = {}
        async with factory() as session:
            for citation in report.citations:
                source = citation.source
                if source.kind != "table_cell":
                    raise ValueError("This audit expects actual PDF table citations")
                if source.file_sha256 not in pdfs:
                    raw = await session.scalar(
                        text(
                            "SELECT source_data FROM ingest_jobs WHERE doc_id=:doc "
                            "AND status='succeeded' ORDER BY created_at DESC LIMIT 1"
                        ),
                        {"doc": source.doc_id},
                    )
                    if not isinstance(raw, bytes) or hashlib.sha256(raw).hexdigest() != (
                        source.file_sha256
                    ):
                        raise ValueError("Citation original digest does not match retained bytes")
                    pdfs[source.file_sha256] = pymupdf.open(stream=raw, filetype="pdf")
                cell = await session.get(TableCell, source.cell_id)
                table = await session.get(Table, source.table_id)
                if (
                    cell is None
                    or table is None
                    or (
                        cell.table_id,
                        cell.row_idx,
                        cell.col_idx,
                        cell.raw_text,
                        cell.value_num,
                        table.doc_id,
                        table.ordinal,
                    )
                    != (
                        source.table_id,
                        source.row,
                        source.col,
                        source.raw_text,
                        source.cell_value,
                        source.doc_id,
                        source.table_ordinal,
                    )
                ):
                    raise ValueError("Published citation does not match retained source cell")
                if source.page is None or source.bbox is None:
                    raise ValueError("PDF citation lacks its page or bounding box")
                page = pdfs[source.file_sha256][source.page - 1]
                rect = pymupdf.Rect(*(float(x) for x in source.bbox))
                expanded_rect = rect + (-0.5, -0.5, 0.5, 0.5)  # noqa: RUF005 - Rect offset arithmetic
                visible = page.get_textbox(expanded_rect)
                if compact(source.raw_text) not in compact(visible):
                    raise ValueError("Published source text is not present in original PDF box")
                checked.append(
                    {
                        "citation_id": str(citation.citation_id),
                        "doc_id": str(source.doc_id),
                        "source_sha256": source.file_sha256,
                        "page": source.page,
                        "bbox": [str(x) for x in source.bbox],
                        "raw_text": source.raw_text,
                        "cell_value": str(source.cell_value),
                        "retained_cell_matches": True,
                        "original_pdf_box_matches": True,
                    }
                )
        for pdf in pdfs.values():
            pdf.close()
        if not checked:
            raise ValueError("No actual report citation was verified")
        await verify_environment(factory, binding)
        result = {
            "binding_fingerprint": binding.fingerprint,
            "reader_write_denials": denials,
            "report_citations": len(report.citations),
            "verified_citations": checked,
            "claims": len(report.claims),
            "snapshot_facts": len(inputs.target.snapshot.facts),
            "environment_unchanged": True,
            "production_enabled": False,
        }
        save(out / "citation-permission-audit-v1.json", result)
        print(json.dumps({"verified_citations": len(checked), "write_denials": len(denials)}))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
