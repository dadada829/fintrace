"""实际独立 PG 登录的审计权限验证；不以 SET ROLE 冒充连接身份。"""

from __future__ import annotations

import json
import os
import secrets
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import GovernanceSection, RunsSection
from app.config.settings import EnvSettings
from app.db.diligence_guards import GUARD_DDL
from app.db.models import Base
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.store import register_inputs
from app.gating.anchor import init_anchor, publish_once
from app.gating.permissions import configure_audit_permissions
from app.gating.repository import append_audit, ensure_chain
from app.gating.runtime import GovernanceRuntime
from app.gating.sql import AUDIT_DDL
from app.gating.verification import verify_audit_chain
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from tests.p6_acceptance_support import (
    approval_for,
    call_for,
    create_workflow,
    decide,
    execute,
    journal,
)
from tests.p6_support import P6_TOKEN, make_p6_config, seed_principal
from tests.test_p5_business import inputs

pytestmark = pytest.mark.integration


def record(name, **facts):
    directory = os.environ.get("P6_AUDIT_PERMISSIONS_EVIDENCE_DIR")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{name}.json").write_text(
            json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


@pytest.fixture(scope="module")
def isolated():
    suffix = uuid.uuid4().hex
    schema = "p6_acl_" + suffix
    roles = {key: f"p6_{key}_{suffix}" for key in ("owner", "application", "anchor", "outsider")}
    url = make_url(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    admin = create_engine(url)
    engines, urls = {}, {}
    created = []
    try:
        with admin.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            Base.metadata.create_all(connection, checkfirst=False)
            for statement in AUDIT_DDL:
                connection.execute(text(statement))
        for kind, name in roles.items():
            password = secrets.token_urlsafe(32)
            with admin.begin() as connection:
                statement = sql.SQL(
                    "CREATE ROLE {} {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(
                    sql.Identifier(name),
                    sql.SQL("NOLOGIN" if kind == "owner" else "LOGIN"),
                    sql.Literal(password),
                )
                connection.exec_driver_sql(statement.as_string())
            created.append(name)
            if kind != "owner":
                urls[kind] = url.set(username=name, password=password)
                engines[kind] = create_engine(
                    urls[kind], connect_args={"options": f"-c search_path={schema},public"}
                )
        # 反证：仅授予只读权限时，现有 invoker 函数不能追加。
        with admin.begin() as connection:
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            connection.execute(
                text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{roles["application"]}"')
            )
            connection.execute(
                text(f'GRANT SELECT ON ALL TABLES IN SCHEMA "{schema}" TO "{roles["application"]}"')
            )
            connection.execute(text(f"SELECT \"{schema}\".ft_audit_genesis('governance')"))
        with engines["application"].begin() as connection:
            with pytest.raises(DBAPIError) as failure, connection.begin_nested():
                connection.execute(text("SELECT * FROM ft_audit_append('governance','baseline')"))
            assert failure.value.orig.sqlstate == "42501"
            record("baseline-readonly", sqlstate=failure.value.orig.sqlstate, append_allowed=False)
        # 模拟历史遗留列级授权；部署必须一并清除，不能只 REVOKE 表级权限。
        with admin.begin() as connection:
            connection.execute(
                text(
                    f'GRANT UPDATE (anchored_seq) ON "{schema}".audit_heads '
                    f'TO "{roles["application"]}"'
                )
            )
            configure_audit_permissions(
                connection,
                schema=schema,
                **{k: roles[k] for k in ("owner", "application", "anchor")},
            )
            # 未授权登录可解析对象，必须仍被函数 EXECUTE ACL 拒绝。
            connection.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{roles["outsider"]}"'))
        yield {"schema": schema, "roles": roles, "admin": admin, "engines": engines, "urls": urls}
    finally:
        for engine in engines.values():
            engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        for name in reversed(created):
            with admin.begin() as connection:
                # 只清理本夹具新建角色在本数据库的授权，不作用于既有角色。
                connection.execute(text(f'DROP OWNED BY "{name}"'))
                connection.execute(text(f'DROP ROLE "{name}"'))
        admin.dispose()


ATTACKS = [
    ("application", "insert-log", "INSERT INTO audit_logs SELECT * FROM audit_logs LIMIT 0"),
    ("application", "update-log", "UPDATE audit_logs SET payload='{}'::jsonb"),
    ("application", "delete-log", "DELETE FROM audit_logs"),
    ("application", "truncate-log", "TRUNCATE audit_logs"),
    ("application", "head", "UPDATE audit_heads SET seq=seq+1,hash=repeat('a',64)"),
    ("application", "anchor", "UPDATE audit_heads SET anchored_seq=seq,anchored_hash=hash"),
    ("application", "signature", "UPDATE audit_anchor_jobs SET receipt='{}'::jsonb"),
    (
        "application",
        "insert-signed",
        "INSERT INTO audit_anchor_jobs(chain_id,seq,head_hash,idempotency_key,status,receipt) "
        "VALUES ('governance',0,repeat('a',64),'forged','signed','{}')",
    ),
    ("application", "delete-job", "DELETE FROM audit_anchor_jobs"),
    ("application", "disable-trigger", "ALTER TABLE audit_logs DISABLE TRIGGER ALL"),
    (
        "application",
        "replace-function",
        "CREATE OR REPLACE FUNCTION ft_audit_logs_guard() RETURNS trigger "
        "LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$",
    ),
    ("application", "create-table", "CREATE TABLE evil(value text)"),
    ("anchor", "append", "SELECT * FROM ft_audit_append('governance','forged')"),
    ("anchor", "genesis", "SELECT ft_audit_genesis('forged')"),
    ("anchor", "update-log", "UPDATE audit_logs SET hash=repeat('a',64)"),
    ("anchor", "head", "UPDATE audit_heads SET seq=seq+1,hash=repeat('a',64)"),
    ("anchor", "delete-job", "DELETE FROM audit_anchor_jobs"),
    ("anchor", "create-table", "CREATE TABLE evil(value text)"),
    ("outsider", "append", "SELECT * FROM {schema}.ft_audit_append('governance','forged')"),
    ("outsider", "genesis", "SELECT {schema}.ft_audit_genesis('forged')"),
]


@pytest.mark.parametrize("kind,name,statement", ATTACKS, ids=[f"{k}-{n}" for k, n, _ in ATTACKS])
def test_forbidden_mutation_is_denied_even_with_internal_switches(isolated, kind, name, statement):
    with isolated["engines"][kind].begin() as connection:
        identity = connection.execute(text("SELECT current_user,session_user")).one()
        assert identity[0] == identity[1] == isolated["roles"][kind]
        connection.execute(
            text(
                "SELECT set_config('fintrace.audit_internal','on',true), "
                "set_config('fintrace.anchor_internal','on',true)"
            )
        )
        with pytest.raises(DBAPIError) as failure, connection.begin_nested():
            connection.execute(text(statement.replace("{schema}", isolated["schema"])))
        assert failure.value.orig.sqlstate == "42501"
        record(
            f"deny-{kind}-{name}",
            identity=list(identity),
            sqlstate=failure.value.orig.sqlstate,
            audit_internal=True,
            anchor_internal=True,
            denied=True,
        )


async def test_repository_append_anchor_publish_and_verify_with_real_logins(isolated, tmp_path):
    app_url = isolated["urls"]["application"].set(drivername="postgresql+asyncpg")
    engine = create_async_engine(
        app_url, connect_args={"server_settings": {"search_path": f"{isolated['schema']},public"}}
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        async with factory() as session:
            await ensure_chain(session, "governance")
            seq, digest = await append_audit(session, chain_id="governance", event_type="acl-proof")
            await session.commit()
        assert seq == 1
        env = EnvSettings(
            database_url=isolated["urls"]["anchor"]
            .set(
                drivername="postgresql+asyncpg",
                query={"options": f"-c search_path={isolated['schema']},public"},
            )
            .render_as_string(hide_password=False)
        )
        config = ConfigManager(env, file_config=make_p6_config(tmp_path))
        init_anchor(config)
        published = publish_once(config)
        assert published["status"] == "signed" and published["anchored_seq"] == seq
        result = await verify_audit_chain(
            factory,
            chain_id="governance",
            anchor_dir=str(tmp_path / "anchor"),
            public_key_file=str(tmp_path / "anchor" / "public_key.json"),
        )
        assert result["status"] == "complete"
        assert publish_once(config)["status"] == "unchanged"
        async with factory() as session:
            job = (
                await session.execute(
                    text("SELECT status,receipt,signed_at FROM audit_anchor_jobs")
                )
            ).one()
            assert job[0] == "signed" and job[1]["chain_hash"] == digest and job[2] is not None
        record(
            "positive",
            application_login=isolated["roles"]["application"],
            anchor_login=isolated["roles"]["anchor"],
            anchored_seq=seq,
            status=result["status"],
            duplicate_publish="unchanged",
            os_identity_isolation=False,
        )
    finally:
        await engine.dispose()


def test_caller_temp_objects_cannot_hijack_definer_search_path(isolated):
    with isolated["engines"]["application"].connect() as connection:
        transaction = connection.begin()
        connection.execute(text("CREATE TEMP TABLE audit_heads(bait text)"))
        connection.execute(text("CREATE TEMP TABLE audit_logs(bait text)"))
        connection.execute(text("SET LOCAL search_path TO pg_temp,public"))
        result = connection.execute(
            text(
                f'SELECT out_seq FROM "{isolated["schema"]}".'  # noqa: S608 - UUID 自有 schema
                "ft_audit_append('governance','temp-proof')"
            )
        ).scalar_one()
        assert result > 0
        assert connection.scalar(text("SELECT count(*) FROM pg_temp.audit_logs")) == 0
        transaction.rollback()
        record("temp-shadow", append_to_trusted_schema=True, attacker_table_unchanged=True)


@pytest.mark.parametrize("kind", ["application", "anchor", "outsider"])
def test_login_cannot_assume_function_owner(isolated, kind):
    with isolated["engines"][kind].begin() as connection:
        with pytest.raises(DBAPIError) as failure, connection.begin_nested():
            connection.execute(text(f'SET ROLE "{isolated["roles"]["owner"]}"'))
        assert failure.value.orig.sqlstate == "42501"
        record(f"deny-assume-owner-{kind}", denied=True, sqlstate=failure.value.orig.sqlstate)


def test_deployment_is_repeatable_and_locks_function_paths(isolated):
    args = {key: isolated["roles"][key] for key in ("owner", "application", "anchor")}
    with isolated["admin"].begin() as connection:
        configure_audit_permissions(connection, schema=isolated["schema"], **args)
        rows = connection.execute(
            text(
                "SELECT p.proname,p.prosecdef,p.proconfig,r.rolname,r.rolcanlogin, "
                "has_function_privilege(r.rolname,p.oid,'EXECUTE') "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                "JOIN pg_roles r ON r.oid=p.proowner WHERE n.nspname=:schema"
            ),
            {"schema": isolated["schema"]},
        ).all()
        assert len(rows) == 5
        for name, definer, config, owner, can_login, can_execute in rows:
            assert owner == args["owner"] and not can_login
            assert can_execute
            assert definer == (name in ("ft_audit_genesis", "ft_audit_append"))
            assert len(config) == 1 and config[0].endswith(", public, pg_temp")
            assert isolated["schema"] in config[0] and config[0].startswith(
                "search_path=pg_catalog,"
            )
    record("deployment-repeatable", functions=5, fixed_paths=True, owner_can_login=False)


async def test_redeployment_keeps_owner_execution_and_repository_append(isolated):
    engine = create_async_engine(
        isolated["urls"]["application"].set(drivername="postgresql+asyncpg"),
        connect_args={"server_settings": {"search_path": f"{isolated['schema']},public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    args = {key: isolated["roles"][key] for key in ("owner", "application", "anchor")}
    sequences = []
    try:
        for _ in range(3):
            with isolated["admin"].begin() as connection:
                configure_audit_permissions(connection, schema=isolated["schema"], **args)
            async with factory() as session:
                seq, _ = await append_audit(
                    session, chain_id="governance", event_type="redeploy-proof"
                )
                await session.commit()
                denied = await session.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,'audit_logs',"
                        "'INSERT,UPDATE,DELETE,TRUNCATE')"
                    )
                )
                assert not denied
                sequences.append(seq)
        assert sequences == list(range(sequences[0], sequences[0] + 3))
        record("redeploy-append", deployments=3, sequences=sequences, application_table_write=False)
    finally:
        await engine.dispose()


@pytest.mark.parametrize("mode", ["login-owner", "privileged-app", "membership", "schema-owner"])
def test_unsafe_existing_roles_reject_deployment_and_rollback(isolated, mode):
    roles, schema = isolated["roles"], isolated["schema"]
    statements = {
        "login-owner": f'ALTER ROLE "{roles["owner"]}" LOGIN',
        "privileged-app": f'ALTER ROLE "{roles["application"]}" CREATEDB',
        "membership": f'GRANT "{roles["owner"]}" TO "{roles["application"]}"',
        "schema-owner": f'ALTER SCHEMA "{schema}" OWNER TO "{roles["application"]}"',
    }
    with isolated["admin"].begin() as connection, connection.begin_nested() as boundary:
        connection.execute(text(statements[mode]))
        with pytest.raises(ValueError):
            configure_audit_permissions(
                connection,
                schema=schema,
                **{k: roles[k] for k in ("owner", "application", "anchor")},
            )
        boundary.rollback()
    record(f"deploy-reject-{mode}", rejected=True, fixture_role_change_rolled_back=True)


async def test_four_governed_workflows_run_without_audit_table_write_privilege(
    isolated, tmp_path, monkeypatch
):
    import hashlib

    # 业务表权限和 DDL 仍由部署者授予/安装；应用不拿 CREATE 权限。
    schema, app = isolated["schema"], isolated["roles"]["application"]
    with isolated["admin"].begin() as connection:
        connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
        for table in Base.metadata.sorted_tables:
            if table.name not in ("audit_logs", "audit_heads", "audit_anchor_jobs"):
                connection.execute(
                    text(f'GRANT SELECT,INSERT,UPDATE,DELETE ON "{table.name}" TO "{app}"')
                )
        connection.execute(
            text(f'GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA "{schema}" TO "{app}"')
        )
        for ddl in GUARD_DDL:
            connection.execute(text(ddl))
    engine = create_async_engine(
        isolated["urls"]["application"].set(drivername="postgresql+asyncpg"),
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(tmp_path / "journal.jsonl"))
    monkeypatch.setenv("P6_FAKE_NO_IDEMPOTENCY", "1")
    runtime = GovernanceRuntime(
        factory,
        GovernanceSection(enabled=True, expiry_scan_enabled=False),
        RunsSection(lease_ttl_s=6, heartbeat_interval_s=1),
    )
    try:
        await seed_principal(factory)
        value = inputs()
        async with factory() as session:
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
            await register_inputs(session, value, prepared_by="p6-acl-fixture-not-gold")
            await session.commit()
        registry = ActionRegistry([DiligenceAction(), runtime.action])
        runtime.bind_action_registry(registry)
        await runtime.start()
        ctx = SimpleNamespace(
            factory=factory,
            inputs=value,
            runtime=runtime,
            principal=await runtime.principal_for_token(P6_TOKEN),
            journal=tmp_path / "journal.jsonl",
            worker=RunWorker(
                factory,
                registry=registry,
                provider_root=str(tmp_path / "provider"),
                workflow_enabled=True,
            ),
        )
        for tool in ("export_report", "import_document", "delete_document", "purge_run_data"):
            run = await create_workflow(ctx, tool)
            await execute(ctx, run)
            approval = await approval_for(ctx, run)
            assert approval is not None
            await decide(ctx, approval)
            await execute(ctx, run)
            final = await core.get_run(factory, run.run_id)
            async with factory() as session:
                diagnostics = (
                    await session.execute(
                        text(
                            "SELECT logical_step_id,status,error FROM run_steps WHERE run_id=:run"
                        ),
                        {"run": run.run_id},
                    )
                ).all()
            assert final.status.value == "succeeded", repr(diagnostics)
            call = await call_for(ctx, run)
            assert call.status.value == "succeeded"
            assert len([r for r in journal(ctx) if r["call_id"] == str(call.call_id)]) == 1
            record(
                f"workflow-{tool}",
                application_login=app,
                status="succeeded",
                business_sends=1,
                run_id=str(run.run_id),
                call_id=str(call.call_id),
                cost_cny="0",
            )
    finally:
        await runtime.close()
        await engine.dispose()
