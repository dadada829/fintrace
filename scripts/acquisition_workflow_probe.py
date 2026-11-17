"""Real acquisition P4 -> full P1 -> persisted content verification, in a task-owned DB.

The question is explicitly mapped by the operator to a structured request. This
does not pretend to test a natural-language acquisition endpoint or ready Q&A.
Reusing --output resumes the same request and journals, never a new download.
Run from backend so the real MCP subprocess can import app.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.acquisition.cninfo import CninfoDiscovery
from app.acquisition.contracts import AcquisitionRequest, IssuerKey, IssuerRecord
from app.acquisition.http import SourceHTTP, source_client
from app.acquisition.repository import get_acquisition
from app.acquisition.runtime import AcquisitionRuntime
from app.acquisition.source_store import SourceStore
from app.api.product_access import AccessEntry, allowed_documents
from app.config.models import IngestSection, RunsSection
from app.config.settings import EnvSettings
from app.db.models.acquisition import ReportDocumentBinding
from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.index_jobs import IndexJob
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.models.jobs import IngestJob
from app.embed.client import EmbeddingClient
from app.facts.production import producer_digest
from app.gating.identity import load_principal, new_token, upsert_principal
from app.ingest.jobs import IngestRuntime
from app.runs import repository as core
from app.runs.worker import RunWorker


def save(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def candidate() -> dict:
    paths = [
        *sorted((ROOT / "backend/app/acquisition").glob("*.py")),
        *(
            ROOT / "backend" / p
            for p in (
                "app/runs/executor.py",
                "app/runs/worker.py",
                "app/runs/repository.py",
                "app/api/product_access.py",
                "app/ingest/jobs.py",
                "app/api/routers/fact_production.py",
                "app/api/routers/upload_product.py",
                "app/facts/production.py",
            )
        ),
    ]
    result = {
        str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }
    result["facts_producer_sha256"] = producer_digest()
    for name in ("acquisition_workflow_probe.py", "acquisition_consumer_probe.py"):
        path = ROOT / "scripts" / name
        result["scripts/" + name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


async def probe(args: argparse.Namespace) -> dict:
    record = json.loads(args.database_record.read_bytes())
    business_url = make_url(EnvSettings().database_url)
    database = record["database"]
    if not database.startswith("fintrace_acq_") or database == business_url.database:
        raise ValueError("仅允许明确登记的获取验收库；业务库只做只读摘要核对")
    source = SourceStore(args.manifest, args.sha256)
    args.output.mkdir(parents=True, exist_ok=True)
    state_path = args.output / "frozen-request.json"
    if not state_path.exists():
        request = AcquisitionRequest(
            request_id=uuid.uuid4(),
            issuer=IssuerKey(namespace=args.namespace, value=args.code),
            fiscal_year=args.year,
            as_of=datetime.now(UTC),
        )
        save(
            state_path,
            {
                "version": "acquisition-user-workflow-v1",
                "question": args.question
                or f"获取 {args.namespace}:{args.code} FY{args.year} 官方年度报告全文。",
                "mapping": "operator-mapped; no natural-language endpoint claimed",
                "request": request.model_dump(mode="json"),
                "directory_task_id": str(uuid.uuid4()),
                "creator": "workflow-user-" + uuid.uuid4().hex,
                "principal_id": "workflow-operator-" + uuid.uuid4().hex,
                "database": database,
                "source_manifest_sha256": source.expected_sha256,
                "candidate": candidate(),
                "expectations": [
                    "new file SHA in business DB",
                    "full P1",
                    "content verified",
                    "creator access",
                    "other user no access",
                    "no model calls",
                    "replay no HTTP",
                    "parse_only is not Q&A readiness",
                ],
                "sample_role": args.sample_role,
            },
        )
    state = json.loads(state_path.read_bytes())
    if (
        state["database"] != database
        or state["source_manifest_sha256"] != source.expected_sha256
        or state["candidate"] != candidate()
    ):
        raise ValueError("冻结候选、来源或验收库已变化；不能混用原测量")
    request = AcquisitionRequest.model_validate(state["request"])
    issuer_path = args.output / "issuer.json"
    if not issuer_path.exists() and args.issuer_record:
        raw = args.issuer_record.read_bytes()
        reused = json.loads(raw)
        reused["reuse"] = {
            "record_path": str(args.issuer_record),
            "record_sha256": hashlib.sha256(raw).hexdigest(),
            "note": "reuse directory evidence only; original source_usage retained, not new HTTP",
        }
        save(issuer_path, reused)
    if not issuer_path.exists():
        directory_id = state["directory_task_id"]
        source.register_task(
            directory_id,
            {
                "purpose": "issuer-directory-preparation",
                "issuer": request.issuer.model_dump(mode="json"),
            },
        )
        async with source_client() as client:
            discovery = CninfoDiscovery(
                source.manifest.policy,
                source.root / "metadata",
                client,
                requester=SourceHTTP(source, client),
                task_id=directory_id,
            )
            issuer = await discovery.resolve(request.freeze(request.as_of))
        save(
            issuer_path,
            {
                "issuer": issuer.model_dump(mode="json"),
                "evidence_refs": discovery.evidence_refs,
                "source_usage": source.usage(directory_id),
            },
        )
    issuer = IssuerRecord.model_validate(json.loads(issuer_path.read_bytes())["issuer"])
    engine = create_async_engine(business_url.set(database=database))
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with factory() as session:
        principal = await load_principal(session, state["principal_id"])
        if principal is None:
            principal = await upsert_principal(
                session,
                principal_id=state["principal_id"],
                display_name="Isolated real user workflow",
                token=new_token(),
                permissions=["view", "submit_intent"],
            )
            await session.commit()
    model_calls = []

    def forbid_model(request):
        model_calls.append(request.url.path)
        raise AssertionError("parse_only probe must not send model requests")

    def forbid_fake(*args, **kwargs):
        raise AssertionError("real acquisition probe reached fake provider")

    embedding = EmbeddingClient(
        base_url="https://models.invalid/v1",
        api_key=None,
        model="forbidden-in-parse-only",
        max_retries=0,
        transport=httpx.MockTransport(forbid_model),
    )
    ingest = IngestRuntime(factory, IngestSection(), embedding)
    runtime = AcquisitionRuntime.from_source(factory, source, runs_config=RunsSection())
    report = {
        "version": "acquisition-user-workflow-v1",
        "question": state["question"],
        "database": database,
        "candidate": state["candidate"],
        "sample_role": state["sample_role"],
        "natural_language_endpoint_tested": False,
        "g1_closed": False,
        "g2_closed": False,
        "directory_input": json.loads(issuer_path.read_bytes()),
    }
    try:
        await runtime.start()
        job = await runtime.create_request(
            creator=state["creator"],
            principal=principal,
            request=request,
            issuer=issuer,
        )
        report["acquisition_id"], report["run_id"] = (
            str(job.acquisition_id),
            str(job.run_id),
        )
        before = source.usage(str(job.acquisition_id))
        report["source_usage_before"] = before
        worker = RunWorker(
            factory,
            acquisition_registry=runtime.registry,
            provider_factory=forbid_fake,
            instance_id="workflow-" + uuid.uuid4().hex,
        )

        async def advance():
            claim = await core.claim_run(
                factory,
                job.run_id,
                worker_instance=worker.instance_id,
                lease_ttl_s=60,
                include_acquisitions=True,
            )
            if claim is not None:
                await worker.execute_run(job.run_id, claim[0])

        await advance()
        saved = await get_acquisition(factory, job.acquisition_id, creator=state["creator"])
        report["after_acquisition_stage"] = saved.stage
        if saved.binding_id is not None:
            async with factory() as session:
                binding = await session.get(ReportDocumentBinding, saved.binding_id)
                file_sha = binding.file_sha256
            check_path = args.output / "unregistered-file-check.json"
            if not check_path.exists():
                business = create_async_engine(business_url)
                try:
                    async with business.connect() as conn:
                        await conn.execute(text("SET TRANSACTION READ ONLY"))
                        existing = await conn.scalar(
                            select(func.count())
                            .select_from(Document)
                            .where(Document.file_hash == file_sha)
                        )
                    save(
                        check_path,
                        {
                            "checked_at": datetime.now(UTC).isoformat(),
                            "file_sha256": file_sha,
                            "business_document_matches": existing,
                            "business_database_read_only": True,
                        },
                    )
                finally:
                    await business.dispose()
            report["unregistered_check"] = json.loads(check_path.read_bytes())
            if report["unregistered_check"]["business_document_matches"] != 0:
                raise ValueError("真实摘要已在业务库登记，不符合本次新报告要求")
        if saved.ingest_job_id is not None:
            print("full P1 parsing or persisted readback", flush=True)
            await ingest.run(saved.ingest_job_id)
            await advance()
        saved = await get_acquisition(factory, job.acquisition_id, creator=state["creator"])
        run = await core.get_run(factory, job.run_id)
        report.update(
            stage=saved.stage,
            reason=saved.reason,
            run_status=run.status.value,
            access_granted=saved.access_granted,
        )
        report["steps"] = [
            {
                "id": s.logical_step_id,
                "status": s.status.value,
                "attempt": s.attempt,
                "error": s.error,
                "result": s.result,
            }
            for s in await core.list_steps(factory, job.run_id)
        ]
        async with factory() as session:
            if saved.ingest_job_id is not None:
                p1 = await session.get(IngestJob, saved.ingest_job_id)
                report["p1"] = {
                    "job_id": str(p1.job_id),
                    "status": p1.status.value,
                    "processing_policy": p1.processing_policy.value,
                    "progress": p1.progress,
                    "error": p1.error,
                }
            if saved.binding_id is not None:
                binding = await session.get(ReportDocumentBinding, saved.binding_id)
                report["binding"] = {
                    "id": str(binding.binding_id),
                    "status": binding.status,
                    "file_sha256": binding.file_sha256,
                    "bytes": binding.byte_count,
                    "doc_id": str(binding.doc_id) if binding.doc_id else None,
                    "parser": binding.parser_identity,
                    "verification": binding.verification,
                    "download_receipt": binding.download_receipt,
                }
                if binding.doc_id is not None:
                    doc_id = binding.doc_id
                    report["counts"] = {}
                    for model in (
                        Page,
                        Block,
                        Table,
                        Chunk,
                        FactProductionJob,
                        IndexJob,
                    ):
                        report["counts"][model.__tablename__] = await session.scalar(
                            select(func.count()).select_from(model).where(model.doc_id == doc_id)
                        )
                    report["counts"]["table_cells"] = await session.scalar(
                        select(func.count())
                        .select_from(TableCell)
                        .join(Table)
                        .where(Table.doc_id == doc_id)
                    )
                    document = await session.get(Document, doc_id)
                    report["page_count"] = document.page_count
        mine = await allowed_documents(
            factory, AccessEntry(principal=state["creator"], token_sha256="0" * 64)
        )
        others = await allowed_documents(
            factory,
            AccessEntry(principal="different-workflow-user", token_sha256="1" * 64),
        )
        report["creator_doc_ids"] = sorted(map(str, mine))
        report["other_doc_ids"] = sorted(map(str, others))
        replay = await runtime.create_request(
            creator=state["creator"],
            principal=principal,
            request=request,
            issuer=issuer,
        )
        report["create_replay_same_acquisition"] = replay.acquisition_id == job.acquisition_id
        report["full_qa_readiness_proven"] = False
        report["qa_reason"] = (
            "parse_only: facts/index not requested; individual answers need testing"
        )
        report["model_requests"] = len(model_calls)
        if model_calls:
            raise AssertionError("unexpected model call")
    finally:
        report["source_usage_after"] = (
            source.usage(report["acquisition_id"]) if "acquisition_id" in report else {}
        )
        report["directory_usage"] = source.usage(state["directory_task_id"])
        if "source_usage_before" in report:
            report["new_http_requests"] = (
                report["source_usage_after"]["http_requests"]
                - report["source_usage_before"]["http_requests"]
            )
        save(args.output / ("result-" + uuid.uuid4().hex + ".json"), report)
        await ingest.close()
        await runtime.close()
        await embedding.close()
        await engine.dispose()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--database-record", type=Path, required=True)
    parser.add_argument(
        "--issuer-record", type=Path, help="Reuse a frozen official directory record"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--code", default="603195")
    parser.add_argument("--namespace", choices=["cn-sse", "cn-szse", "cn-bse"], default="cn-sse")
    parser.add_argument("--sample-role", default="development; not independent G1/G2")
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument(
        "--question",
        help="请求叙述；省略时由结构化主体与财年生成，不沿用其他公司的问题",
    )
    result = asyncio.run(probe(parser.parse_args()))
    print(
        json.dumps(
            {
                k: result.get(k)
                for k in (
                    "stage",
                    "reason",
                    "run_status",
                    "page_count",
                    "counts",
                    "new_http_requests",
                    "full_qa_readiness_proven",
                )
            },
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
