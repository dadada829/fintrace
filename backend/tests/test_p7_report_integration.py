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
from sqlalchemy import select, text

from app.db.models.ingest import Block, Document, Table, TableCell
from app.db.models.jobs import IngestJob, JobStage, JobStatus
from app.db.models.report_exports import ReportGrant
from app.db.models.runs import Run
from app.diligence.input_access import set_input_grant
from app.diligence.report_access import ensure_publication_access
from app.gating.reports import set_report_grant
from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
from app.ingest.models import BlockKind, Extractor, SourceKind, StatementKind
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


async def _grant_input(factory, input_sha256: str, *principal_ids: str) -> None:
    async with factory() as session:
        for principal_id in principal_ids:
            await set_input_grant(
                session,
                input_sha256=input_sha256,
                principal_id=principal_id,
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                granted_by="p7-report-integration-test",
            )
        await session.commit()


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
    await _grant_input(context.factory, inputs().sha256, "creator-a", "creator-b")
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
            "sign_report_content",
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
    await _grant_input(context.factory, inputs().sha256, "principal-owner")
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

        # 首次发布事务内自动登记：创建者无需手工授权即可读取本人报告。
        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text

        # 非创建者仍无 read 授权：自动授权不扩大为其他主体。
        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(TOKEN_B))
        assert response.status_code == 404

        response = await client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text
        ref = response.json()["data"]["report"]
        assert ref["state"] == "published"
        assert ref["readable"] is True
        assert ref["read_access"] == "granted"
        assert ref["grant_version"] == 1

        async with context.factory() as session:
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

        # 显式撤权保留授权行；重复发布处理不得恢复。
        async with context.factory() as session:
            await set_report_grant(
                session,
                source_run_id=run_id,
                principal_id="principal-owner",
                rights=[],
                expected_version=1,
                reason="p7 revoke creator read",
                chain_id="governance",
            )
            await session.commit()
        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
        assert response.status_code == 404
        response = await client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers(P6_TOKEN))
        assert response.json()["data"]["report"]["read_access"] == "revoked"
        assert response.json()["data"]["report"]["readable"] is False

        async with context.factory() as session:
            run = await session.get(Run, run_id)
            assert run is not None
            grant = await session.scalar(
                select(ReportGrant).where(
                    ReportGrant.principal_id == "principal-owner",
                    ReportGrant.report_key
                    == f"{run_id}/{response.json()['data']['report']['artifact_id']}",
                )
            )
            assert grant is not None
            # 模拟发布重试/重复处理：已有授权行（含撤权空行）绝不改写。
            again = await ensure_publication_access(
                session,
                run,
                artifact_id=uuid.UUID(grant.report_key.split("/")[1]),
                published_sha256=response.json()["data"]["report"]["published_sha256"],
            )
            assert again is not None and again.rights == []
            await session.commit()

        # 恢复创建者 read，供后续引用/数字/来源展开使用。
        async with context.factory() as session:
            await set_report_grant(
                session,
                source_run_id=run_id,
                principal_id="principal-owner",
                rights=["read"],
                expected_version=2,
                reason="restore creator read for remaining checks",
                chain_id="governance",
            )
            await session.commit()

        response = await client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text
        document = response.json()["data"]

        # 内容签核：显式 grant signoff 后可用，不依赖 report_export 配置。
        async with context.factory() as session:
            await set_report_grant(
                session,
                source_run_id=run_id,
                principal_id="principal-owner",
                rights=["read", "signoff"],
                expected_version=3,
                reason="p7 report signoff grant",
                chain_id="governance",
            )
            await session.commit()
        response = await client.get(f"/api/v1/p7/signoffs/{run_id}", headers=_headers(P6_TOKEN))
        assert response.status_code == 200, response.text
        signoff_state = response.json()["data"]
        assert signoff_state["item"]["can_read"] is True
        assert signoff_state["item"]["can_sign"] is True
        assert signoff_state["history"] == []

        signoff_request_id = str(uuid.uuid4())
        signoff_body = {
            "request_id": signoff_request_id,
            "expected_version": document["version"],
            "published_sha256": document["published_sha256"],
            "bytes_sha256": document["bytes_sha256"],
            "decision": "approve",
            "reason": "P7 F3 report content signoff",
        }
        response = await client.post(
            f"/api/v1/p7/runs/{run_id}/signoff",
            json=signoff_body,
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        first_decision = response.json()["data"]
        assert first_decision["decision"] == "approve"
        assert first_decision["version"] == 1

        # 同一 request id 重放返回同一决定，不追加新版本。
        response = await client.post(
            f"/api/v1/p7/runs/{run_id}/signoff",
            json=signoff_body,
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["decision_id"] == first_decision["decision_id"]

        # 不同 request id 但旧版本 → 版本冲突。
        conflict_body = {**signoff_body, "request_id": str(uuid.uuid4())}
        response = await client.post(
            f"/api/v1/p7/runs/{run_id}/signoff",
            json=conflict_body,
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 409

        withdraw_body = {
            **signoff_body,
            "request_id": str(uuid.uuid4()),
            "expected_version": 1,
            "decision": "withdraw",
            "reason": "P7 F3 withdraw after review",
        }
        response = await client.post(
            f"/api/v1/p7/runs/{run_id}/signoff",
            json=withdraw_body,
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["decision"] == "withdraw"
        response = await client.get(f"/api/v1/p7/signoffs/{run_id}", headers=_headers(P6_TOKEN))
        detail = response.json()["data"]
        assert [item["decision"] for item in detail["history"]] == ["approve", "withdraw"]
        assert detail["item"]["current_decision"] == "withdraw"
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
        table_source = next(
            item["source"]
            for item in report["citations"]
            if item["source"].get("kind") == "table_cell"
        )
        table_citation_no = next(
            index + 1
            for index, item in enumerate(report["citations"])
            if item["source"].get("kind") == "table_cell"
        )
        table_id = uuid.UUID(table_source["table_id"])
        target_cell_id = uuid.UUID(table_source["cell_id"])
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
            session.add(
                Table(
                    table_id=table_id,
                    doc_id=doc_id,
                    page_no=None,
                    ordinal=int(table_source["table_ordinal"]),
                    title="Test filing table",
                    n_rows=int(table_source["row"]) + 1,
                    n_cols=int(table_source["col"]) + 1,
                    header_rows=0,
                    data_col_start=0,
                    data_col_end=int(table_source["col"]) + 1,
                    statement_kind=StatementKind.OTHER,
                    extractor=Extractor.HTML_TABLE,
                    extract_quality={},
                    spans_pages=[],
                    source_pages=None,
                )
            )
            session.add(
                TableCell(
                    cell_id=target_cell_id,
                    table_id=table_id,
                    row_idx=int(table_source["row"]),
                    col_idx=int(table_source["col"]),
                    row_span=1,
                    col_span=1,
                    header_path=table_source.get("header_path") or [],
                    raw_text=table_source["raw_text"],
                    norm_text=table_source.get("raw_text"),
                    value_num=None,
                    value_type="text",
                    is_header=False,
                    bbox=None,
                    page_no=None,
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

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/html?citation={table_citation_no}",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        source_view = response.json()["data"]
        assert source_view["schema_version"] == "p7-source-html-v1"
        assert source_view["renderer_version"] == "p7-safe-json-v1"
        assert source_view["target"]["kind"] == "table_cell"
        assert source_view["target"]["cell_id"] == str(target_cell_id)
        assert source_view["target"]["raw_text"] == table_source["raw_text"]
        assert source_view["table"]["cells"][0]["cell_id"] == str(target_cell_id)
        assert "raw_html" not in source_view

        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/html?citation=9999",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 404

        # reader 只有报告权限，没有 read_source。
        response = await client.get(
            f"/api/v1/p7/runs/{run_id}/sources/{doc_id}/html?citation={table_citation_no}",
            headers=_headers(TOKEN_B),
        )
        assert response.status_code == 403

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
