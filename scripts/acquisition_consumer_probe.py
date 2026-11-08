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
from pathlib import Path
from types import SimpleNamespace

import httpx
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.acquisition.repository import get_acquisition
from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.api.routers import documents, upload_product
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection
from app.config.settings import EnvSettings
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.embed.client import EmbeddingClient
from app.gating.identity import new_token
from app.ingest.jobs import IngestRuntime


async def probe(args):
    frozen = json.loads(args.frozen_request.read_bytes())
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

    config = ConfigFile(ingest=IngestSection(product_models_enabled=False))
    embedding = EmbeddingClient(
        base_url="https://models.invalid",
        api_key=None,
        model="forbidden",
        max_retries=0,
        transport=httpx.MockTransport(forbid_model),
    )
    ingest = IngestRuntime(factory, config.ingest, embedding)
    app = FastAPI()
    for router in (documents.router, upload_product.router):
        app.include_router(router, prefix="/api/v1")
    app.state.ingest = ingest
    app.state.resources = SimpleNamespace(engine=engine, embedding=None, rerank=None)
    app.state.config = ConfigManager(EnvSettings(), file_config=config)
    tokens = [new_token(), new_token()]
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {"principal": principal, "token_sha256": hashlib.sha256(token.encode()).hexdigest()}
                for principal, token in zip(
                    (frozen["creator"], "unrelated-consumer"), tokens, strict=True
                )
            ]
        ),
    )
    register_exception_handlers(app)
    result = {
        "version": "acquisition-consumer-probe-v1",
        "database": database,
        "doc_id": doc_id,
        "source_sha256": binding.file_sha256,
        "query": args.question,
        "models_enabled": False,
        "production_app_startup_tested": False,
    }
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://isolated-product",
            headers={"Authorization": "Bearer " + tokens[0]},
        ) as client:
            for name, path in (
                ("documents", "/product-documents"),
                ("processing", f"/documents/{doc_id}/processing"),
            ):
                response = await client.get("/api/v1" + path)
                result[name] = {"status": response.status_code, "body": response.json()}
            response = await client.post(
                "/api/v1/answers", json={"query": args.question, "allowed_doc_ids": [doc_id]}
            )
            result["answer"] = {"status": response.status_code, "body": response.json()}
            client.headers["Authorization"] = "Bearer " + tokens[1]
            response = await client.get("/api/v1/product-documents")
            result["other_documents"] = {"status": response.status_code, "body": response.json()}
        result["model_requests"] = len(model_calls)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        return result
    finally:
        await ingest.close()
        await embedding.close()
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--question", default="公牛集团2024年营业收入是多少？")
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
