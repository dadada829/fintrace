"""P7 报告成功链路的真库集成测试（复用 P5 真实输入与八阶段工作流）。

覆盖：P7 创建 → P4/P5 发布 → 报告 read 授权 → 报告正文 → 引用定位 → 数字声明
输入展开；同时验证“报告 read 不推导 run 查看权”。

本测试使用随机 schema，不读写业务 schema；P5 输入来自仓库内已公开夹具。
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from app.db.models.ingest import Block, Document
from app.db.models.jobs import IngestJob, JobStage, JobStatus
from app.gating.reports import set_report_grant
from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
from app.ingest.models import BlockKind, Extractor, SourceKind
from app.runs import repository as core
from app.runs.worker import RunWorker
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal
from tests.test_p5_business import inputs
from tests.test_p5_workflow_integration import context as context

pytestmark = pytest.mark.integration

TOKEN_B = "p7-report-reader-token-0123456789abcdef"
TOKEN_C = "p7-no-report-token-0123456789abcdef"


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("path", ["/api/v1/p7/runs", "/api/v1/runs"])
async def test_creation_owner_and_idempotency_are_isolated(context, tmp_path, path) -> None:
    async with context.factory() as session:
        await session.execute(text(AUDIT_EXTENSION_DDL))
        for statement in AUDIT_DDL:
            await session.execute(text(statement))
        await session.commit()
    for token, name in [(P6_TOKEN, "creator-a"), (TOKEN_B, "creator-b")]:
        await seed_principal(
            context.factory,
            token=token,
            principal_id=name,
            permissions=["view", "create_run", "view_run", "operate_run"],
        )
    app = make_p6_app(
        context.factory,
        make_p6_config(
            tmp_path,
            inline_worker=False,
            runs={"workflow_enabled": True, "diligence_enabled": True},
            p7={"enabled": True},
        ),
    )
    body = {
        "kind": "due_diligence",
        "diligence": {"input_sha256": inputs().sha256, "create_request_id": str(uuid.uuid4())},
        "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
    }
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client,
    ):
        ids = []
        for token in [P6_TOKEN, TOKEN_B]:
            response = await client.post(path, json=body, headers=_headers(token))
            assert response.status_code == 202, response.text
            ids.append(response.json()["data"]["run_id"])
            again = await client.post(path, json=body, headers=_headers(token))
            assert again.status_code == 202, again.text
            assert again.json()["data"]["run_id"] == ids[-1]
        assert ids[0] != ids[1]
        for token, own, other in [(P6_TOKEN, ids[0], ids[1]), (TOKEN_B, ids[1], ids[0])]:
            listing = await client.get("/api/v1/p7/runs", headers=_headers(token))
            assert {r["run_id"] for r in listing.json()["data"]["items"]} == {own}
            for suffix in ["", "/cost", "/replay"]:
                response = await client.get(
                    f"/api/v1/p7/runs/{other}{suffix}", headers=_headers(token)
                )
                assert response.status_code == 404, response.text
            response = await client.post(f"/api/v1/p7/runs/{other}/cancel", headers=_headers(token))
            assert response.status_code == 404, response.text
            response = await client.post(f"/api/v1/p7/runs/{own}/cancel", headers=_headers(token))
            assert response.status_code == 202, response.text


async def test_p7_report_citation_and_claim_success_chain(context, tmp_path) -> None:
    await seed_principal(
        context.factory,
        token=P6_TOKEN,
        principal_id="principal-owner",
        permissions=[
            "view",
            "view_run",
            "operate_run",
            "view_report_content",
            "read_source",
            "create_run",
        ],
    )
    await seed_principal(
        context.factory,
        token=TOKEN_B,
        principal_id="principal-reader",
        permissions=["view", "view_report_content"],
    )
    await seed_principal(
        context.factory,
        token=TOKEN_C,
        principal_id="principal-no-report",
        permissions=["view"],
    )
    config = make_p6_config(
        tmp_path,
        inline_worker=False,
        runs={"workflow_enabled": True, "diligence_enabled": True},
        p7={"enabled": True},
    )
    # local_probe 只按 ORM 建表；治理审计函数/触发器需要单独安装。
    async with context.factory() as session:
        await session.execute(text(AUDIT_EXTENSION_DDL))
        for statement in AUDIT_DDL:
            await session.execute(text(statement))
        await session.commit()
    app = make_p6_app(context.factory, config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client,
    ):
        body = {
            "kind": "due_diligence",
            "diligence": {
                "input_sha256": inputs().sha256,
                "create_request_id": str(uuid.uuid4()),
            },
            "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
        }
        response = await client.post("/api/v1/p7/runs", json=body, headers=_headers(P6_TOKEN))
        assert response.status_code == 202, response.text
        run_id = uuid.UUID(response.json()["data"]["run_id"])
        response = await client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text
        response = await client.post("/api/v1/p7/runs", json=body, headers=_headers(P6_TOKEN))
        assert response.status_code == 202, response.text
        assert response.json()["data"]["run_id"] == str(run_id)

        worker = RunWorker(
            context.factory,
            registry=app.state.runs.registry,
            provider_root=str(tmp_path / "provider"),
            workflow_enabled=True,
        )
        claimed = await core.claim_run(
            context.factory,
            run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        assert claimed is not None
        await worker.execute_run(run_id, claimed[0])

        # 发布后但未登记授权：报告 read 必须 404，而不是匿名可读。
        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
        assert response.status_code == 404

        async with context.factory() as session:
            await set_report_grant(
                session,
                source_run_id=run_id,
                principal_id="principal-owner",
                rights=["read"],
                expected_version=0,
                reason="p7 report success chain",
                chain_id="governance",
            )
            await set_report_grant(
                session,
                source_run_id=run_id,
                principal_id="principal-reader",
                rights=["read"],
                expected_version=0,
                reason="p7 report reader-only",
                chain_id="governance",
            )
            await session.commit()

        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text
        document = response.json()["data"]
        report = document["payload"]["report"]
        assert report["status"] in {"completed", "degraded"}
        assert document["source_run_id"] == str(run_id)
        assert document["payload"]["report"]["schema_version"] == "p5-diligence-report-v3"

        citation_id = report["citations"][0]["citation_id"]
        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/citations/{citation_id}",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        citation = response.json()["data"]
        assert citation["citation"]["source"]["raw_text"]
        assert citation["citation_id"] == citation_id

        claim_id = report["claims"][0]["claim_id"]
        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/claims/{claim_id}", headers=_headers(P6_TOKEN)
        )
        assert response.status_code == 200, response.text
        claim = response.json()["data"]["claim"]
        assert claim["claim_id"] == claim_id
        assert claim["source"] is not None or claim["inputs"]

        # 原件字节/块文本：只允许报告引用到的来源，且需要 read_source。
        source = report["citations"][0]["source"]
        doc_id = uuid.UUID(source["doc_id"])
        file_hash = source["file_sha256"]
        sample = Path(__file__).parents[1] / "var/samples/html/aapl-10k.htm"
        try:
            data = await asyncio.to_thread(sample.read_bytes)
        except FileNotFoundError:
            pytest.fail("P7 原件测试需要 backend/var/samples/html/aapl-10k.htm")
        assert hashlib.sha256(data).hexdigest() == file_hash
        async with context.factory() as session:
            session.add(
                Document(
                    doc_id=doc_id,
                    file_hash=file_hash,
                    filename="aapl-10k.htm",
                    byte_size=len(data),
                    source_kind=SourceKind.HTML_FILING,
                    page_count=0,
                    extractor=Extractor.HTML_TABLE,
                )
            )
            session.add(
                IngestJob(
                    job_id=uuid.uuid4(),
                    file_hash=file_hash,
                    doc_id=doc_id,
                    status=JobStatus.SUCCEEDED,
                    stage=JobStage.PARSE,
                    progress={},
                    source_data=data,
                    filename="aapl-10k.htm",
                    event_seq=0,
                )
            )
            await session.flush()
            session.add(
                Block(
                    block_id=uuid.uuid4(),
                    doc_id=doc_id,
                    page_no=None,
                    block_type=BlockKind.PARA,
                    bbox=None,
                    order_index=0,
                    text="Apple Inc. fiscal 2025 source paragraph.",
                    source_anchor="html/body[1]/p[1]",
                )
            )
            await session.commit()

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/file",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        assert response.content == data
        assert response.headers["etag"] == f'"{file_hash}"'

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/file",
            headers={**_headers(P6_TOKEN), "Range": "bytes=0-99"},
        )
        assert response.status_code == 206
        assert response.content == data[:100]
        assert response.headers["content-range"] == f"bytes 0-99/{len(data)}"

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/text",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        text_view = response.json()["data"]
        assert text_view["total_blocks"] == 1
        assert text_view["blocks"][0]["text"].startswith("Apple Inc.")
        assert text_view["blocks"][0]["source_anchor"] == "html/body[1]/p[1]"

        # reader 只有报告权限，没有 read_source。
        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/file",
            headers=_headers(TOKEN_B),
        )
        assert response.status_code == 403

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{uuid.uuid4()}/file",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 404

        # 报告 read 授权不推导 run 查看权（reader 只有 report 权限）。
        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(TOKEN_B))
        assert response.status_code == 200
        response = await client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers(TOKEN_B))
        assert response.status_code == 403

        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(TOKEN_C))
        assert response.status_code == 403

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/citations/{uuid.uuid4()}",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 404
