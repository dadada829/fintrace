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
        ],
        "enabled": True,
    },
    "fe-peer": {"permissions": ["view", "view_run", "create_run"], "enabled": True},
    "fe-auditor": {"permissions": ["view", "view_run", "view_all_runs"], "enabled": True},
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


async def _setup() -> None:
    from app.db import models  # noqa: F401
    from app.db.base import Base
    from app.db.diligence_guards import GUARD_DDL
    from app.db.models.workflow import PromptTemplate
    from app.diligence.store import register_inputs
    from app.gating.identity import upsert_principal
    from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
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
            await register_inputs(session, _inputs(), prepared_by="p7-frontend-dev-stack")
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
            await session.commit()
    finally:
        await engine.dispose()

    root = DEV_ROOT / schema
    root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": schema,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "input_sha256": _inputs().sha256,
        "principals": {name: {**spec, "token": tokens[name]} for name, spec in PRINCIPALS.items()},
        "runs": {},
    }
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"schema={schema}")
    print(f"manifest={path}")


def _serve(manifest_path: str, port: int) -> None:
    import uvicorn

    from app.config.manager import ConfigManager
    from app.config.models import GovernanceSection, P7Section, RunsSection
    from app.main import create_app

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
        inline_worker=True,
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
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        for owner in ("fe-owner", "fe-peer"):
            token = manifest["principals"][owner]["token"]
            body = {
                "kind": "due_diligence",
                "diligence": {
                    "input_sha256": manifest["input_sha256"],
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
            print(f"{owner} created run {run_id}")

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
                    f"/api/v1/p7/runs/{run_id}", headers={"Authorization": f"Bearer {auditor}"}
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


async def _grant_reports(manifest: dict[str, Any]) -> list[str]:
    """为 fe-owner 本人已发布的 run 登记报告 read；他人/未发布 run 保持未登记。"""
    from sqlalchemy import select

    from app.db.models.diligence import DiligencePublication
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
    seed = sub.add_parser("seed-runs")
    seed.add_argument("--manifest", required=True)
    seed.add_argument("--base-url", default="http://127.0.0.1:8000")
    seed.add_argument("--timeout", type=float, default=180.0)
    grant = sub.add_parser("grant-reports")
    grant.add_argument("--manifest", required=True)
    teardown = sub.add_parser("teardown")
    teardown.add_argument("--manifest", required=True)
    args = parser.parse_args()

    if args.command == "setup":
        asyncio.run(_setup())
    elif args.command == "serve":
        _serve(args.manifest, args.port)
    elif args.command == "seed-runs":
        _seed_runs(args.manifest, args.base_url, args.timeout)
    elif args.command == "grant-reports":
        _grant(args.manifest)
    else:
        _teardown(args.manifest)


if __name__ == "__main__":
    main()
