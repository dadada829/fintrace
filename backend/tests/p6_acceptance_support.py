"""P6 具名矩阵/真实进程故障的受控输入；不计作财务 gold。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest_asyncio
from sqlalchemy import select, text

from app.config.models import GovernanceSection, RunsSection
from app.db.diligence_guards import GUARD_DDL
from app.db.models.governance import Approval, ToolCall
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.store import register_inputs
from app.gating.runtime import GovernanceRuntime
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal
from tests.test_p5_business import inputs
from tests.test_p5_evidence import repaired_inputs

TOOLS = (
    "query_facts",
    "get_table_cells",
    "fetch_sec_xbrl",
    "fetch_peer_filing",
    "export_report",
    "import_document",
    "delete_document",
    "purge_run_data",
)
BUDGET = {"tokens": "0", "tool_calls": "8", "replans": "2"}


def tool_input(tool, suffix):
    identities = {
        "query_facts": {"subject": suffix, "period": "2025"},
        "get_table_cells": {"doc_id": suffix, "table_id": "table-1", "cells": ["r1c1"]},
        "fetch_sec_xbrl": {"cik": "0000320193", "concept": "Assets", "period": "2025"},
        "fetch_peer_filing": {"peer": suffix, "form": "10-K", "period": "2025"},
        "export_report": {
            "report_id": suffix,
            "report_sha256": "a" * 64,
            "target": f"exports/{suffix}.pdf",
            "format": "pdf",
        },
        "import_document": {
            "document_ref": suffix,
            "title": "P6 protocol fixture",
            "content_sha256": "b" * 64,
        },
        "delete_document": {"document_id": suffix, "confirm_name": suffix},
        "purge_run_data": {
            "target_run_id": str(uuid.uuid5(uuid.NAMESPACE_URL, suffix)),
            "confirm_run_id": str(uuid.uuid5(uuid.NAMESPACE_URL, suffix)),
        },
    }
    return identities[tool]


def journal(ctx):
    return (
        [json.loads(line) for line in ctx.journal.read_text(encoding="utf-8").splitlines()]
        if ctx.journal.exists()
        else []
    )


def evidence(name, data):
    directory = os.environ.get("P6_ACCEPTANCE_EVIDENCE_DIR")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


async def execute(ctx, run, worker=None, *, natural_wait=False):
    worker = worker or ctx.worker
    claim = None
    async with asyncio.timeout(15 if natural_wait else 2):
        while claim is None:
            claim = await core.claim_run(
                ctx.factory,
                run.run_id,
                worker_instance=worker.instance_id,
                lease_ttl_s=6,
                include_workflows=True,
            )
            if claim is None:
                await asyncio.sleep(0.1)
    await worker.execute_run(run.run_id, claim[0])
    return claim[0]


async def approval_for(ctx, run):
    async with ctx.factory() as session:
        return await session.scalar(select(Approval).where(Approval.run_id == run.run_id))


async def call_for(ctx, run):
    async with ctx.factory() as session:
        return await session.scalar(select(ToolCall).where(ToolCall.run_id == run.run_id))


async def decide(ctx, approval, decision="approve"):
    return await ctx.runtime.decide(
        ctx.principal,
        approval_id=approval.approval_id,
        decision=decision,
        reason="P6 隔离协议验收",
        expected_version=approval.expected_version,
        intent_sha256=approval.intent_sha256,
        decision_request_id=uuid.uuid4(),
        confirm_target=approval.target_scope.get("name") if str(approval.risk) == "L3" else None,
    )


async def create_workflow(ctx, tool, *, repaired=False, suffix=None):
    return await ctx.runtime.create_diligence(
        ctx.principal,
        input_sha256=(ctx.repaired if repaired else ctx.inputs).sha256,
        request_id=uuid.uuid4(),
        budget_limits=BUDGET,
        intents=[
            {
                "after_stage": "rank" if repaired else "facts",
                "tool": tool,
                "input": tool_input(tool, suffix or uuid.uuid4().hex),
            }
        ],
    )


@pytest_asyncio.fixture
async def acceptance(p6_factory, tmp_path, monkeypatch):
    await seed_principal(p6_factory)
    plain, repaired = inputs(), repaired_inputs(polarity="refutes")
    async with p6_factory() as session:
        schema = await session.scalar(text("SELECT current_schema()"))
        for ddl in GUARD_DDL:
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
        for value in (plain, repaired):
            await register_inputs(session, value, prepared_by="p6-protocol-fixture-not-gold")
        await session.commit()
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(tmp_path / "journal.jsonl"))
    runtime = GovernanceRuntime(
        p6_factory,
        GovernanceSection(enabled=True, expiry_scan_enabled=False),
        RunsSection(lease_ttl_s=6, heartbeat_interval_s=1),
    )
    registry = ActionRegistry([DiligenceAction(), runtime.action])
    runtime.bind_action_registry(registry)
    await runtime.start()
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    # API 与实际 worker 共享同一已启动运行时；不启动第二个应用 scanner。
    app.state.governance = runtime
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://fixture",
        headers={"Authorization": f"Bearer {P6_TOKEN}"},
    ) as client:
        try:
            yield SimpleNamespace(
                factory=p6_factory,
                schema=schema,
                runtime=runtime,
                registry=registry,
                worker=RunWorker(
                    p6_factory,
                    registry=registry,
                    provider_root=str(tmp_path / "provider"),
                    workflow_enabled=True,
                ),
                principal=await runtime.principal_for_token(P6_TOKEN),
                journal=tmp_path / "journal.jsonl",
                client=client,
                inputs=plain,
                repaired=repaired,
            )
        finally:
            await runtime.close()
