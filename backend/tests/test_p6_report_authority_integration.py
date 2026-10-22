"""真实 P5 发布、报告授权和不可变内容签核；仅写 p6_factory 的随机 schema。"""

import asyncio
import hashlib
import uuid
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.db.diligence_guards import GUARD_DDL
from app.db.models.report_exports import ReportAuthority, ReportGrant, ReportSignoff
from app.db.models.workflow import PromptTemplate
from app.db.report_guards import REPORT_GUARD_DDL
from app.diligence.store import register_inputs
from app.errors import NotFoundError, RunStateConflictError
from app.gating.reports import (
    decide_signoff,
    read_authorized,
    set_report_grant,
    verified_publication,
)
from app.gating.repository import ensure_chain
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from tests.p6_support import P6_PERMISSIONS, P6_TOKEN, make_p6_app, make_p6_config, seed_principal
from tests.test_p5_business import inputs
from tests.test_p5_workflow_integration import create

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def report_context(p6_factory, tmp_path):
    principal = await seed_principal(
        p6_factory, permissions=[*P6_PERMISSIONS, "view_report_content", "sign_report_content"]
    )
    async with p6_factory() as session:
        for ddl in (*GUARD_DDL, *REPORT_GUARD_DDL):
            await session.execute(text(ddl))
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
        await register_inputs(session, inputs(), prepared_by="p6-real-report-contract")
        await ensure_chain(session, "governance")
        await session.commit()
    ctx = SimpleNamespace(factory=p6_factory, principal=principal)
    run, worker, token = await create(ctx, tmp_path)
    await worker.execute_run(run.run_id, token)
    ctx.run = run
    async with p6_factory() as session:
        ctx.report = await verified_publication(session, run.run_id)
    return ctx


async def grant(ctx, rights=None, expected_version=0):
    async with ctx.factory() as session:
        row = await set_report_grant(
            session,
            source_run_id=ctx.run.run_id,
            principal_id=ctx.principal.principal_id,
            rights=rights if rights is not None else ["read", "signoff", "export"],
            expected_version=expected_version,
            reason="受控发布流程资格，不认可财务业务结论",
            chain_id="governance",
        )
        await session.commit()
        return row


async def decide(
    ctx, *, request_id=None, expected_version=0, decision="approve", reason="逐字审阅受控报告"
):
    async with ctx.factory() as session:
        row = await decide_signoff(
            session,
            ctx.principal,
            source_run_id=ctx.run.run_id,
            request_id=request_id or uuid.uuid4(),
            expected_version=expected_version,
            published_sha256=ctx.report.published_sha256,
            bytes_sha256=ctx.report.bytes_sha256,
            decision=decision,
            reason=reason,
            chain_id="governance",
        )
        await session.commit()
        return row


async def test_unowned_report_is_not_implicitly_current_user(report_context):
    ctx = report_context
    async with ctx.factory() as session:
        with pytest.raises(NotFoundError):
            await read_authorized(session, ctx.principal, ctx.run.run_id)
        assert await session.scalar(select(func.count()).select_from(ReportGrant)) == 0


async def test_explicit_version_grant_read_and_revoke(report_context):
    ctx = report_context
    await grant(ctx)
    async with ctx.factory() as session:
        value = await read_authorized(session, ctx.principal, ctx.run.run_id)
        assert value.data == ctx.report.data
        assert value.data.startswith(b'{"grounding":')
    await grant(ctx, [], expected_version=1)
    async with ctx.factory() as session:
        with pytest.raises(NotFoundError):
            await read_authorized(session, ctx.principal, ctx.run.run_id)


async def test_cross_principal_cannot_read_or_signoff(report_context):
    ctx = report_context
    await grant(ctx)
    other = await seed_principal(
        ctx.factory,
        principal_id="other-reviewer",
        token="other-fixture-token-0123456789abcdef",
        permissions=[*P6_PERMISSIONS, "view_report_content", "sign_report_content"],
    )
    async with ctx.factory() as session:
        with pytest.raises(NotFoundError):
            await read_authorized(session, other, ctx.run.run_id)
    original = ctx.principal
    ctx.principal = other
    try:
        with pytest.raises(NotFoundError):
            await decide(ctx)
    finally:
        ctx.principal = original


async def test_signoff_idempotency_rejects_changed_reason(report_context):
    ctx = report_context
    await grant(ctx)
    request_id = uuid.uuid4()
    a = await decide(ctx, request_id=request_id)
    b = await decide(ctx, request_id=request_id)
    assert a.decision_id == b.decision_id
    with pytest.raises(RunStateConflictError):
        await decide(ctx, request_id=request_id, reason="替换理由")
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(ReportSignoff)) == 1


async def test_two_signoffs_compete_on_same_state_version(report_context):
    ctx = report_context
    await grant(ctx)
    results = await asyncio.gather(
        decide(ctx), decide(ctx, decision="reject"), return_exceptions=True
    )
    assert sum(isinstance(item, ReportSignoff) for item in results) == 1
    assert sum(isinstance(item, RunStateConflictError) for item in results) == 1
    async with ctx.factory() as session:
        head = await session.get(ReportAuthority, ctx.report.report_key)
        assert head.version == 1


