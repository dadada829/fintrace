"""Real persisted source through citation-detail service; publication envelope is an isolated QA fixture."""

import argparse
import asyncio
import hashlib
import json
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence import report_reader
from app.diligence.contracts import Citation
from app.diligence.report import _direct_claim
from app.diligence.snapshot import qualify_fact
from app.facts.committer import _load_note_tables
from app.facts.production import producer_digest

BASE = Path(__file__).resolve().parent


async def main(args):
    output = BASE / args.output
    assert not output.exists()
    code = producer_digest()
    reference = next(
        r for r in json.loads((BASE / "database-v16-recheck/p5-source-consumer-v17.json").read_bytes())["rows"]
        if r["document_id"] == "orcl-2024" and r["reference"]["metric_code"] == "interest_expense"
    )
    resources = json.loads((ROOT / "backend/var/other-b3-20261104/database-v1/resources.json").read_bytes())
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    try:
        async with async_sessionmaker(engine)() as session:
            fact = await session.get(Fact, uuid.UUID(reference["fact_id"]))
            cell = await session.get(TableCell, fact.source_cell_id)
            table = await session.get(Table, cell.table_id)
            chunk = await session.get(Chunk, fact.source_chunk_id)
            doc = await session.get(Document, table.doc_id)
            tables = await _load_note_tables(session, doc.doc_id, {table.ordinal})
            qualified = qualify_fact(fact, cell, table, chunk, doc.file_hash, note_table=tables[table.ordinal])
        assert qualified.source.normalization_proof is not None
        claim = _direct_claim(qualified, "0" * 64)
        citation = Citation(
            citation_id=uuid.uuid4(), source=qualified.source,
            claim_ids=(claim.claim_id,), supports="Isolated QA source projection fixture; not a published financial conclusion",
        )
        document = SimpleNamespace(
            published_sha256="0" * 64,
            payload={"report": {
                "claims": [claim.model_dump(mode="json")],
                "citations": [citation.model_dump(mode="json")], "findings": [],
            }},
        )
        frozen = json.dumps(document.payload, sort_keys=True)

        async def qa_document(*_):
            return document

        async def qa_facts(*_):
            return {qualified.fact_id: qualified}

        original_document, original_facts = report_reader.report_document, report_reader._load_facts
        try:
            report_reader.report_document, report_reader._load_facts = qa_document, qa_facts
            view = await report_reader.citation_detail(None, None, uuid.uuid4(), citation.citation_id)
        finally:
            report_reader.report_document, report_reader._load_facts = original_document, original_facts
        assert json.dumps(document.payload, sort_keys=True) == frozen
        assert view.claims[0].source["normalization_proof"]["qualified_value"] == str(qualified.value)
        result = {
            "app_sha256": code, "fact_id": str(qualified.fact_id),
            "snapshot_fact_sha256": hashlib.sha256(qualified.model_dump_json().encode()).hexdigest(),
            "persisted_original_source": True, "publication_envelope_isolated_qa_fixture": True,
            "actual_publication_workflow_and_browser": False,
            "source_value": str(qualified.source.cell_value), "qualified_value": str(qualified.value),
            "response_bytes": len(view.model_dump_json().encode()),
            "full_proof_exposed_in_citation": "payload_json" in json.dumps(view.citation),
            "immutable_publication_payload_unchanged": True, "citation": view.citation,
        }
        # Never duplicate the full original table in the probe receipt itself.
        if result["full_proof_exposed_in_citation"]:
            result.pop("citation")
        assert producer_digest() == code
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        print({k: v for k, v in result.items() if k != "citation"}, flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    asyncio.run(main(parser.parse_args()))
