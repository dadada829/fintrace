"""ADR-0078 product document and final-answer compatibility regressions."""

import asyncio
import hashlib
import os
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pymupdf
import pytest
from fastapi import FastAPI

from app import __version__
from app.answer.presentation import with_answer_view
from app.api import product_access
from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.api.routers import product_sources
from app.config.models import ConfigFile
from app.db.models.index_jobs import ProductUpload
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.ingest.models import SourceKind
from app.rag.hydration import LOCATOR_VERSION
from tests import test_upload_index_integration as support

factory = support.factory


@pytest.fixture
def report():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "PDF range fixture")
        raw = pdf.tobytes()
    return raw, hashlib.sha256(raw).hexdigest()


async def test_product_pdf_reauthorizes_and_binds_delivered_bytes(monkeypatch, report):
    raw, sha256 = report
    document = SimpleNamespace(
        file_hash=sha256, byte_size=len(raw), source_kind=SourceKind.NATIVE_PDF
    )
    identifier = uuid.uuid4()
    grants = {identifier}
    db = AsyncMock()
    db.__aenter__.return_value = db
    db.get.return_value = document
    db.scalar.return_value = raw

    async def allowed_documents(_factory, entry):
        return grants.copy() if entry.principal == "reader" else set()

    monkeypatch.setattr(product_access, "allowed_documents", allowed_documents)
    config = ConfigFile()
    app = FastAPI()
    app.state.config = SimpleNamespace(file=config)
    app.state.ingest = SimpleNamespace(factory=lambda: db)
    app.include_router(product_sources.router, prefix="/api/v1")
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {"principal": name, "token_sha256": hashlib.sha256(name.encode()).hexdigest()}
                for name in ("reader", "other")
            ]
        ),
    )
    path = f"/api/v1/product-documents/{identifier}/source-pdf"
    url = f"{path}?sha256={sha256}"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get(url)).status_code == 401
        assert (
            await client.post(
                "/api/v1/product-session",
                headers={"X-FinTrace-Request": "1"},
                json={"token": "reader"},
            )
        ).status_code == 200
        assert (await client.get(url)).status_code == 404
        config.answer_presentation.v2_enabled = True
        assert (await client.get(path)).status_code == 422
        for method in ("GET", "HEAD"):
            hidden = await client.request(
                method, url, headers={"Authorization": "Bearer other", "Range": "bytes=invalid"}
            )
            assert hidden.status_code == 404
            assert "ETag" not in hidden.headers and "Content-Range" not in hidden.headers
        db.get.assert_not_awaited()

        full = await client.get(url)
        assert full.status_code == 200
        assert full.content == raw
        assert full.headers["ETag"] == f'"{sha256}"'
        assert full.headers["Cache-Control"] == "no-store"
        assert full.headers["Content-Type"] == "application/pdf"
        assert full.headers["X-Content-Type-Options"] == "nosniff"
        head = await client.head(url, headers={"Range": "bytes=0-9"})
        assert head.status_code == 200 and head.content == b""
        assert head.headers["Content-Length"] == str(len(raw))
        for requested, start, end in (
            ("bytes=0-9", 0, 9),
            ("bytes=-8", len(raw) - 8, len(raw) - 1),
        ):
            part = await client.get(
                url, headers={"Range": requested, "If-Range": full.headers["ETag"]}
            )
            assert part.status_code == 206 and part.content == raw[start : end + 1]
            assert part.headers["Content-Range"] == f"bytes {start}-{end}/{len(raw)}"
            assert part.headers["Content-Length"] == str(end - start + 1)
        for requested in (f"bytes={len(raw)}-", "bytes=0-9,20-29", "bytes=-0"):
            rejected = await client.get(url, headers={"Range": requested})
            assert rejected.status_code == 416
            assert rejected.headers["Content-Range"] == f"bytes */{len(raw)}"
        changed = await client.get(url, headers={"Range": "bytes=0-9", "If-Range": '"old"'})
        assert changed.status_code == 200 and changed.content == raw

        wrong_digest = await client.get(f"{path}?sha256={'0' * 64}")
        assert wrong_digest.status_code == 404
        db.scalar.return_value = raw + b"drift"
        assert (await client.get(url)).status_code == 404
        db.scalar.return_value = None
        assert (await client.get(url)).status_code == 404
        document.source_kind = SourceKind.HTML_FILING
        assert (await client.get(url)).status_code == 404
        grants.clear()
        db.get.reset_mock()
        revoked = await client.get(
            url, headers={"Range": "bytes=0-9", "If-Range": full.headers["ETag"]}
        )
        assert revoked.status_code == 404 and "ETag" not in revoked.headers
        db.get.assert_not_awaited()


