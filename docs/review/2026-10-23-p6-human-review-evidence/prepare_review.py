"""一次性隔离真实报告发布与人工签核准备；不产生任何签核或工具调用。"""

import asyncio
import hashlib
import json
import secrets
import sys
import uuid
from pathlib import Path

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from psycopg import sql
from scripts.p6_unified_acceptance import status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.diligence_guards import GUARD_DDL
from app.db.models import Base
from app.db.models.workflow import PromptTemplate
from app.db.report_guards import REPORT_GUARD_DDL
from app.diligence.action import DiligenceAction
from app.diligence.analysis import DiligenceAnalysis
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import published_report, register_inputs
from app.gating.identity import new_token, upsert_principal
from app.gating.permissions import configure_audit_permissions
from app.gating.reports import set_report_grant, verified_publication
from app.gating.repository import ensure_chain
from app.gating.sql import AUDIT_DDL
from app.mcp.report_store import initialize_store
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository as workflow


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(name, value):
    with (WORK / name).open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


async def main():
    expected_parent = (ROOT / "backend/var").resolve()
    assert WORK.parent.resolve() == expected_parent and WORK.name.startswith(
        "p6-human-review-20261023-"
    )
    assert not (WORK / "private.json").exists()
    old = status(ROOT / "docs/review/2026-10-23-p6-report-qualification-evidence/candidate")
    assert old["status"] == "passed"
    source = ROOT / "docs/review/2026-10-18-p5-development-expansion/r12-admission-v1"
    row = next(
        r
        for r in json.loads((source / "manifest.json").read_text(encoding="utf-8"))["sources"]
        if r["source_id"] == "amzn-2025"
    )
    for name, digest in row["files"].items():
        assert sha((source / "amzn-2025" / name).read_bytes()) == digest
    bundle = DiligenceInputs.model_validate_json((source / "amzn-2025/inputs.json").read_bytes())
    saved = DiligenceAnalysis.model_validate_json((source / "amzn-2025/report.json").read_bytes())
    assert bundle.sha256 == row["input_sha256"] and saved.sha256 == row["report_sha256"]
    assert bundle.attribution is None and bundle.retrieval_manifest_sha256 is None
    suffix = uuid.uuid4().hex
    schema = "p6_review_" + suffix
    roles = {kind: "p6_rv_" + kind + "_" + suffix for kind in ("owner", "web", "anchor")}
    root_url = make_url(EnvSettings().database_url)
    admin = create_engine(
        root_url.render_as_string(hide_password=False).replace("+asyncpg", "+psycopg"),
        hide_parameters=True,
    )
    engine = None
    created = []
    prepared = False
    try:
        with admin.begin() as conn:
            assert (
                conn.scalar(text("SELECT count(*) FROM pg_extension WHERE extname='pgcrypto'")) == 1
            )
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_async_engine(
            root_url,
            connect_args={"server_settings": {"search_path": schema + ",public"}},
            hide_parameters=True,
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with engine.begin() as conn:
            await conn.run_sync(lambda sync: Base.metadata.create_all(sync, checkfirst=False))
            for ddl in (*AUDIT_DDL, *GUARD_DDL, *REPORT_GUARD_DDL):
                await conn.execute(text(ddl))
        token = new_token()
        principal_id = "wyh30-local-report-review"
        async with factory() as session:
            session.add(
                PromptTemplate(
                    template_id=DEFAULT_TEMPLATE_ID,
                    version=1,
                    content=DEFAULT_TEMPLATE,
                    content_sha256=sha(DEFAULT_TEMPLATE.encode()),
                    variables=["task", "subject", "periods", "documents"],
                    active=True,
                )
            )
            await register_inputs(
                session, bundle, prepared_by="codex-prepares; user-financial-review-pending"
            )
            await ensure_chain(session, "governance")
            await upsert_principal(
                session,
                principal_id=principal_id,
                display_name="WYH30 本机报告审阅（待本人决定）",
                token=token,
                permissions=["view_report_content", "sign_report_content"],
            )
            await session.commit()
        registry = ActionRegistry([DiligenceAction()])
        run = await create_diligence(
            factory,
            input_sha256=bundle.sha256,
            request_id=uuid.uuid4(),
            namespace="p6-local-human-review",
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
            execution_config={"action_registry_version": registry_version(registry)},
        )
        worker = RunWorker(
            factory, registry=registry, provider_root=str(WORK / "provider"), workflow_enabled=True
        )
        claimed = await core.claim_run(
            factory,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        assert claimed
        await worker.execute_run(run.run_id, claimed[0])
        final = await core.get_run(factory, run.run_id)
        assert final.status.value == "succeeded"
        progress = await workflow.load_progress(factory, run.run_id)
        assert len(progress["states"]) == 8 and all(
            state["status"] == "passed" for state in progress["states"]
        )
        async with factory() as session:
            publication = await published_report(session, run.run_id)
            assert DiligenceAnalysis.model_validate(publication["report"]).sha256 == saved.sha256
            assert publication["markdown"].encode() == (source / "amzn-2025/report.md").read_bytes()
            report = await verified_publication(session, run.run_id)
            grant = await set_report_grant(
                session,
                source_run_id=run.run_id,
                principal_id=principal_id,
                rights=["read", "signoff"],
                expected_version=0,
                reason="仅准备既有离线报告的本人内容审阅；无导出/外发/生产授权",
                chain_id="governance",
            )
            await session.commit()
            assert grant.version == 1
            counts = {
                name: await session.scalar(text("SELECT count(*) FROM " + name))
                for name in ("report_signoffs", "tool_calls", "approvals", "budget_ledger")
            }
            assert all(value == 0 for value in counts.values())
        password = secrets.token_urlsafe(32)
        with admin.begin() as conn:
            for kind, name in roles.items():
                conn.exec_driver_sql(
                    sql.SQL(
                        "CREATE ROLE {} {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS {}"
                    )
                    .format(
                        sql.Identifier(name),
                        sql.SQL("LOGIN" if kind == "web" else "NOLOGIN"),
                        sql.SQL("PASSWORD {}").format(sql.Literal(password))
                        if kind == "web"
                        else sql.SQL(""),
                    )
                    .as_string()
                )
                created.append(name)
            conn.exec_driver_sql(
                sql.SQL("ALTER ROLE {} SET search_path TO {},public")
                .format(sql.Identifier(roles["web"]), sql.Identifier(schema))
                .as_string()
            )
            conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{roles["web"]}"'))
            conn.execute(
                text(f'GRANT SELECT ON ALL TABLES IN SCHEMA "{schema}" TO "{roles["web"]}"')
            )
            configure_audit_permissions(
                conn,
                schema=schema,
                owner=roles["owner"],
                application=roles["web"],
                anchor=roles["anchor"],
            )
            for table, column in [
                ("governance_principals", "authorization_version"),
                ("report_grants", "version"),
                ("governance_resources", "resource_version"),
            ]:
                conn.execute(
                    text(f'GRANT UPDATE ({column}) ON "{schema}"."{table}" TO "{roles["web"]}"')
                )
            conn.execute(text(f'GRANT INSERT ON "{schema}".report_signoffs TO "{roles["web"]}"'))
            conn.execute(
                text(f'GRANT INSERT ON "{schema}".governance_resources TO "{roles["web"]}"')
            )
            conn.execute(text(f'GRANT UPDATE ON "{schema}".report_authorities TO "{roles["web"]}"'))
        web_url = root_url.set(username=roles["web"], password=password).render_as_string(
            hide_password=False
        )
        profile = {
            "deployment_id": suffix,
            "storage_id": secrets.token_hex(16),
            "database_file": str(WORK / "storage/report.sqlite3"),
            "max_storage_bytes": 2097152,
            "max_receipt_rows": 128,
            "call_timeout_s": 15.0,
        }
        (WORK / "storage").mkdir()
        initialize_store(profile)
        (WORK / "published.json").write_bytes(report.data)
        (WORK / "report.md").write_text(publication["markdown"], encoding="utf-8", newline="\n")
        metadata = {
            "schema": "p6-human-content-review-preparation-v1",
            "status": "awaiting_human_review",
            "scope": "internal_local_archive_with_unassessed_limits",
            "source_id": "amzn-2025",
            "source_inputs_path": (source / "amzn-2025/inputs.json").relative_to(ROOT).as_posix(),
            "input_sha256": bundle.sha256,
            "analysis_sha256": saved.sha256,
            "source_run_id": str(run.run_id),
            "artifact_id": str(report.artifact_id),
            "report_key": report.report_key,
            "published_sha256": report.published_sha256,
            "bytes_sha256": report.bytes_sha256,
            "byte_size": len(report.data),
            "report_status": saved.status,
            "rule_outcomes": {
                outcome: sum(str(rule.outcome) == outcome for rule in saved.rules)
                for outcome in ("clear", "triggered", "unassessed")
            },
            "principal_id": principal_id,
            "principal_permissions": ["view_report_content", "sign_report_content"],
            "report_rights": ["read", "signoff"],
            "grant_version": 1,
            "signoff_version": 0,
            "human_decision": None,
            "workflow_states_passed": 8,
            "initial_counts": counts,
            "production_enabled": False,
            "model_calls": 0,
            "engineer_candidate_sha256": old["candidate_sha256"],
            "owned_schema": schema,
            "owned_roles": roles,
        }
        write(
            "private.json",
            {"database_url": web_url, "token": token, "profile": profile, "metadata": metadata},
        )
        write("review-metadata.json", metadata)
        prepared = True
        print(
            json.dumps(
                {
                    key: metadata[key]
                    for key in (
                        "status",
                        "source_id",
                        "source_run_id",
                        "byte_size",
                        "report_status",
                        "rule_outcomes",
                        "signoff_version",
                        "production_enabled",
                    )
                },
                ensure_ascii=False,
            )
        )
    finally:
        if engine:
            await engine.dispose()
        if not prepared:
            with admin.begin() as conn:
                conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
                for name in created:
                    if not conn.scalar(
                        text("SELECT count(*) FROM pg_roles WHERE rolname=:name"), {"name": name}
                    ):
                        continue
                    for catalog in ("pg_class", "pg_proc", "pg_namespace", "pg_database"):
                        owner_column = {
                            "pg_class": "relowner",
                            "pg_proc": "proowner",
                            "pg_namespace": "nspowner",
                            "pg_database": "datdba",
                        }[catalog]
                        assert (
                            conn.scalar(
                                text(
                                    f"SELECT count(*) FROM {catalog} WHERE {owner_column}="
                                    "(SELECT oid FROM pg_roles WHERE rolname=:name)"
                                ),
                                {"name": name},
                            )
                            == 0
                        )
                    conn.execute(text(f'DROP OWNED BY "{name}" RESTRICT'))
                    conn.execute(text(f'DROP ROLE "{name}"'))
        admin.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001 -- 脱敏数据库驱动异常，避免输出连接凭据。
        import traceback

        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "lines": [
                        frame.lineno
                        for frame in traceback.extract_tb(exc.__traceback__)
                        if Path(frame.filename).name == Path(__file__).name
                    ],
                }
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None