async def test_withdraw_appends_new_decision_and_preserves_old(report_context):
    ctx = report_context
    await grant(ctx)
    a = await decide(ctx)
    b = await decide(ctx, expected_version=1, decision="withdraw")
    assert a.decision == "approve" and b.decision == "withdraw" and b.version == 2
    async with ctx.factory() as session:
        head = await session.get(ReportAuthority, ctx.report.report_key)
        assert head.decision_id == b.decision_id
        assert (await session.get(ReportSignoff, a.decision_id)).decision == "approve"


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE report_signoffs SET decision='approve'",
        "DELETE FROM report_signoffs",
        "UPDATE report_grants SET version=1",
        "DELETE FROM report_grants",
        "UPDATE report_authorities SET version=0",
    ],
)
async def test_database_rejects_mutating_history_or_resetting_versions(report_context, sql):
    ctx = report_context
    await grant(ctx)
    await decide(ctx)
    async with ctx.factory() as session:
        with pytest.raises(DBAPIError):
            await session.execute(text(sql))


async def test_bad_content_hash_cannot_be_signed(report_context):
    ctx = report_context
    await grant(ctx)
    ctx.report = SimpleNamespace(
        published_sha256=ctx.report.published_sha256, bytes_sha256="f" * 64
    )
    with pytest.raises(RunStateConflictError):
        await decide(ctx)


async def test_only_trusted_operator_path_can_withdraw_other_signer(report_context):
    ctx = report_context
    await grant(ctx)
    await decide(ctx)
    operator = await seed_principal(
        ctx.factory,
        principal_id="report-operator",
        token="report-operator-fixture-0123456789abcdef",
        permissions=[*P6_PERMISSIONS, "view_report_content", "sign_report_content"],
    )
    async with ctx.factory() as session:
        await set_report_grant(
            session,
            source_run_id=ctx.run.run_id,
            principal_id=operator.principal_id,
            rights=["read", "signoff"],
            expected_version=0,
            reason="显式运维范围",
            chain_id="governance",
        )
        await session.commit()
    original = ctx.principal
    ctx.principal = operator
    try:
        with pytest.raises(NotFoundError):
            await decide(ctx, expected_version=1, decision="withdraw")
    finally:
        ctx.principal = original
    async with ctx.factory() as session:
        row = await decide_signoff(
            session,
            operator,
            source_run_id=ctx.run.run_id,
            request_id=uuid.uuid4(),
            expected_version=1,
            published_sha256=ctx.report.published_sha256,
            bytes_sha256=ctx.report.bytes_sha256,
            decision="withdraw",
            reason="运维显式撤回",
            chain_id="governance",
            operator_withdraw=True,
        )
        await session.commit()
        assert row.actor_id == operator.principal_id
        assert row.policy_version.endswith("/operator-withdraw")


async def test_report_api_and_legacy_aliases_share_authorization(report_context, tmp_path):
    ctx = report_context
    await grant(ctx)
    other_token = "other-api-fixture-token-0123456789abcdef"
    await seed_principal(
        ctx.factory,
        principal_id="other-api-reviewer",
        token=other_token,
        permissions=[*P6_PERMISSIONS, "view_report_content", "sign_report_content"],
    )
    config = make_p6_config(
        tmp_path,
        inline_worker=False,
        governance={
            "report_export": {
                "deployment_id": "a" * 32,
                "storage_id": "b" * 32,
                "database_file": str(tmp_path / "exports" / "report.sqlite3"),
                "max_storage_bytes": 1048576,
                "max_receipt_rows": 100,
                "call_timeout_s": 15,
            }
        },
    )
    from app.mcp.report_store import initialize_store

    initialize_store(config.governance.report_export.model_dump(mode="json"))
    app = make_p6_app(ctx.factory, config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        page = await client.get("/api/v1/governance/reports/ui")
        assert page.status_code == 200
        assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
        assert "innerHTML" not in page.text and "localStorage" not in page.text
        response = await client.get(f"/api/v1/governance/reports/{ctx.run.run_id}")
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["bytes_sha256"] == ctx.report.bytes_sha256
        submitted = await client.post(
            f"/api/v1/governance/reports/{ctx.run.run_id}/signoffs",
            json={
                "request_id": str(uuid.uuid4()),
                "expected_version": data["version"],
                "published_sha256": data["published_sha256"],
                "bytes_sha256": data["bytes_sha256"],
                "decision": "approve",
                "reason": "从受保护入口审阅完整受控产物",
            },
        )
        assert submitted.status_code == 200, submitted.text
        for route in (
            f"governance/reports/{ctx.run.run_id}",
            f"runs/{ctx.run.run_id}/report",
            f"runs/{ctx.run.run_id}/findings",
        ):
            assert (await client.get("/api/v1/" + route)).status_code == 200
            denied = await client.get(
                "/api/v1/" + route, headers={"Authorization": f"Bearer {other_token}"}
            )
            assert denied.status_code == 404
            assert "markdown" not in denied.text and "尽调报告" not in denied.text
        await grant(ctx, [], expected_version=1)
        assert (await client.get(f"/api/v1/runs/{ctx.run.run_id}/report")).status_code == 404
        # 接入执行端之前也必须关闭假导出，不能把假回执当成真实配置的成功。
        rejected = await client.post(
            "/api/v1/governance/requests",
            json={
                "create_request_id": str(uuid.uuid4()),
                "tool": "export_report",
                "input": {
                    "report_id": "fake",
                    "report_sha256": "a" * 64,
                    "target": "exports/fake.json",
                    "format": "json",
                    "recipients": [],
                },
            },
        )
        assert rejected.status_code == 422