@pytest.mark.integration
async def test_read_full_original_from_postgres_and_revoke_grant(factory):
    path = os.environ.get("FINTRACE_ADR0078_REPORT")
    if not path:
        pytest.skip("需要冻结的京东方 A 2024 年报完整原件")
    raw = await asyncio.to_thread(Path(path).read_bytes)
    sha256 = hashlib.sha256(raw).hexdigest()
    assert sha256 == "a13a980ddbe73eb14809d83b15571db07dd97d918c5b388775ec6b71049e75ba"
    identifier, job_id = uuid.uuid4(), uuid.uuid4()
    async with factory() as db, db.begin():
        db.add(
            Document(
                doc_id=identifier,
                file_hash=sha256,
                byte_size=len(raw),
                source_kind=SourceKind.NATIVE_PDF,
            )
        )
        await db.flush()
        db.add(
            IngestJob(
                job_id=job_id,
                doc_id=identifier,
                file_hash=sha256,
                status=JobStatus.SUCCEEDED,
                source_data=raw,
            )
        )
        await db.flush()
        db.add(ProductUpload(principal="reader", job_id=job_id))

    config = ConfigFile()
    config.answer_presentation.v2_enabled = True
    app = FastAPI()
    app.state.config = SimpleNamespace(file=config)
    app.state.ingest = SimpleNamespace(factory=factory)
    app.include_router(product_sources.router, prefix="/api/v1")
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[{"principal": "reader", "token_sha256": hashlib.sha256(b"reader").hexdigest()}]
        ),
    )
    url = f"/api/v1/product-documents/{identifier}/source-pdf?sha256={sha256}"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": "Bearer reader"},
    ) as client:
        result = await client.get(url)
        assert result.status_code == 200 and result.content == raw
        with pymupdf.open(stream=result.content, filetype="pdf") as pdf:
            assert len(pdf) == 258
            matches = pdf[107].search_for("198,380,605,661")
            assert len(matches) == 1
            assert tuple(matches[0]) == pytest.approx((342.79, 224.509, 425.491, 236.818), abs=0.01)
        async with factory() as db, db.begin():
            upload = await db.get(ProductUpload, ("reader", job_id))
            await db.delete(upload)
        revoked = await client.get(
            url, headers={"Range": "bytes=0-9", "If-Range": result.headers["ETag"]}
        )
        assert revoked.status_code == 404 and "ETag" not in revoked.headers


def test_answer_view_indexes_only_final_numeric_segments_and_versioned_sources():
    answer = {
        "presentation_version": "answer-presentation-v1",
        "answer": "文本保持一致",
        "sufficiency": "sufficient",
        "health": "normal",
        "answer_mode": "deterministic",
        "synthesis_status": "not_required",
        "gaps": [],
        "evidence": {
            "bundle_id": "bundle",
            "requirements": [{"kind": "numeric", "detail": "revenue", "satisfied": True}],
            "answer_slots": [{"evidence_id": "calc"}],
            "items": [{"evidence_id": "current", "value": "198380605661"}],
        },
        "segments": [
            {"text": "同比", "numeric": {"evidence_id": "calc"}, "source_refs": ["S1", "S2"]},
            {"text": "未验证", "numeric": {"evidence_id": "current"}, "source_refs": ["S1"]},
        ],
        "sources": [
            {
                "source_ref": ref,
                "parser_version": parser,
                "locator_version": LOCATOR_VERSION,
                "locators": [{"page_no": 108}],
            }
            for ref, parser in (("S1", __version__), ("S2", "unknown"))
        ],
    }
    result = with_answer_view(answer)
    view = result.pop("answer_view")
    assert result == answer
    assert view == {
        "version": "answer-view-v1",
        "bundle_id": "bundle",
        "sufficiency": "sufficient",
        "health": "normal",
        "answer_mode": "deterministic",
        "synthesis_status": "not_required",
        "requirements": [{"kind": "numeric", "detail": "revenue", "satisfied": True, "gap": None}],
        "gaps": [],
        "numeric_segment_indexes": [0],
        "source_refs": ["S1", "S2"],
        "pdf_source_refs": ["S1"],
        "preferred_locators": {},
        "candidate_evidence_ids": [],
    }
    disputed = with_answer_view({**answer, "sufficiency": "conflicting", "segments": []})[
        "answer_view"
    ]
    assert disputed["numeric_segment_indexes"] == []
    assert disputed["candidate_evidence_ids"] == ["current"]
    row = {
        **answer,
        "segments": [
            {
                "source_refs": ["S1"],
                "numeric": {
                    "evidence_id": "calc",
                    "source_type": "table",
                    "numeric_cell_locator": "table#3@r2c1",
                },
            }
        ],
        "sources": [
            {
                **answer["sources"][0],
                "locators": [
                    {"table_ordinal": 3, "row_idx": 2, "col_idx": 0, "page_no": 108},
                    {"table_ordinal": 3, "row_idx": 2, "col_idx": 1, "page_no": 108},
                ],
            }
        ],
    }
    assert with_answer_view(row)["answer_view"]["preferred_locators"] == {"S1": 1}
    legacy = {"answer": "历史答案"}
    assert with_answer_view(legacy) is legacy
