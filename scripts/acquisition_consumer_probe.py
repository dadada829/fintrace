"""Ask an actual question through existing product APIs after isolated acquisition.

Uses the task-owned database and real persisted P1 data. No parser replacement,
fabricated answer, live model service, business database write or listening server.
The acquisition API itself is not supplied by this probe.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import httpx
from fastapi import FastAPI
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.acquisition.repository import get_acquisition
from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.api.routers import documents, fact_production, upload_product
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection
from app.config.settings import EnvSettings
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Table, TableCell
from app.embed.client import EmbeddingClient
from app.facts.production import FactProductionRuntime, get_job, job_info
from app.gating.identity import new_token
from app.ingest.jobs import IngestRuntime
from scripts.acquisition_workflow_probe import candidate


async def facts_readback(factory, doc_id, metric_code):
    async with factory() as session:
        rows = (
            await session.execute(
                select(Fact, TableCell, Table)
                .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
                .join(Table, TableCell.table_id == Table.table_id)
                .where(Table.doc_id == uuid.UUID(doc_id), Fact.superseded_by.is_(None))
                .order_by(Fact.metric_code, Fact.period_end, Fact.scope)
            )
        ).all()
        return {
            "active_facts": len(rows),
            "entities": await session.scalar(select(func.count()).select_from(Entity)),
            "identifiers": await session.scalar(select(func.count()).select_from(EntityIdentifier)),
            "fact_jobs": await session.scalar(
                select(func.count())
                .select_from(FactProductionJob)
                .where(FactProductionJob.doc_id == uuid.UUID(doc_id))
            ),
            "gaps": await session.scalar(
                select(func.count())
                .select_from(FactGap)
                .where(FactGap.document_id == uuid.UUID(doc_id))
            ),
            "target_facts": [
                {
                    "fact_id": str(f.fact_id),
                    "entity_id": str(f.entity_id),
                    "value": str(f.value_num),
                    "metric_code": f.metric_code,
                    "period_start": str(f.period_start),
                    "period_end": str(f.period_end),
                    "period_type": f.period_type,
                    "scope": f.scope,
                    "unit": f.unit,
                    "scale": f.scale,
                    "currency": f.currency,
                    "xbrl_agreement": f.xbrl_agreement,
                    "label": f.label,
                    "source_cell_id": str(cell.cell_id),
                    "raw_text": cell.raw_text,
                    "source_chunk_id": str(f.source_chunk_id),
                    "table_ordinal": table.ordinal,
                    "table_title": table.title,
                    "page": table.page_no,
                    "row": cell.row_idx,
                    "col": cell.col_idx,
                    "header_path": cell.header_path,
                    "bbox": cell.bbox,
                }
                for f, cell, table in rows
                if f.metric_code == metric_code
            ],
        }


async def wait_fact_job(factory, job_id):
    async with asyncio.timeout(900):
        while True:
            job = await get_job(factory, job_id)
            if job.status not in {"pending", "running"}:
                return job
            await asyncio.sleep(0.25)


def compare_expected(expected, readback, answer):
    data = answer["body"].get("data") or {}
    matches = [
        f
        for f in readback["target_facts"]
        if all(
            f.get(k) == expected[k]
            for k in (
                "period_start",
                "period_end",
                "period_type",
                "scope",
                "currency",
                "scale",
            )
        )
    ]
    value_matches = len(matches) == 1 and Decimal(matches[0]["value"]) == Decimal(expected["value"])
    citations = data.get("citations", [])
    slots = (data.get("evidence") or {}).get("answer_slots", [])
    return {
        "fact_matches_frozen_original": value_matches,
        "source_page_matches": value_matches and matches[0]["page"] == expected["page"],
        "answer_sufficient": data.get("sufficiency") == "sufficient",
        "answer_slot_value_matches": any(
            Decimal(str(slot["value"])) == Decimal(expected["value"])
            and slot["scale"] == expected["scale"]
            and slot["currency"] == expected["currency"]
            for slot in slots
        ),
        "answer_cites_original_cell": value_matches
        and any(
            all(
                loc.get(key) == matches[0][field]
                for key, field in (
                    ("table_ordinal", "table_ordinal"),
                    ("row_idx", "row"),
                    ("col_idx", "col"),
                    ("page_no", "page"),
                )
            )
            for c in citations
            for loc in c["locators"]
        ),
    }


async def probe(args):
    frozen = json.loads(args.frozen_request.read_bytes())
    if frozen["candidate"] != candidate():
        raise ValueError("消费源码与冻结候选不一致")
    expected = json.loads(args.expected.read_bytes()) if args.expected else None
    metric_code = expected["metric_code"] if expected else "total_revenue"
    default = make_url(EnvSettings().database_url)
    database = frozen["database"]
    if not database.startswith("fintrace_acq_") or database == default.database:
        raise ValueError("消费探针仅允许本任务登记的验收库")
    engine = create_async_engine(default.set(database=database))
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with factory() as session:
        acquisition_id = await session.scalar(
            select(AcquisitionJob.acquisition_id).where(
                AcquisitionJob.creator == frozen["creator"],
                AcquisitionJob.request_id == uuid.UUID(frozen["request"]["request_id"]),
            )
        )
        job = await get_acquisition(factory, acquisition_id, creator=frozen["creator"])
        binding = await session.get(ReportDocumentBinding, job.binding_id)
        if not job.access_granted or binding.status != "content_verified":
            raise ValueError("正文身份尚未通过，不提前进入产品问答")
        doc_id = str(binding.doc_id)
    model_calls = []

    def forbid_model(request):
        model_calls.append(request.url.path)
        raise AssertionError("zero-model consumer probe attempted a model request")

    config = ConfigFile(
        ingest=IngestSection(product_models_enabled=False, product_max_questions=args.max_questions)
    )
    embedding = EmbeddingClient(
        base_url="https://models.invalid",
        api_key=None,
        model="forbidden",
        max_retries=0,
        transport=httpx.MockTransport(forbid_model),
    )
    facts = FactProductionRuntime(factory)
    ingest = IngestRuntime(factory, config.ingest, embedding, facts=facts)
    app = FastAPI()
    for router in (documents.router, fact_production.router, upload_product.router):
        app.include_router(router, prefix="/api/v1")
    app.state.ingest = ingest
    app.state.facts = facts
    app.state.resources = SimpleNamespace(engine=engine, embedding=None, rerank=None)
    app.state.config = ConfigManager(EnvSettings(), file_config=config)
    tokens = [new_token(), new_token()]
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {
                    "principal": principal,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                }
                for principal, token in zip(
                    (frozen["creator"], "unrelated-consumer"), tokens, strict=True
                )
            ]
        ),
    )
    register_exception_handlers(app)
    result = {
        "version": "acquisition-consumer-probe-v2",
        "database": database,
        "doc_id": doc_id,
        "source_sha256": binding.file_sha256,
        "query": args.question,
        "models_enabled": False,
        "production_app_startup_tested": False,
        "ingest_config": config.ingest.model_dump(mode="json"),
        "candidate": frozen["candidate"],
        "sample_role": frozen["sample_role"],
        "expected_sha256": hashlib.sha256(args.expected.read_bytes()).hexdigest()
        if expected
        else None,
    }
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://isolated-product",
            headers={"Authorization": "Bearer " + tokens[0]},
        ) as client:
            result["before_facts"] = await facts_readback(factory, doc_id, metric_code)
            for name, path in (
                ("documents", "/product-documents"),
                ("processing", f"/documents/{doc_id}/processing"),
            ):
                response = await client.get("/api/v1" + path)
                result[name] = {"status": response.status_code, "body": response.json()}
            if args.process_facts:
                path = f"/api/v1/documents/{doc_id}/fact-production"
                response = await client.post(path)
                result["fact_request"] = {
                    "status": response.status_code,
                    "body": response.json(),
                }
                if response.status_code != 202:
                    raise ValueError("显式事实生产请求失败")
                job_id = uuid.UUID(response.json()["data"]["job_id"])
                job = await wait_fact_job(factory, job_id)
                result["fact_job"] = job_info(job)
                result["after_facts"] = await facts_readback(factory, doc_id, metric_code)
                response = await client.post(path)
                result["repeat_fact_request"] = {
                    "status": response.status_code,
                    "body": response.json(),
                }
                await facts.close()
                facts = FactProductionRuntime(factory)
                app.state.facts = ingest.facts = facts
                await facts.run(job_id)
                result["after_restart"] = await facts_readback(factory, doc_id, metric_code)
                response = await client.get(f"/api/v1/documents/{doc_id}/processing")
                result["processing_after_facts"] = {
                    "status": response.status_code,
                    "body": response.json(),
                }
                async with factory() as session:
                    result["frozen_source_snapshot"] = await session.scalar(
                        select(FactProductionJob.source_snapshot).where(
                            FactProductionJob.job_id == job_id
                        )
                    )
            response = await client.post(
                "/api/v1/answers",
                json={"query": args.question, "allowed_doc_ids": [doc_id]},
            )
            result["answer"] = {"status": response.status_code, "body": response.json()}
            if expected:
                if expected["source_sha256"] != binding.file_sha256:
                    raise ValueError("冻结预期来自不同原件")
                result["comparison"] = compare_expected(
                    expected, result["after_facts"], result["answer"]
                )
            client.headers["Authorization"] = "Bearer " + tokens[1]
            response = await client.get("/api/v1/product-documents")
            result["other_documents"] = {
                "status": response.status_code,
                "body": response.json(),
            }
        result["model_requests"] = len(model_calls)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        return result
    finally:
        await ingest.close()
        await facts.close()
        await embedding.close()
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--question", default="公牛集团2024年合并营业收入是多少？")
    parser.add_argument("--process-facts", action="store_true")
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--max-questions", type=int, default=6)
    result = asyncio.run(probe(parser.parse_args()))
    answer = result["answer"]
    data = answer["body"].get("data") or {}
    print(
        json.dumps(
            {
                "http_status": answer["status"],
                "sufficiency": data.get("sufficiency"),
                "answer": data.get("answer"),
                "citations": len(data.get("citations", [])),
                "gaps": data.get("gaps"),
                "error_code": answer["body"].get("code"),
            },
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
