"""真实工程令牌下执行本批专用库摄取与 Committer，再用只读角色导出。"""

# 固定项目目录须先加入模块路径，再导入应用。

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import (
    BASE,
    OUT,
    PRIVATE,
    actor,
    checked_url,
    database_network_only,
    encoded,
    engineering_actor,
    original,
    plan,
    selected,
    sha,
    spec,
    verify_runtime,
    write_new,
)
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.diligence.contracts import AnalysisScope, DecimalPolicy
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.facts.committer import commit_facts, seed_metric_dict
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from app.ingest.parser import parse_document
from app.runs.isolation import EnvironmentBinding, snapshot_environment, verify_environment


async def ingest():
    identity = engineering_actor()
    if (OUT / "ingestion.json").exists():
        return
    engine = create_async_engine(checked_url("writer"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    parsed_cache = []

    def parser(raw, **kwargs):
        parsed = parse_document(raw, **kwargs)
        parsed_cache.append(parsed)
        return parsed

    runtime = IngestRuntime(factory, IngestSection(ocr_enabled=False), object(), parser=parser)
    try:
        async with factory() as session:
            actual = (await session.execute(text("SELECT current_database(), current_user"))).one()
            if tuple(actual) != (plan()["database"], plan()["writer_role"]):
                raise ValueError("实际写入身份或目标不符")
            if await session.scalar(select(func.count()).select_from(Fact)):
                raise ValueError("已有事实但无完成收据，须先复核，不自动覆盖")
        raw = original()
        checkpoint = PRIVATE / "job.json"
        if checkpoint.exists():
            from uuid import UUID

            job_id = UUID(json.loads(checkpoint.read_bytes())["job_id"])
        else:
            job = await submit_job(
                factory,
                data=raw,
                filename="rubrik-fy2026.pdf",
                embed=False,
                trace_id="p5-r10-admission-20261025",
            )
            job_id = job.job_id
            write_new(checkpoint, encoded({"job_id": str(job_id), "source_sha256": sha(raw)}))
        before = await get_job(factory, job_id)
        if str(before.status) != "succeeded":
            await runtime.run(job_id)
        finished = await get_job(factory, job_id)
        if (
            str(finished.status) != "succeeded"
            or finished.embed_requested
            or finished.progress["embed"]["state"] != "skipped"
        ):
            raise ValueError("摄取任务未成功或意外请求 embedding")
        parsed = (
            parsed_cache[-1] if parsed_cache else parse_document(raw, filename="rubrik-fy2026.pdf")
        )
        candidates = selected(parsed, raw)
        async with factory() as session, session.begin():
            await seed_metric_dict(session)
            entity = Entity(
                name="Rubrik, Inc.", cik="1943896", market="SEC", reporting_currency="USD"
            )
            session.add(entity)
            await session.flush()
            report = await commit_facts(
                session,
                entity_id=entity.entity_id,
                document_id=finished.doc_id,
                candidates=candidates,
            )
            await session.flush()
            if (
                report.written,
                report.duplicates,
                report.gaps,
                report.unresolved_cells,
                report.rejected_conflicts,
                report.superseded,
            ) != (3, 3, 0, 0, 0, 0):
                raise ValueError("Committer 写入/去重/拒收分母不符，事务回滚")
            facts = (
                await session.scalars(select(Fact).where(Fact.entity_id == entity.entity_id))
            ).all()
            primary = [c for c in spec()["expected"] if c["authority"] == "statement"]
            observed = {
                (
                    f.metric_code,
                    str(f.value),
                    f.source_table_ordinal,
                    f.source_row,
                    f.source_col,
                    f.source_authority,
                )
                for f in facts
            }
            expected = {
                (c["metric"], c["value"], c["table_ordinal"], *c["source_cell"], "statement")
                for c in primary
            }
            # 数据库存储可能保留 Decimal 尾零，金额按 Decimal 比较。
            from decimal import Decimal

            if {(a, Decimal(b), *rest) for a, b, *rest in observed} != {
                (a, Decimal(b), *rest) for a, b, *rest in expected
            }:
                raise ValueError("真实落库来源未选择三项主表")
            entity_id = str(entity.entity_id)
        write_new(
            OUT / "ingestion.json",
            encoded(
                {
                    "actor": identity,
                    "database": plan()["database"],
                    "database_role": plan()["writer_role"],
                    "source_sha256": sha(raw),
                    "original_bytes": len(raw),
                    "doc_id": str(finished.doc_id),
                    "entity_id": entity_id,
                    "job_id": str(job_id),
                    "candidate_count": len(candidates),
                    "commit": asdict(report),
                    "embed_state": "skipped",
                    "model_send_attempts": 0,
                }
            ),
        )
    finally:
        await runtime.close()
        await engine.dispose()


async def export(check):
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    if receipt["actor"]["sid"] != plan()["engineering_sid"]:
        raise ValueError("没有真实工程执行身份收据")
    engine = create_async_engine(
        checked_url("reader"),
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        if check:
            binding = EnvironmentBinding.model_validate_json(
                (OUT / "reader-binding.json").read_bytes()
            )
            await verify_environment(factory, binding)
        else:
            forbidden = ["postgres", "fintrace", "fintrace_eval", "fintrace_eval_20261011_v4"]
            observed = await snapshot_environment(
                factory,
                schema_name="public",
                forbidden_databases=forbidden,
                max_rows_per_table=1000000,
            )
            binding = EnvironmentBinding(
                **observed, forbidden_databases=forbidden, max_rows_per_table=1000000
            )
            write_new(OUT / "reader-binding.json", encoded(binding.model_dump(mode="json")))
        async with factory() as session, session.begin():
            actual = (
                await session.execute(
                    text(
                        "SELECT current_database(), current_user, "
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(actual) != (plan()["database"], plan()["reader_role"], "on"):
                raise ValueError("实际只读身份不符")
            facts = (await session.scalars(select(Fact))).all()
            document = await session.get(Document, receipt["doc_id"])
            if len(facts) != 3 or any(f.source_authority != "statement" for f in facts):
                raise ValueError("实际事实分母或来源不符")
            jobs = (
                await session.execute(
                    text("SELECT status,embed_requested,source_data FROM ingest_jobs")
                )
            ).all()
            embeddings = await session.scalar(text("SELECT count(*) FROM chunk_embeddings"))
            if (
                len(jobs) != 1
                or str(jobs[0][0]) != "succeeded"
                or jobs[0][1]
                or jobs[0][2] is None
                or bytes(jobs[0][2]) != original()
                or embeddings
            ):
                raise ValueError("持久原件、任务或零模型范围不符")
        parser_version = "p2-pdf-monetary-input-6197615-r10-v1"
        scope = AnalysisScope.model_validate(
            {
                "entity_id": receipt["entity_id"],
                "scope": "consolidated",
                "currency": "USD",
                "periods": [{"kind": "duration", "start": "2025-02-01", "end": "2026-01-31"}],
                "documents": [
                    {
                        "doc_id": str(document.doc_id),
                        "file_sha256": document.file_hash,
                        "version": document.version,
                        "source_kind": str(document.source_kind),
                        "original_bytes": document.byte_size,
                        "parser_version": parser_version,
                    }
                ],
            }
        )
        resources = json.loads((BASE / "resource-base.json").read_bytes())
        resources.update(
            profile="p5-r10-input-admission-v1",
            max_documents=1,
            max_facts=3,
            max_original_bytes=len(original()),
            max_text_bytes=4096,
            basis=["本批实际原件/事实数量；源格文本4096字节及快照/报告1MiB边界沿用开发配置"],
        )
        resources = ResourcePolicy.model_validate(resources)
        read = await read_snapshot(
            factory,
            binding=binding,
            analysis=scope,
            parser_version=parser_version,
            decimal_policy=DecimalPolicy(
                precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
            ),
            resources=resources,
        )
        if read.artifact.snapshot.gaps or len(read.artifact.snapshot.facts) != 3:
            raise ValueError("源格/行片/事实资格未全部通过")
        if len(read.originals) != 1 or read.originals[0][1] != original():
            raise ValueError("快照原件未逐字匹配")
        for name, value in {
            "snapshot.json": read.artifact.model_dump(mode="json"),
            "resources.json": resources.model_dump(mode="json"),
        }.items():
            payload = encoded(value)
            if check:
                if (OUT / name).read_bytes() != payload:
                    raise ValueError("只读回查与冻结产物不符")
            else:
                write_new(OUT / name, payload)
        await verify_environment(factory, binding)
    finally:
        await engine.dispose()


async def execute(write, check):
    # Windows asyncio 初始化时创建内部 socketpair，早于任何业务操作。
    # 事件循环建好后再收紧外连，不开放任意回环或代理地址。
    with database_network_only():
        if write:
            await ingest()
        await export(check=check)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--check-db", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    verify_runtime()
    if args.preflight:
        sys.stdout.write(
            encoded({"runtime": "verified", "actor": actor(), "dependencies_only": True}).decode()
        )
        return
    asyncio.run(execute(args.run, args.check_db))
    verify_runtime()
    sys.stdout.write(
        encoded(
            {
                "qualified_facts": 3,
                "snapshots": 1,
                "database_readback": "passed",
                "model_send_attempts": 0,
            }
        ).decode()
    )


if __name__ == "__main__":
    main()
