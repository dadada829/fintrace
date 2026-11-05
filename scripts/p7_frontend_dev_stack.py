"""P7 前端隔离开发环境：自有随机 schema + 真实后端（P7 读取面与 P6 治理开启）。

只在 `p7_fe_dev_<32 hex>` schema 内建表和写入；不读写业务 schema，也不改 config.yaml。
运行与报告由真实 API → P4/P5 八阶段工作流产生（零模型预算，不调用供应商），不是模拟数据。

子命令：
    setup                  建 schema/表/审计与守卫 DDL、登记 P5 公开输入、写入测试主体
    serve --manifest M     在该 schema 上启动后端（127.0.0.1:8000，内联 worker）
    seed-runs --manifest M 经真实 HTTP API 创建尽调并等待终态；另建一条立即取消的 run
                           （用于“尚未发布”路径，结果以实际终态为准）
    grant-reports --manifest M  经受信任服务 `set_report_grant` 为 fe-owner 登记本人报告 read
                           （与 scripts/p6_report_authorize.py 同一入口；不启用 report_export）
    teardown --manifest M  删除该 schema

manifest 与主体令牌写在 backend/var/p7-frontend-dev/<schema>/（已被 .gitignore 忽略），
令牌不打印到终端或日志。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import secrets
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.loader import load_config_file
from app.config.settings import EnvSettings

SCHEMA_RE = re.compile(r"p7_fe_dev_[0-9a-f]{32}")
DEV_ROOT = BACKEND / "var" / "p7-frontend-dev"

#: 测试主体：覆盖“本人可见 / 他人可见 / 全量查看 / 缺全局能力 / 已禁用”五种授权形态；
#: fe-reader 有报告阅读全局能力但无任何报告 read 授权（F1a 无授权路径）。
PRINCIPALS: dict[str, dict[str, Any]] = {
    "fe-owner": {
        "permissions": [
            "view",
            "view_run",
            "operate_run",
            "create_run",
            "view_report_content",
            "read_source",
            # F3 隔离验收：审批决定与报告内容签核；不新增真实外发/导出能力。
            "submit_intent",
            "decide_approval",
            "sign_report_content",
        ],
        "enabled": True,
    },
    "fe-peer": {"permissions": ["view", "view_run", "create_run"], "enabled": True},
    "fe-auditor": {
        "permissions": ["view", "view_run", "view_all_runs"],
        "enabled": True,
    },
    "fe-reader": {
        "permissions": ["view", "view_run", "view_all_runs", "view_report_content"],
        "enabled": True,
    },
    "fe-no-run": {"permissions": ["view"], "enabled": True},
    "fe-disabled": {"permissions": ["view", "view_run"], "enabled": False},
}


def _require_owned(schema: str) -> str:
    if not SCHEMA_RE.fullmatch(schema):
        raise SystemExit(f"拒绝操作非本工具自有的 schema：{schema!r}")
    return schema


def _load_manifest(path: str) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    _require_owned(manifest["schema"])
    return manifest


def _engine(schema: str):
    return create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )


SUBJECT_SOURCE = (
    ROOT
    / "docs/review/2026-10-18-p5-foundation/accepted/sources"
    / "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f.bin"
)


def _inputs():
    from app.diligence.contracts import SnapshotArtifact
    from app.diligence.inputs import BusinessPolicy, DiligenceInputs
    from app.diligence.protocol import ResourcePolicy

    return DiligenceInputs(
        target=SnapshotArtifact.model_validate_json(
            (BACKEND / "tests/fixtures/p5/aapl-2025-snapshot-v1.json").read_bytes()
        ),
        policy=BusinessPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
        ),
        resources=ResourcePolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        ),
    )


def _pdf_inputs():
    """从 CRWD 公开 PDF 的损益表页构造三期间输入夹具。

    事实值、bbox 和文本都来自原 PDF 页面；报告仍由真实 P5 analyze_diligence 生成，
    不是手工发布报告。
    """
    import uuid as uuid_module

    import pymupdf

    from app.diligence.contracts import (
        AnalysisPeriod,
        AnalysisScope,
        CellSource,
        FactsSnapshot,
        SnapshotArtifact,
        SnapshotFact,
    )
    from app.diligence.inputs import BusinessPolicy, DiligenceInputs
    from app.diligence.protocol import ResourcePolicy

    base = SnapshotArtifact.model_validate_json(CRWD_SNAPSHOT.read_bytes()).snapshot
    raw = PDF_SOURCE.read_bytes()
    document = base.analysis.documents[0]
    if hashlib.sha256(raw).hexdigest() != document.file_sha256:
        raise SystemExit("CRWD PDF 摘要与快照登记不一致")
    pdf = pymupdf.open(stream=raw, filetype="pdf")
    try:
        page = pdf[84]
        periods = (
            AnalysisPeriod(kind="duration", start="2023-02-01", end="2024-01-31"),
            AnalysisPeriod(kind="duration", start="2024-02-01", end="2025-01-31"),
            AnalysisPeriod(kind="duration", start="2025-02-01", end="2026-01-31"),
        )
        values = {
            "net_sales": ("3,055,555", "3,953,624", "4,812,005"),
            "cost_of_revenue": ("758,929", "990,172", "1,218,929"),
            "gross_profit": ("2,296,626", "2,963,452", "3,593,076"),
        }
        facts = []
        for code, texts in values.items():
            for period, text in zip(periods, texts, strict=True):
                rects = page.search_for(text)
                if not rects:
                    raise SystemExit(f"PDF 页面找不到 {text} 的坐标")
                rect = rects[0]
                numeric = text.replace(",", "")
                facts.append(
                    SnapshotFact(
                        fact_id=uuid_module.uuid5(
                            uuid_module.NAMESPACE_URL, f"p7-f1c:{code}:{period.end}"
                        ),
                        entity_id=base.analysis.entity_id,
                        metric_code=code,
                        scope="consolidated",
                        period=period,
                        unit="thousand",
                        scale=1000,
                        currency="USD",
                        value=numeric,
                        label=code,
                        extractor="rule",
                        confidence="0.9",
                        unit_source="inherited",
                        period_precision="exact",
                        xbrl_agreement="no_data",
                        source_authority="statement",
                        source_format="pdf_text",
                        source=CellSource(
                            kind="table_cell",
                            doc_id=document.doc_id,
                            file_sha256=document.file_sha256,
                            table_id=uuid_module.uuid5(
                                uuid_module.NAMESPACE_URL,
                                "p7-f1c:crwd:income-statement",
                            ),
                            table_ordinal=0,
                            cell_id=uuid_module.uuid5(
                                uuid_module.NAMESPACE_URL,
                                f"p7-f1c:cell:{code}:{period.end}",
                            ),
                            row=0,
                            col=0,
                            chunk_id=uuid_module.uuid5(
                                uuid_module.NAMESPACE_URL,
                                f"p7-f1c:chunk:{code}:{period.end}",
                            ),
                            page=85,
                            bbox=(
                                str(rect.x0),
                                str(rect.y0),
                                str(rect.x1),
                                str(rect.y1),
                            ),
                            raw_text=text,
                            raw_sha256=hashlib.sha256(text.encode()).hexdigest(),
                            header_path=(f"Year Ended {period.end}",),
                            cell_value=numeric,
                        ),
                    )
                )
    finally:
        pdf.close()
    analysis = AnalysisScope(
        entity_id=base.analysis.entity_id,
        scope="consolidated",
        currency="USD",
        periods=periods,
        documents=base.analysis.documents,
    )
    snapshot = FactsSnapshot(
        analysis=analysis,
        environment=base.environment,
        decimal_policy=base.decimal_policy,
        facts=tuple(facts),
        gaps=(),
    )
    artifact = SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256)
    return DiligenceInputs(
        target=artifact,
        policy=BusinessPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
        ),
        resources=ResourcePolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        ),
    )


def _named_inputs(base):
    """在隔离演示中构造“新报告”输入：名称取自冻结申报文件并绑定其摘要。

    这不是修改历史夹具；历史夹具仍按原样登记，用于验证旧报告兼容性。
    """
    from app.diligence.contracts import (
        AnalysisScope,
        FactsSnapshot,
        SnapshotArtifact,
    )
    from app.diligence.inputs import DiligenceInputs
    from app.facts.issuer import source_registrant_name
    from app.ingest.models import SourceKind

    document = base.target.snapshot.analysis.documents[0]
    raw = SUBJECT_SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != document.file_sha256:
        raise SystemExit("展示名来源文件摘要与冻结文档不一致")
    extracted = source_registrant_name(raw, SourceKind(str(document.source_kind)))
    if extracted is None:
        raise SystemExit("展示名来源文件没有唯一注册人名称")
    name, source = extracted

    analysis_data = base.target.snapshot.analysis.model_dump(mode="json")
    analysis_data["subject_name"] = {
        "name": name,
        "source": source,
        "document_sha256": document.file_sha256,
    }
    analysis = AnalysisScope.model_validate(analysis_data)
    snapshot_data = base.target.snapshot.model_dump(mode="json")
    snapshot_data["analysis"] = analysis.model_dump(mode="json")
    snapshot = FactsSnapshot.model_validate(snapshot_data)
    artifact = SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256)
    data = base.model_dump(mode="json")
    data["target"] = artifact.model_dump(mode="json")
    return DiligenceInputs.model_validate(data)


async def _setup() -> None:
    from sqlalchemy import select

    from app.db import models  # noqa: F401
    from app.db.base import Base
    from app.db.diligence_guards import GUARD_DDL
    from app.db.models.ingest import Document
    from app.db.models.jobs import IngestJob, JobStage, JobStatus
    from app.db.models.workflow import PromptTemplate
    from app.diligence.input_access import set_input_grant
    from app.diligence.store import register_inputs
    from app.gating.identity import upsert_principal
    from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
    from app.ingest.models import Extractor, SourceKind
    from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID

    schema = _require_owned("p7_fe_dev_" + uuid.uuid4().hex)
    admin = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    admin.dispose()

    engine = _engine(schema)
    tokens: dict[str, str] = {}
    try:
        async with engine.begin() as connection:
            await connection.execute(text(AUDIT_EXTENSION_DDL))
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
            for statement in AUDIT_DDL:
                await connection.execute(text(statement))
            for statement in GUARD_DDL:
                await connection.execute(text(statement))
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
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
            historical = _inputs()
            named = _named_inputs(historical)
            pdf_input = _pdf_inputs()
            await register_inputs(session, historical, prepared_by="p7-frontend-dev-stack")
            await register_inputs(session, named, prepared_by="p7-frontend-dev-stack-named")
            await register_inputs(session, pdf_input, prepared_by="p7-frontend-dev-stack-pdf")
            pdf_document = pdf_input.target.snapshot.analysis.documents[0]
            pdf_raw = PDF_SOURCE.read_bytes()
            if await session.get(Document, pdf_document.doc_id) is None:
                session.add(
                    Document(
                        doc_id=pdf_document.doc_id,
                        file_hash=pdf_document.file_sha256,
                        filename="crwd-annual-sec.pdf",
                        byte_size=len(pdf_raw),
                        source_kind=SourceKind.NATIVE_PDF,
                        page_count=136,
                        extractor=Extractor.PDF_LINES,
                    )
                )
            if (
                await session.scalar(
                    select(IngestJob.job_id).where(
                        IngestJob.doc_id == pdf_document.doc_id,
                        IngestJob.status == JobStatus.SUCCEEDED,
                        IngestJob.source_data.is_not(None),
                    )
                )
                is None
            ):
                session.add(
                    IngestJob(
                        job_id=uuid.uuid4(),
                        file_hash=pdf_document.file_sha256,
                        doc_id=pdf_document.doc_id,
                        status=JobStatus.SUCCEEDED,
                        stage=JobStage.PARSE,
                        progress={},
                        filename="crwd-annual-sec.pdf",
                        source_data=pdf_raw,
                        event_seq=0,
                    )
                )
            for principal_id, spec in PRINCIPALS.items():
                token = secrets.token_urlsafe(48)
                await upsert_principal(
                    session,
                    principal_id=principal_id,
                    display_name=principal_id,
                    token=token,
                    permissions=spec["permissions"],
                    enabled=spec["enabled"],
                )
                tokens[principal_id] = token
            for input_sha, principal_id in (
                (historical.sha256, "fe-owner"),
                (historical.sha256, "fe-peer"),
                (named.sha256, "fe-owner"),
                (pdf_input.sha256, "fe-owner"),
            ):
                await set_input_grant(
                    session,
                    input_sha256=input_sha,
                    principal_id=principal_id,
                    budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                    granted_by="p7-frontend-dev-stack",
                )
            await session.commit()
    finally:
        await engine.dispose()

    root = DEV_ROOT / schema
    root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": schema,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "input_sha256": historical.sha256,
        "named_input_sha256": named.sha256,
        "pdf_input_sha256": pdf_input.sha256,
        "named_subject": named.target.snapshot.analysis.subject_name.model_dump(mode="json")
        if named.target.snapshot.analysis.subject_name
        else None,
        "principals": {name: {**spec, "token": tokens[name]} for name, spec in PRINCIPALS.items()},
        "runs": {},
        "run_inputs": {},
    }
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"schema={schema}")
    print(f"manifest={path}")
    if manifest["named_subject"]:
        print(f"named subject={manifest['named_subject']['name']}")


def _serve(
    manifest_path: str,
    port: int,
    inline_worker: bool = True,
    engine_version: str | None = None,
) -> None:
    import uvicorn

    from app.config.manager import ConfigManager
    from app.config.models import GovernanceSection, P7Section, RunsSection
    from app.main import create_app

    if engine_version:
        # F2 挂起夹具：模拟“用旧引擎版本进程推进新 run”。不改数据库、不改事件，
        # 由既有 advance() 版本检查真实地把 run 挂起为 engine_version_unavailable。
        import app.workflow.repository as workflow_repository

        workflow_repository.ENGINE_VERSION = engine_version

    manifest = _load_manifest(manifest_path)
    schema = manifest["schema"]
    root = DEV_ROOT / schema
    env = EnvSettings()
    base = load_config_file(BACKEND / "config.yaml")
    governance = base.governance.model_dump()
    governance.update(
        enabled=True,
        audit_anchor_dir=str(root / "anchor"),
        audit_public_key_file=str(root / "anchor" / "public_key.json"),
    )
    runs = base.runs.model_dump()
    runs.update(
        workflow_enabled=True,
        diligence_enabled=True,
        inline_worker=inline_worker,
        fake_provider_dir=str(root / "provider"),
    )
    file_config = base.model_copy(
        update={
            "governance": GovernanceSection.model_validate(governance),
            "runs": RunsSection.model_validate(runs),
            "p7": P7Section(enabled=True),
        }
    )
    engine = _engine(schema)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    app = create_app(
        env,
        config=ConfigManager(env, file_config=file_config),
        load_db_overrides=False,
        ingest_session_factory=factory,
        runs_session_factory=factory,
    )
    print(f"serving schema={schema} on http://127.0.0.1:{port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


def _seed_runs(manifest_path: str, base_url: str, timeout_s: float) -> None:
    import httpx

    manifest = _load_manifest(manifest_path)
    created: dict[str, list[str]] = {}
    inputs_seen: dict[str, str] = manifest.setdefault("run_inputs", {})
    named_input = manifest.get("named_input_sha256")
    pdf_input = manifest.get("pdf_input_sha256")
    if not isinstance(named_input, str):
        raise SystemExit("manifest 缺少命名输入；请重新 setup")
    if not isinstance(pdf_input, str):
        raise SystemExit("manifest 缺少 PDF 输入；请重新 setup")

    def create(owner: str, input_sha256: str, label: str) -> str:
        token = manifest["principals"][owner]["token"]
        body = {
            "kind": "due_diligence",
            "diligence": {
                "input_sha256": input_sha256,
                "create_request_id": str(uuid.uuid4()),
            },
            "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
        }
        response = client.post(
            "/api/v1/p7/runs", json=body, headers={"Authorization": f"Bearer {token}"}
        )
        if response.status_code != 202:
            raise SystemExit(f"{owner} 创建失败：{response.status_code} {response.text[:300]}")
        run_id = response.json()["data"]["run_id"]
        created.setdefault(owner, []).append(run_id)
        inputs_seen[run_id] = label
        print(f"{owner} created {label} run {run_id}")
        return run_id

    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        create("fe-owner", manifest["input_sha256"], "historical")
        create("fe-owner", named_input, "named")
        manifest["pdf_run_id"] = create("fe-owner", pdf_input, "pdf")
        create("fe-peer", manifest["input_sha256"], "historical")

        # 一条创建后立即登记取消的 run：用于“尚未发布”路径。取消只是登记意图，
        # 若 worker 先完成则实际为 succeeded，由下游按快照 report.state 判断，不做假设。
        owner_token = manifest["principals"]["fe-owner"]["token"]
        response = client.post(
            "/api/v1/p7/runs",
            json={
                "kind": "due_diligence",
                "diligence": {
                    "input_sha256": manifest["input_sha256"],
                    "create_request_id": str(uuid.uuid4()),
                },
                "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
            },
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        if response.status_code != 202:
            raise SystemExit(f"取消用 run 创建失败：{response.status_code} {response.text[:300]}")
        cancel_run = response.json()["data"]["run_id"]
        inputs_seen[cancel_run] = "canceled"
        response = client.post(
            f"/api/v1/p7/runs/{cancel_run}/cancel",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        print(f"fe-owner created run {cancel_run} and requested cancel -> {response.status_code}")
        created.setdefault("fe-owner", []).append(cancel_run)

        deadline = time.monotonic() + timeout_s
        auditor = manifest["principals"]["fe-auditor"]["token"]
        pending = {run for runs in created.values() for run in runs}
        while pending and time.monotonic() < deadline:
            for run_id in sorted(pending):
                response = client.get(
                    f"/api/v1/p7/runs/{run_id}",
                    headers={"Authorization": f"Bearer {auditor}"},
                )
                response.raise_for_status()
                status = response.json()["data"]["status"]
                if status in {"succeeded", "failed", "canceled"}:
                    print(f"run {run_id} -> {status}")
                    pending.discard(run_id)
            time.sleep(1.0)
        if pending:
            print(f"未在 {timeout_s}s 内到达终态：{sorted(pending)}")

    for owner, runs in created.items():
        manifest["runs"].setdefault(owner, []).extend(runs)
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


async def _register_html_source(manifest_path: str) -> None:
    """把已发布报告引用的 HTML 表登记到隔离 schema（F1b 真实来源读取）。

    只写随机 schema；表/格 ID 取自冻结报告引用，目标格原文必须与报告一致。
    """
    import uuid as uuid_module

    from sqlalchemy import delete, select

    from app.db.models.diligence import DiligenceArtifact
    from app.db.models.ingest import Document, Table, TableCell
    from app.db.models.jobs import IngestJob, JobStage, JobStatus
    from app.ingest.models import Extractor, SourceKind
    from app.ingest.parser import parse_document
    from app.ingest.store import build_cell_rows, build_table_row

    manifest = _load_manifest(manifest_path)
    run_ids = manifest.get("report_grants", {}).get("fe-owner") or [
        run_id
        for run_id in manifest.get("runs", {}).get("fe-owner", [])
        if manifest.get("run_inputs", {}).get(run_id) == "named"
    ]
    if not run_ids:
        raise SystemExit("manifest 没有已授权报告；先运行 grant-reports 或 seed-runs")
    engine = _engine(manifest["schema"])
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            artifact = (
                await session.execute(
                    select(DiligenceArtifact).where(
                        DiligenceArtifact.run_id == uuid_module.UUID(run_ids[0]),
                        DiligenceArtifact.business_key == "report/0",
                    )
                )
            ).scalar_one()
            report = artifact.payload["report"]
            documents = report["analysis_scope"]["documents"]
            if len(documents) != 1 or documents[0]["source_kind"] != "html_filing":
                print("skip: report source is not a single HTML filing")
                return
            document_ref = documents[0]
            doc_id = uuid_module.UUID(document_ref["doc_id"])
            raw = SUBJECT_SOURCE.read_bytes()
            if hashlib.sha256(raw).hexdigest() != document_ref["file_sha256"]:
                raise SystemExit("来源文件摘要与报告文档不一致")
            parsed = parse_document(raw, filename="aapl-10k.htm")

            targets: dict[str, dict[tuple[int, int], dict[str, Any]]] = {}
            ordinals: dict[str, int] = {}
            for citation in report.get("citations", []):
                source = citation.get("source") or {}
                if source.get("kind") != "table_cell" or source.get("doc_id") != str(doc_id):
                    continue
                table_id = str(source["table_id"])
                ordinals[table_id] = int(source["table_ordinal"])
                targets.setdefault(table_id, {})[(int(source["row"]), int(source["col"]))] = source
            if not targets:
                raise SystemExit("报告没有可登记的 HTML 表格引用")

            old_tables = list(
                (await session.scalars(select(Table.table_id).where(Table.doc_id == doc_id))).all()
            )
            if old_tables:
                await session.execute(delete(Table).where(Table.table_id.in_(old_tables)))
                await session.flush()
            document = await session.get(Document, doc_id)
            if document is None:
                session.add(
                    Document(
                        doc_id=doc_id,
                        file_hash=document_ref["file_sha256"],
                        filename="aapl-10k.htm",
                        byte_size=len(raw),
                        source_kind=SourceKind.HTML_FILING,
                        page_count=0,
                        extractor=Extractor.HTML_TABLE,
                    )
                )
            elif not document.filename:
                document.filename = "aapl-10k.htm"
            existing_job = await session.scalar(
                select(IngestJob.job_id).where(
                    IngestJob.doc_id == doc_id,
                    IngestJob.status == JobStatus.SUCCEEDED,
                    IngestJob.source_data.is_not(None),
                )
            )
            if existing_job is None:
                session.add(
                    IngestJob(
                        job_id=uuid_module.uuid4(),
                        file_hash=document_ref["file_sha256"],
                        doc_id=doc_id,
                        status=JobStatus.SUCCEEDED,
                        stage=JobStage.PARSE,
                        progress={},
                        filename="aapl-10k.htm",
                        source_data=raw,
                        event_seq=0,
                    )
                )

            for table_id_text, expected in sorted(targets.items()):
                ordinal = ordinals[table_id_text]
                table_data = next(
                    (table for table in parsed.tables if table.ordinal == ordinal), None
                )
                if table_data is None:
                    raise SystemExit(f"解析结果缺少报告引用的第 {ordinal} 张表")
                table_id = uuid_module.UUID(table_id_text)
                cells = build_cell_rows(table_data, table_id=table_id)
                for cell in cells:
                    source = expected.get((int(cell["row_idx"]), int(cell["col_idx"])))
                    cell["cell_id"] = (
                        uuid_module.UUID(str(source["cell_id"]))
                        if source is not None
                        else uuid_module.uuid5(
                            uuid_module.NAMESPACE_URL,
                            f"p7-f1b:{doc_id}:{table_id}:{cell['row_idx']}:{cell['col_idx']}",
                        )
                    )
                    if source is not None and (cell["raw_text"] or "") != str(
                        source.get("raw_text") or ""
                    ):
                        raise SystemExit(
                            f"第 {ordinal} 张表 {cell['row_idx']},{cell['col_idx']} "
                            "原文与报告引用不一致"
                        )
                session.add(Table(**build_table_row(table_data, table_id=table_id, doc_id=doc_id)))
                session.add_all(TableCell(**cell) for cell in cells)
                print(
                    f"registered table ordinal={ordinal} cells={len(cells)} targets={len(expected)}"
                )
            await session.commit()
    finally:
        await engine.dispose()


PDF_SOURCE = ROOT / "backend/var/samples/pdf/crwd-annual-sec.pdf"
CRWD_SNAPSHOT = (
    ROOT / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/CRWD/snapshot.json"
)


async def _add_pdf_input(manifest_path: str) -> None:
    """给已有隔离 schema 补 PDF 输入及原件登记，不改动已有 run。"""
    from sqlalchemy import select

    from app.db.models.ingest import Document
    from app.db.models.jobs import IngestJob, JobStage, JobStatus
    from app.diligence.input_access import set_input_grant
    from app.diligence.store import register_inputs
    from app.ingest.models import Extractor, SourceKind

    manifest = _load_manifest(manifest_path)
    engine = _engine(manifest["schema"])
    pdf_input = _pdf_inputs()
    document = pdf_input.target.snapshot.analysis.documents[0]
    raw = PDF_SOURCE.read_bytes()
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await register_inputs(session, pdf_input, prepared_by="p7-frontend-dev-stack-pdf")
            await set_input_grant(
                session,
                input_sha256=pdf_input.sha256,
                principal_id="fe-owner",
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                granted_by="p7-frontend-dev-stack",
            )
            if await session.get(Document, document.doc_id) is None:
                session.add(
                    Document(
                        doc_id=document.doc_id,
                        file_hash=document.file_sha256,
                        filename="crwd-annual-sec.pdf",
                        byte_size=len(raw),
                        source_kind=SourceKind.NATIVE_PDF,
                        page_count=136,
                        extractor=Extractor.PDF_LINES,
                    )
                )
            if (
                await session.scalar(
                    select(IngestJob.job_id).where(
                        IngestJob.doc_id == document.doc_id,
                        IngestJob.status == JobStatus.SUCCEEDED,
                        IngestJob.source_data.is_not(None),
                    )
                )
                is None
            ):
                session.add(
                    IngestJob(
                        job_id=uuid.uuid4(),
                        file_hash=document.file_sha256,
                        doc_id=document.doc_id,
                        status=JobStatus.SUCCEEDED,
                        stage=JobStage.PARSE,
                        progress={},
                        filename="crwd-annual-sec.pdf",
                        source_data=raw,
                        event_seq=0,
                    )
                )
            await session.commit()
    finally:
        await engine.dispose()
    manifest["pdf_input_sha256"] = pdf_input.sha256
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"pdf input={pdf_input.sha256} doc={document.doc_id}")


def _seed_pdf_run(manifest_path: str, base_url: str, timeout_s: float) -> None:
    import httpx

    manifest = _load_manifest(manifest_path)
    input_sha = manifest.get("pdf_input_sha256")
    if not isinstance(input_sha, str):
        raise SystemExit("manifest 缺少 PDF 输入；请先 add-pdf-input")
    token = manifest["principals"]["fe-owner"]["token"]
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        response = client.post(
            "/api/v1/p7/runs",
            json={
                "kind": "due_diligence",
                "diligence": {
                    "input_sha256": input_sha,
                    "create_request_id": str(uuid.uuid4()),
                },
                "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code != 202:
            raise SystemExit(f"PDF run 创建失败：{response.status_code} {response.text[:300]}")
        run_id = response.json()["data"]["run_id"]
        print(f"fe-owner created pdf run {run_id}")
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            response = client.get(
                f"/api/v1/p7/runs/{run_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            status = response.json()["data"]["status"]
            if status in {"succeeded", "failed", "canceled"}:
                print(f"pdf run {run_id} -> {status}")
                break
            time.sleep(1.0)
        else:
            raise SystemExit(f"PDF run 未在 {timeout_s}s 内到达终态")
    manifest.setdefault("runs", {}).setdefault("fe-owner", []).append(run_id)
    manifest.setdefault("run_inputs", {})[run_id] = "pdf"
    manifest["pdf_run_id"] = run_id
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


async def _grant_reports(manifest: dict[str, Any]) -> list[str]:
    """为 fe-owner 本人已发布的 run 登记报告 read；他人/未发布 run 保持未登记。"""
    from sqlalchemy import select

    from app.db.models.diligence import DiligencePublication
    from app.db.models.report_exports import ReportAuthority, ReportGrant
    from app.gating.reports import set_report_grant
    from app.gating.repository import ensure_chain

    chain_id = load_config_file(BACKEND / "config.yaml").governance.audit_chain_id
    engine = _engine(manifest["schema"])
    granted: list[str] = []
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await ensure_chain(session, chain_id)
            for run_id in manifest["runs"].get("fe-owner", []):
                published = await session.scalar(
                    select(DiligencePublication.run_id).where(
                        DiligencePublication.run_id == uuid.UUID(run_id)
                    )
                )
                if published is None:
                    print(f"run {run_id} 未发布，跳过")
                    continue
                report_key = await session.scalar(
                    select(ReportAuthority.report_key).where(
                        ReportAuthority.source_run_id == uuid.UUID(run_id)
                    )
                )
                if (
                    report_key is not None
                    and await session.get(ReportGrant, (report_key, "fe-owner")) is not None
                ):
                    granted.append(run_id)
                    print(f"read already granted on run {run_id} to fe-owner")
                    continue
                await set_report_grant(
                    session,
                    source_run_id=uuid.UUID(run_id),
                    principal_id="fe-owner",
                    rights=["read"],
                    expected_version=0,
                    reason="P7 前端 F1a 隔离开发环境：本人报告阅读",
                    chain_id=chain_id,
                )
                granted.append(run_id)
                print(f"granted read on run {run_id} to fe-owner")
            await session.commit()
    finally:
        await engine.dispose()
    return granted


async def _grant_signoff(manifest: dict[str, Any], run_id: str) -> None:
    """受信任运维显式授予 fe-owner 内容签核；自动创建者授权只给 read。"""
    from sqlalchemy import select

    from app.db.models.report_exports import ReportAuthority, ReportGrant
    from app.gating.reports import set_report_grant
    from app.gating.repository import ensure_chain

    chain_id = load_config_file(BACKEND / "config.yaml").governance.audit_chain_id
    engine = _engine(manifest["schema"])
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await ensure_chain(session, chain_id)
            authority = await session.scalar(
                select(ReportAuthority).where(ReportAuthority.source_run_id == uuid.UUID(run_id))
            )
            if authority is None:
                raise SystemExit(f"run {run_id} 尚未登记报告身份")
            grant = await session.get(ReportGrant, (authority.report_key, "fe-owner"))
            expected = grant.version if grant is not None else 0
            await set_report_grant(
                session,
                source_run_id=uuid.UUID(run_id),
                principal_id="fe-owner",
                rights=["read", "signoff"],
                expected_version=expected,
                reason="P7 F3 隔离开发环境：报告内容签核",
                chain_id=chain_id,
            )
            await session.commit()
            print(f"granted read+signoff on run {run_id} to fe-owner")
    finally:
        await engine.dispose()


def _grant(manifest_path: str) -> None:
    manifest = _load_manifest(manifest_path)
    manifest["report_grants"] = {"fe-owner": asyncio.run(_grant_reports(manifest))}
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _teardown(manifest_path: str) -> None:
    schema = _load_manifest(manifest_path)["schema"]
    admin = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with admin.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout='5s'"))
            connection.execute(text(f'DROP SCHEMA "{_require_owned(schema)}" CASCADE'))
    finally:
        admin.dispose()
    print(f"dropped schema={schema}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup")
    serve = sub.add_parser("serve")
    serve.add_argument("--manifest", required=True)
    serve.add_argument("--port", type=int, default=8000)
    # 仅供 F2 挂起/恢复工程夹具：先以无 worker 模式创建 pending run，再启动常规
    # backend 让真实引擎推进并因版本不匹配挂起。
    serve.add_argument("--no-inline-worker", action="store_true")
    serve.add_argument(
        "--engine-version",
        default=None,
        help="仅夹具：覆盖 workflow 引擎版本常量，模拟旧引擎进程推进新 run",
    )
    seed = sub.add_parser("seed-runs")
    seed.add_argument("--manifest", required=True)
    seed.add_argument("--base-url", default="http://127.0.0.1:8000")
    seed.add_argument("--timeout", type=float, default=180.0)
    grant = sub.add_parser("grant-reports")
    grant.add_argument("--manifest", required=True)
    signoff = sub.add_parser("grant-signoff")
    signoff.add_argument("--manifest", required=True)
    signoff.add_argument("--run-id", required=True)
    source = sub.add_parser("register-html-source")
    source.add_argument("--manifest", required=True)
    pdf = sub.add_parser("add-pdf-input")
    pdf.add_argument("--manifest", required=True)
    pdf_run = sub.add_parser("seed-pdf-run")
    pdf_run.add_argument("--manifest", required=True)
    pdf_run.add_argument("--base-url", default="http://127.0.0.1:8000")
    pdf_run.add_argument("--timeout", type=float, default=180.0)
    teardown = sub.add_parser("teardown")
    teardown.add_argument("--manifest", required=True)
    args = parser.parse_args()

    if args.command == "setup":
        asyncio.run(_setup())
    elif args.command == "serve":
        _serve(
            args.manifest,
            args.port,
            inline_worker=not args.no_inline_worker,
            engine_version=args.engine_version,
        )
    elif args.command == "seed-runs":
        _seed_runs(args.manifest, args.base_url, args.timeout)
    elif args.command == "grant-reports":
        _grant(args.manifest)
    elif args.command == "grant-signoff":
        asyncio.run(_grant_signoff(_load_manifest(args.manifest), args.run_id))
    elif args.command == "register-html-source":
        asyncio.run(_register_html_source(args.manifest))
    elif args.command == "add-pdf-input":
        asyncio.run(_add_pdf_input(args.manifest))
    elif args.command == "seed-pdf-run":
        _seed_pdf_run(args.manifest, args.base_url, args.timeout)
    else:
        _teardown(args.manifest)


if __name__ == "__main__":
    main()
