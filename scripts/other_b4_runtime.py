"""B4：自有 P7 schema 的真实上传、只读快照及零模型报告验收环境。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from scripts.p7_frontend_dev_stack import DEV_ROOT, PRINCIPALS, _load_manifest


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def connections(args, schema):
    resources = json.loads(args.resources.read_bytes())
    plan = json.loads(args.resources.with_name("plan.json").read_bytes())
    writer = make_url(resources["writer_url"])
    maintenance = make_url(EnvSettings().database_url)
    if resources["database"] != plan["database"] or writer.database != plan["database"]:
        raise ValueError("数据库与既有资源登记不符")
    if (maintenance.host, maintenance.port) != (plan["host"], plan["port"]):
        raise ValueError("维护连接与已登记隔离服务器不符")
    if not writer.database.startswith("fintrace_pdf_"):
        raise ValueError("只操作既有隔离 QA 数据库")
    admin = maintenance.set(database=writer.database)
    options = {"connect_args": {"server_settings": {"search_path": f"{schema},public"}}}
    return resources, admin, options


async def setup(args):
    from app.db import models  # noqa: F401
    from app.db.base import Base
    from app.db.diligence_guards import GUARD_DDL
    from app.db.models.workflow import PromptTemplate
    from app.facts.committer import seed_metric_dict
    from app.gating.identity import upsert_principal
    from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
    from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID

    schema = "p7_fe_dev_" + uuid.uuid4().hex
    resources, admin, options = connections(args, schema)
    save(
        args.private / "runtime-plan.json",
        {
            "owned_by": "ADR-0069 B4 publication acceptance",
            "database": resources["database"],
            "schema": schema,
            "production": False,
        },
    )
    sync = create_engine(admin.set(drivername="postgresql+psycopg"), hide_parameters=True)
    with sync.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    sync.dispose()
    engine = create_async_engine(admin, hide_parameters=True, **options)
    token = secrets.token_urlsafe(48)
    try:
        async with engine.begin() as conn:
            await conn.execute(text(AUDIT_EXTENSION_DDL))
            await conn.run_sync(lambda c: Base.metadata.create_all(c, checkfirst=False))
            for statement in (*AUDIT_DDL, *GUARD_DDL):
                await conn.execute(text(statement))
            # 明确记录隔离工程库的 ORM 建表版本，不冒充生产迁移执行。
            await conn.execute(text("CREATE TABLE alembic_version (version_num text PRIMARY KEY)"))
            await conn.execute(text("INSERT INTO alembic_version VALUES ('b4-orm-bootstrap-v1')"))
            role = resources["reader_role"]
            await conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"'))
            await conn.execute(text(f'GRANT SELECT ON ALL TABLES IN SCHEMA "{schema}" TO "{role}"'))
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            session.add(
                PromptTemplate(
                    template_id=DEFAULT_TEMPLATE_ID,
                    version=1,
                    content=DEFAULT_TEMPLATE,
                    content_sha256=hashlib.sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
                    variables=["task", "subject", "periods", "documents"],
                    active=True,
                )
            )
            await seed_metric_dict(session)
            await upsert_principal(
                session,
                principal_id="fe-owner",
                display_name="B4 隔离验收",
                token=token,
                permissions=PRINCIPALS["fe-owner"]["permissions"],
                enabled=True,
            )
            await session.commit()
    finally:
        await engine.dispose()
    manifest = args.private / "manifest.json"
    save(manifest, {"schema": schema, "principals": {"fe-owner": {"token": token}}, "runs": {}})
    (DEV_ROOT / schema).mkdir(parents=True, exist_ok=True)
    print(f"manifest={manifest.resolve()}", flush=True)


def serve(args):
    import uvicorn

    from app.config.loader import load_config_file
    from app.config.manager import ConfigManager
    from app.config.models import GovernanceSection, IngestSection, P7Section, RunsSection
    from app.main import create_app

    manifest = _load_manifest(str(args.private / "manifest.json"))
    _, admin, options = connections(args, manifest["schema"])
    env = EnvSettings(database_url=admin.render_as_string(hide_password=False))
    base = load_config_file(ROOT / "backend/config.yaml")
    anchor = DEV_ROOT / manifest["schema"] / "anchor"
    config = base.model_copy(
        update={
            "governance": GovernanceSection.model_validate(
                {
                    **base.governance.model_dump(),
                    "enabled": True,
                    "audit_anchor_dir": str(anchor),
                    "audit_public_key_file": str(anchor / "public_key.json"),
                }
            ),
            "runs": RunsSection.model_validate(
                {
                    **base.runs.model_dump(),
                    "workflow_enabled": True,
                    "diligence_enabled": True,
                    "inline_worker": True,
                    "fake_provider_dir": str(DEV_ROOT / manifest["schema"] / "provider"),
                }
            ),
            "ingest": IngestSection(
                auto_facts_enabled=True, auto_embed_enabled=False, ocr_enabled=False
            ),
            "p7": P7Section(enabled=True),
        }
    )
    engine = create_async_engine(admin, hide_parameters=True, **options)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    app = create_app(
        env,
        config=ConfigManager(env, file_config=config),
        load_db_overrides=False,
        ingest_session_factory=factory,
        runs_session_factory=factory,
    )
    uvicorn.run(app, host="127.0.0.1", port=args.port)


async def prepare(args):
    import httpx

    from app.db.models.fact_jobs import FactProductionJob
    from app.db.models.ingest import Document
    from app.diligence.contracts import AnalysisScope
    from app.diligence.input_access import set_input_grant
    from app.diligence.inputs import BusinessPolicy, DiligenceInputs
    from app.diligence.protocol import ResourcePolicy
    from app.diligence.snapshot import read_snapshot
    from app.diligence.store import register_inputs
    from app.facts.production import producer_digest
    from app.runs.isolation import EnvironmentBinding, snapshot_environment

    manifest_path = args.private / "manifest.json"
    manifest = _load_manifest(str(manifest_path))
    resources, admin, options = connections(args, manifest["schema"])
    code = producer_digest()
    base = ROOT / "docs/implementation/2026-11-05-other-b4-evidence"
    refs = [
        r
        for r in json.loads((base / "development-b/independent-expected.json").read_bytes())[
            "references"
        ]
        if r["expected_qualified"] and "/pm-" in r["source"]
    ]
    source = ROOT / refs[0]["source"]
    raw = source.read_bytes()
    source_sha256 = hashlib.sha256(raw).hexdigest()
    receipt = args.private / "upload.json"
    if receipt.exists():
        state = json.loads(receipt.read_bytes())
    else:
        async with httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{args.port}", timeout=120
        ) as client:
            response = await client.post("/api/v1/documents", files={"file": (source.name, raw)})
            response.raise_for_status()
            state = response.json()["data"]
            save(receipt, state)
    reader_engine = create_async_engine(resources["reader_url"], hide_parameters=True, **options)
    writer_engine = create_async_engine(admin, hide_parameters=True, **options)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    try:
        async with asyncio.timeout(600):
            while True:
                async with reader() as session:
                    job = await session.scalar(
                        select(FactProductionJob).where(
                            FactProductionJob.source_file_sha256 == source_sha256
                        )
                    )
                if job and job.status in {"succeeded", "failed"}:
                    if job.status != "succeeded":
                        raise ValueError(f"真实事实作业失败：{job.reason}")
                    break
                await asyncio.sleep(0.5)
        frozen = await snapshot_environment(
            reader,
            schema_name=manifest["schema"],
            forbidden_databases=["fintrace", "fintrace_eval"],
            max_rows_per_table=1000000,
        )
        binding = EnvironmentBinding(
            **frozen, forbidden_databases=["fintrace", "fintrace_eval"], max_rows_per_table=1000000
        )
        async with reader() as session:
            doc = await session.get(Document, job.doc_id)
        policy = BusinessPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
        )
        resource_policy = ResourcePolicy(
            profile="b4-real-publication-v1",
            basis=("complete-pm-original",),
            max_documents=1,
            max_peer_documents=0,
            max_facts=4096,
            max_original_bytes=doc.byte_size,
            max_text_bytes=1048576,
            max_snapshot_bytes=33554432,
            max_report_bytes=1048576,
            max_hypotheses=128,
            max_states=32,
            max_actions=128,
            max_repairs=2,
            sql_timeout_ms=60000,
            compute_timeout_ms=300000,
            cancellation_batch=1,
        )
        analysis = AnalysisScope.model_validate(
            {
                "entity_id": job.entity_id,
                "scope": "consolidated",
                "currency": "USD",
                "periods": [
                    {"kind": "duration", "start": s, "end": e}
                    for s, e in sorted({(r["period_start"], r["period_end"]) for r in refs})
                ],
                "documents": [
                    {
                        "doc_id": doc.doc_id,
                        "file_sha256": doc.file_hash,
                        "version": doc.version,
                        "source_kind": str(doc.source_kind),
                        "original_bytes": doc.byte_size,
                        "parser_version": "b4-original-upload-v1",
                    }
                ],
            }
        )
        snapshot = await read_snapshot(
            reader,
            binding=binding,
            analysis=analysis,
            parser_version="b4-original-upload-v1",
            decimal_policy=policy.equations.decimal,
            resources=resource_policy,
        )
        inputs = DiligenceInputs(
            target=snapshot.artifact,
            policy=policy,
            resources=resource_policy,
            cash_payment_summary=True,
        )
        b4 = [
            f
            for f in inputs.target.snapshot.facts
            if f.metric_code in {"cash_dividends_paid", "share_repurchases"}
        ]
        if len(b4) != 6 or sum(f.value == 0 for f in b4) != 2:
            raise ValueError("完整快照缺少真实现金支付或两格标准零值")
        async with async_sessionmaker(writer_engine, expire_on_commit=False)() as session:
            await register_inputs(session, inputs, prepared_by="B4-real-upload-publication")
            await set_input_grant(
                session,
                input_sha256=inputs.sha256,
                principal_id="fe-owner",
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                granted_by="B4-owned-runtime",
            )
            await session.commit()
        save(args.private / "inputs.json", inputs.model_dump(mode="json"))
        manifest["b4_input_sha256"] = inputs.sha256
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if producer_digest() != code:
            raise ValueError("冻结期间候选发生变化")
        save(
            args.evidence / "runtime-input.json",
            {
                "app_sha256": code,
                "schema": manifest["schema"],
                "input_sha256": inputs.sha256,
                "snapshot_sha256": snapshot.artifact.snapshot_sha256,
                "facts": len(inputs.target.snapshot.facts),
                "b4_facts": len(b4),
                "zero_facts": 2,
                "snapshot_gaps": len(inputs.target.snapshot.gaps),
                "ingest_receipt": state,
                "fact_job_id": str(job.job_id),
                "source_sha256": doc.file_hash,
                "model_calls": 0,
                "scope": (
                    "Real HTTP upload, persisted fact production, separately bound read-only "
                    "full snapshot; publication measured separately"
                ),
            },
        )
        print(
            f"input={inputs.sha256} facts={len(inputs.target.snapshot.facts)} B4={len(b4)}",
            flush=True,
        )
    finally:
        await reader_engine.dispose()
        await writer_engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "serve", "prepare"])
    parser.add_argument("--resources", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8024)
    args = parser.parse_args()
    if args.action == "serve":
        serve(args)
    else:
        asyncio.run(setup(args) if args.action == "setup" else prepare(args))


if __name__ == "__main__":
    main()
