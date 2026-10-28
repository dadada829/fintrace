"""真实工程身份把本批原件写入新库，独立reader回查；不生产事实或调用模型。"""

# ruff: noqa: E402
from __future__ import annotations

import asyncio
import csv
import gzip
import hashlib
import io
import json
import socket
import subprocess
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence"
PRIVATE = ROOT / "backend/var/p5-r10-profile-runtime-20261028"
sys.path.insert(0, str(ROOT / "backend"))
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import ownership_parser
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import undefer

from app.config.models import IngestSection
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.facts import Fact
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.ingest.jobs import IngestRuntime, get_job, retry_job, submit_job


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结执行文件变化")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def original(row):
    path = (ROOT / row["archive"]).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
        raise ValueError("执行原件摘要或大小变化")
    return raw


def engineering_actor(plan):
    value = subprocess.check_output(
        [r"C:\Windows\System32\whoami.exe", "/user", "/fo", "csv", "/nh"], text=True
    )
    name, sid = next(csv.reader(io.StringIO(value.strip())))
    if sid != plan["engineering_sid"] or Path(plan["execution_root"]).resolve() != ROOT:
        raise ValueError("要求本批真实工程身份及独立执行目录")
    return {"name": name, "sid": sid}


async def load_source_job(session, job_id):
    return await session.get(IngestJob, job_id, options=(undefer(IngestJob.source_data),))


async def execute():
    plan = load(BASE / "source-plan.json")
    actor = engineering_actor(plan)
    resources = load(PRIVATE / "runtime-resources.json")
    environment = load(BASE / "environment-plan.json")
    if (resources["database"], resources["app_role"], resources["reader_role"]) != (
        environment["database"],
        environment["app"],
        environment["reader"],
    ):
        raise ValueError("受限资源与公开登记身份不符")
    if not resources["database"].startswith("fintrace_p5_profile_sources_"):
        raise ValueError("不是本批专用库")
    original_connect = socket.socket.connect

    def database_only(sock, address):
        if not isinstance(address, tuple) or address[:2] != (
            environment["host"],
            environment["port"],
        ):
            raise ValueError("本批只允许登记数据库网络连接")
        return original_connect(sock, address)

    receipt = BASE / "artifacts/runtime-result-v3.json"
    if receipt.exists():
        if load(receipt)["plan_sha256"] != sha((BASE / "source-plan.json").read_bytes()):
            raise ValueError("已完成收据对应其他计划")
        return
    writer_engine = create_async_engine(resources["app_url"], hide_parameters=True)
    reader_engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    writer = async_sessionmaker(writer_engine, expire_on_commit=False)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    runtime = IngestRuntime(
        writer,
        IngestSection(auto_facts_enabled=False, auto_embed_enabled=False, ocr_enabled=False),
        object(),
        parser=ownership_parser.parse,
    )
    records = []
    socket.socket.connect = database_only
    try:
        async with writer() as session:
            identity = (await session.execute(text("SELECT current_database(),current_user"))).one()
            if tuple(identity) != (resources["database"], resources["app_role"]):
                raise ValueError("writer目标或身份不符")
        for index, row in enumerate(plan["sources"]):
            checkpoint = PRIVATE / (
                f"xml-v3-{index:03}.json" if row["format"] == "xml" else f"job-{index:03}.json"
            )
            raw = original(row)
            if checkpoint.exists():
                state = load(checkpoint)
                if state["sha256"] != row["sha256"]:
                    raise ValueError("检查点原件不符")
                job_id = UUID(state["job_id"])
            elif row["format"] == "xml" and (PRIVATE / f"job-{index:03}.json").exists():
                previous = load(PRIVATE / f"job-{index:03}.json")
                prior_job = await get_job(writer, UUID(previous["job_id"]))
                if (
                    previous["sha256"] != row["sha256"]
                    or str(prior_job.status) != "failed"
                    or prior_job.file_hash != row["sha256"]
                    or prior_job.embed_requested
                ):
                    raise ValueError("仅允许诊断后续接已登记的XML失败作业")
                job = await retry_job(writer, prior_job.job_id)
                job_id = job.job_id
                save(
                    checkpoint,
                    {
                        "job_id": str(job_id),
                        "sha256": row["sha256"],
                        "supersedes_failed_job_id": previous["job_id"],
                    },
                )
            else:
                job = await submit_job(
                    writer,
                    data=raw,
                    filename=f"source-{index:03}.{row['format']}",
                    embed=False,
                    trace_id="p5-profile-runtime-20261028",
                )
                job_id = job.job_id
                save(checkpoint, {"job_id": str(job_id), "sha256": row["sha256"]})
            job = await get_job(writer, job_id)
            if str(job.status) == "pending":
                await runtime.run(job_id)
                job = await get_job(writer, job_id)
            if str(job.status) != "succeeded" or job.embed_requested:
                raise ValueError("来源摄取未完成；保留原检查点，不自动重发或换库")
            async with reader() as session, session.begin():
                identity = (
                    await session.execute(
                        text(
                            "SELECT current_database(),current_user,"
                            "current_setting('transaction_read_only')"
                        )
                    )
                ).one()
                if tuple(identity) != (resources["database"], resources["reader_role"], "on"):
                    raise ValueError("独立reader身份或只读状态不符")
                stored = await load_source_job(session, job_id)
                doc = await session.get(Document, stored.doc_id)
                if (
                    sha(bytes(stored.source_data)) != row["sha256"]
                    or doc.file_hash != row["sha256"]
                    or doc.byte_size != len(raw)
                ):
                    raise ValueError("reader原件回读不一致")
                records.append(
                    {
                        "key": row["key"],
                        "ticker": row["ticker"],
                        "doc_id": str(doc.doc_id),
                        "job_id": str(job_id),
                        "sha256": doc.file_hash,
                        "original_bytes": doc.byte_size,
                        "original_format": row["format"],
                        "source_kind": str(doc.source_kind),
                        "financial_document_ref_compatible": str(doc.source_kind) != "unknown",
                        "reader_source_bytes_verified": True,
                    }
                )
        async with reader() as session:
            facts = await session.scalar(select(func.count()).select_from(Fact))
            embeddings = await session.scalar(select(func.count()).select_from(ChunkEmbedding))
            if facts or embeddings:
                raise ValueError("来源绑定批次意外生成事实或向量")
        save(
            receipt,
            {
                "actor": actor,
                "database": resources["database"],
                "plan_sha256": sha((BASE / "source-plan.json").read_bytes()),
                "sources": records,
                "source_count": len(records),
                "financial_facts": facts,
                "embeddings": embeddings,
                "model_calls": 0,
                "full_profile_receipt_issued": False,
                "scope": "runtime_source_registry_not_final_profile_qualification",
                "xml_parser_version": ownership_parser.VERSION,
                "xml_parser_sha256": ownership_parser.SHA256,
            },
        )
    finally:
        await runtime.close()
        await writer_engine.dispose()
        await reader_engine.dispose()
        socket.socket.connect = original_connect


if __name__ == "__main__":
    asyncio.run(execute())
