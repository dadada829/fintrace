"""Product replay for numeric source loss after a successful upload."""

import hashlib
import secrets
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import update

from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessEntry, AccessRegistry, ProductAccessMiddleware
from app.api.routers import upload_product
from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.db.models.jobs import IngestJob
from tests.conftest import make_env
from tests.test_upload_facts_integration import annual, upload
from tests.test_upload_facts_integration import factory as factory

pytestmark = pytest.mark.integration


async def test_uploaded_fact_requires_original_source_and_current_access(factory):
    raw = annual()
    ingest, facts, source, job = await upload(factory, raw)
    try:
        assert job.status == "succeeded"
        app = FastAPI()
        app.include_router(upload_product.router, prefix="/api/v1")
        register_exception_handlers(app)
        app.state.ingest = ingest
        app.state.resources = SimpleNamespace(
            engine=factory.kw["bind"], embedding=None, rerank=None
        )
        app.state.config = ConfigManager(make_env(), file_config=ConfigFile())
        owner, other = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        owner_access = AccessEntry(
            principal="owner",
            token_sha256=hashlib.sha256(owner.encode()).hexdigest(),
            doc_ids=[source.doc_id],
        )
        app.add_middleware(
            ProductAccessMiddleware,
            registry=AccessRegistry(
                entries=[
                    owner_access,
                    AccessEntry(
                        principal="other", token_sha256=hashlib.sha256(other.encode()).hexdigest()
                    ),
                ]
            ),
            prefix="/api/v1",
        )
        query = {
            "query": "What was consolidated total revenue in fiscal year 2025?",
            "allowed_doc_ids": [str(source.doc_id)],
            "entity_id": str(job.entity_id),
            "metric_code": "total_revenue",
            "scope": "consolidated",
            "period_type": "duration",
            "period_start": "2025-01-01",
            "period_end": "2025-12-31",
            "currency": "USD",
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {owner}"},
        ) as client:
            healthy = await client.post("/api/v1/answers", json=query)
            assert healthy.status_code == 200, healthy.text
            assert len(healthy.json()["data"]["evidence"]["answer_slots"]) == 1
            denied = await client.post(
                "/api/v1/answers", json=query, headers={"Authorization": f"Bearer {other}"}
            )
            assert denied.status_code == 403
            assert denied.json()["data"] is None
            observed = []
            for content, reason in [
                (None, "source_deleted"),
                (raw.replace(b"<td>100</td>", b"<td>987</td>", 1), "hash_mismatch"),
            ]:
                async with factory() as session, session.begin():
                    await session.execute(
                        update(IngestJob)
                        .where(IngestJob.job_id == source.job_id)
                        .values(source_data=content)
                    )
                response = await client.post("/api/v1/answers", json=query)
                assert response.status_code == 200, response.text
                answer = response.json()["data"]
                bundle = answer["evidence"]
                assert "hydration_failed" in bundle["reason_codes"]
                assert any(reason in gap for gap in bundle["gaps"])
                observed.append(
                    (
                        reason,
                        bundle["sufficiency"],
                        len(bundle["answer_slots"]),
                        sum(bool(segment.get("numeric")) for segment in answer["segments"]),
                    )
                )
            assert observed == [
                ("source_deleted", "insufficient", 0, 0),
                ("hash_mismatch", "insufficient", 0, 0),
            ]
            async with factory() as session, session.begin():
                await session.execute(
                    update(IngestJob)
                    .where(IngestJob.job_id == source.job_id)
                    .values(source_data=raw)
                )
            recovered = await client.post("/api/v1/answers", json=query)
            assert recovered.status_code == 200
            assert len(recovered.json()["data"]["evidence"]["answer_slots"]) == 1
            owner_access.doc_ids.clear()
            revoked = await client.post("/api/v1/answers", json=query)
            assert revoked.status_code == 403
            assert revoked.json()["data"] is None
    finally:
        await ingest.close()
        await facts.close()
