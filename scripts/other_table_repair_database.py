"""ADR-0069 独立空库的真实上传与事实作业验证；禁止模型调用。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.db.models.facts import Fact
from app.facts.production import PRODUCER_VERSION, producer_digest
from app.main import create_app
from scripts import pdf_text_recovery_database as database

OUT = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c4"
PRIVATE = ROOT / "backend/var/other-table-repair-20261030/c4-v1"


async def _verify_active_positives(resources: dict, document: dict, fact: dict) -> int:
    positives = [ref for ref in document.get("references", []) if ref["expected_qualified"]]
    if not positives:
        return 0
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    try:
        async with async_sessionmaker(engine)() as session:
            for ref in positives:
                start = date.fromisoformat(ref["period_start"]) if ref.get("period_start") else None
                value = await session.scalar(
                    select(Fact.value_num).where(
                        Fact.entity_id == uuid.UUID(fact["entity_id"]),
                        Fact.metric_code == ref["metric_code"],
                        Fact.period_start == start,
                        Fact.period_end == date.fromisoformat(ref["period_end"]),
                        Fact.period_type == ("duration" if start else "point_in_time"),
                        Fact.scope == "consolidated",
                        Fact.unit == ref["unit"],
                        Fact.scale == ref["scale"],
                        Fact.currency == ref["currency"],
                        Fact.superseded_by.is_(None),
                    )
                )
                if value is None or value != Decimal(ref["value"]):
                    database.save(
                        OUT / f"active-value-mismatch-{document['document_id']}.json",
                        {
                            "document_id": document["document_id"],
                            "reference": ref,
                            "actual_active_value": str(value) if value is not None else None,
                        },
                    )
                    raise RuntimeError(
                        "Active fact value does not match the frozen source reference"
                    )
    finally:
        await engine.dispose()
    return len(positives)


async def _upload_documents(documents, upload, *, concurrency: int) -> list[dict]:
    """Bound independent uploads and preserve registration order in receipts."""
    if concurrency not in {1, 2, 3}:
        raise ValueError("upload concurrency must be between one and three")
    semaphore = asyncio.Semaphore(concurrency)
    results = {}

    async def one(index, document):
        async with semaphore:
            try:
                result = await upload(ROOT / document["path"])
            except Exception as error:
                database.save(
                    OUT / f"upload-failure-{index}.json",
                    {"document_id": document["document_id"], "error_type": type(error).__name__},
                )
                raise
            results[index] = {"document_id": document["document_id"], **result}
            database.save(OUT / "uploads.json", [results[i] for i in sorted(results)])

    async with asyncio.TaskGroup() as group:
        for index, document in enumerate(documents):
            group.create_task(one(index, document))
    return [results[i] for i in range(len(documents))]


async def run(
    resources: dict,
    *,
    documents: list[dict] | None = None,
    concurrency: int = 1,
    wait_seconds: int = 300,
    verify_active_positives: bool = False,
) -> None:
    if not 60 <= wait_seconds <= 3600:
        raise ValueError("QA wait must be between 60 and 3600 seconds")
    initial = database.readback(resources)
    if initial["counts"]["documents"] != 0:
        raise ValueError("真实空库验证不可使用已有文档")
    code = producer_digest()
    database.save(
        OUT / "initial.json",
        {
            "app_sha256": code,
            "initial": initial,
            "empty_documents_verified_before_app_start": True,
            "wait_seconds": wait_seconds,
        },
    )
    cfg = ConfigFile(
        ingest=IngestSection(
            max_concurrent_jobs=concurrency,
            auto_facts_enabled=True,
            auto_embed_enabled=False,
            product_models_enabled=False,
            ocr_enabled=False,
        ),
        storage=StorageSection(data_dir=str(PRIVATE / "data"), min_free_mb=0),
    )
    env = EnvSettings(
        _env_file=None,
        database_url=resources["writer_url"],
        redis_enabled=False,
        env="test",
        log_level="ERROR",
    )
    app = create_app(
        env,
        config=ConfigManager(env, file_config=cfg),
        configure_logging=False,
        load_db_overrides=False,
    )
    plan = (
        {"documents": documents}
        if documents is not None
        else json.loads(
            (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
        )
    )
    results = []
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://other-contract"
        ) as client,
    ):

        async def upload(path: Path) -> dict:
            fixture = next(d for d in plan["documents"] if ROOT / d["path"] == path)
            confirmation = None
            data = await asyncio.to_thread(path.read_bytes)
            response = await client.post("/api/v1/documents", files={"file": (path.name, data)})
            response.raise_for_status()
            ident = response.json()["data"]["job_id"]
            async with asyncio.timeout(wait_seconds):
                while True:
                    job = (await client.get(f"/api/v1/ingest-jobs/{ident}")).json()["data"]
                    if job["status"] in {"succeeded", "failed"}:
                        break
                    await asyncio.sleep(0.2)
                if job["status"] != "succeeded":
                    raise RuntimeError("真实上传失败")
                while True:
                    processing = (
                        await client.get(f"/api/v1/documents/{job['doc_id']}/processing")
                    ).json()["data"]
                    fact = processing["facts"]
                    if fact["status"] == "awaiting_entity" and fixture.get(
                        "qa_entity_confirmation"
                    ):
                        if confirmation is not None:
                            raise RuntimeError("测试主体确认后仍未续跑")
                        # 仅隔离验收使用预登记的显式确认，产品本身仍保持待确认。
                        # 不根据原件内容或提取结果临时选择发行人。
                        body = fixture["qa_entity_confirmation"]
                        confirmed = await client.post(
                            f"/api/v1/fact-production-jobs/{fact['job_id']}/confirm-entity",
                            json=body,
                        )
                        confirmed.raise_for_status()
                        confirmation = {
                            "before": fact,
                            "request": body,
                            "after": confirmed.json()["data"],
                        }
                        continue
                    if fact["status"] not in {"pending", "running"}:
                        break
                    await asyncio.sleep(0.2)
            if fact["status"] != "succeeded" or fact["producer_version"] != PRODUCER_VERSION:
                raise RuntimeError("事实作业未成功或版本不符")
            verified = (
                await _verify_active_positives(resources, fixture, fact)
                if verify_active_positives
                else None
            )
            return {
                "ingest": job,
                "processing": processing,
                "qa_entity_confirmation": confirmation,
                "active_positive_cells_verified": verified,
            }

        if concurrency == 1:
            for document in plan["documents"]:
                result = await upload(ROOT / document["path"])
                results.append({"document_id": document["document_id"], **result})
                database.save(OUT / "uploads.json", results)
        else:
            results = await _upload_documents(plan["documents"], upload, concurrency=concurrency)
        before_replay = database.readback(resources)
        await upload(ROOT / plan["documents"][0]["path"])
        if before_replay != database.readback(resources):
            raise RuntimeError("重复上传改变业务行或主体身份")
    if code != producer_digest():
        raise RuntimeError("运行期间源码变化，拒绝合并候选成绩")
    database.save(
        OUT / "result.json",
        {
            "status": "passed",
            "initial": initial,
            "final": before_replay,
            "app_sha256": code,
            "producer_version": PRODUCER_VERSION,
            "upload_concurrency": concurrency,
            "replay_unchanged": True,
            "limit": "尚不包含全部并发/故障/写入先后专项",
        },
    )


def main() -> None:
    global PRIVATE, OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final-candidate", action="store_true")
    args = parser.parse_args()
    if args.final_candidate:
        PRIVATE = ROOT / "backend/var/other-table-repair-20261030/c4-v2"
        OUT = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c4/final"
    database.PRIVATE, database.OUT = PRIVATE, OUT
    try:
        resources = database.prepare(ROOT, resume_missing_plan=True)
        asyncio.run(run(resources))
    except Exception as exc:  # noqa: BLE001 -- CLI 记录失败类型，避免输出连接凭据
        database.save(
            OUT / "failure.json",
            {
                "status": "not_passed",
                "error_type": type(exc).__name__,
                "producer_version": PRODUCER_VERSION,
                "message": "未完成本批验证；保留资源计划，不自动换库",
            },
        )
        print(json.dumps({"status": "not_passed", "error_type": type(exc).__name__}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
