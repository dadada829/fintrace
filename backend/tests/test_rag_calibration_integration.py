"""Verify the database-side corpus fingerprint against persisted chunk edits."""

import pytest

from app.chunking.tables import ChunkType
from app.db.models.chunks import Chunk
from app.db.models.ingest import Document
from app.ingest.models import SourceKind
from app.rag.calibration import corpus_digest
from tests.test_upload_index_integration import factory as factory

pytestmark = pytest.mark.integration


async def test_corpus_digest_tracks_text_and_locator_changes(factory):
    async with factory() as db, db.begin():
        document = Document(file_hash="a" * 64, source_kind=SourceKind.NATIVE_PDF)
        db.add(document)
        await db.flush()
        empty = await corpus_digest(db)

        chunk = Chunk(doc_id=document.doc_id, chunk_type=ChunkType.TEXT, text="Cash flow")
        db.add(chunk)
        await db.flush()
        original = await corpus_digest(db)
        assert original != empty

        chunk.text = "Cash flow revised"
        await db.flush()
        assert await corpus_digest(db) != original

        chunk.text = "Cash flow"
        chunk.max_block_order = 1
        await db.flush()
        assert await corpus_digest(db) != original

        chunk.max_block_order = None
        await db.flush()
        assert await corpus_digest(db) == original
