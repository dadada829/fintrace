"""Lottery已签收后继输入的真实八阶段发布；零供应商调用。"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy import text

from app.db.diligence_guards import GUARD_DDL
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import load_inputs, published_report, register_inputs
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository
from scripts.p5_local_probe import local_probe
from scripts.p5_register_lottery_fy2023_source import helper

BASE = ROOT / "docs/review/2026-10-29-p5-r11-lottery-workflow-evidence"
ADMISSION = ROOT / "docs/review/2026-10-29-p5-r11-lottery-admission-evidence"


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path = BASE / name
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("禁止覆盖冻结工作流回执")
    path.write_bytes(raw)


async def main():
    if (BASE / "result.json").exists():
        raise ValueError("已有成功发布回执，不重复运行")
    value = DiligenceInputs.model_validate_json((ADMISSION / "inputs.json").read_bytes())
    expected = json.loads((ADMISSION / "report.json").read_bytes())
    if analyze_diligence(value).model_dump(mode="json") != expected:
        raise ValueError("离线报告无法从同一输入重放")
    helpers = helper()
    await helpers.freeze_environment(check=True)
    source = value.disclosures[0].source
    # 回查实际切片和原件，而非仅依赖外部JSON收据。
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        options="-c default_transaction_read_only=on",
    ) as conn:
        doc = conn.execute(
            "SELECT file_hash FROM documents WHERE doc_id=%s", (source.doc_id,)
        ).fetchone()
        chunk = conn.execute(
            "SELECT doc_id,text FROM chunks WHERE chunk_id=%s", (source.chunk_id,)
        ).fetchone()
        if doc["file_hash"] != source.file_sha256 or chunk["doc_id"] != source.doc_id:
            raise ValueError("实际原件／切片身份不符")
        if chunk["text"][source.start : source.end] != source.raw_text:
            raise ValueError("实际切片原文与准入输入不一致")
    BASE.mkdir(exist_ok=True)
    async with local_probe() as destination:
        async with destination.factory() as session:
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
            digest = await register_inputs(
                session, value, prepared_by="lottery-independent-review-workflow"
            )
            await session.commit()
        async with destination.factory() as session:
            if await load_inputs(session, digest) != value:
                raise ValueError("提交后回读输入不同")
        registry = ActionRegistry([DiligenceAction()])
        run = await create_diligence(
            destination.factory,
            input_sha256=digest,
            request_id=uuid4(),
            namespace="lottery-fy2023-development",
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": registry_version(registry)},
        )
        worker = RunWorker(
            destination.factory,
            registry=registry,
            workflow_enabled=True,
            provider_root=str(ROOT / "backend/var/p5-lottery-workflow-20261029"),
        )
        claimed = await core.claim_run(
            destination.factory,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        if not claimed:
            raise ValueError("未取得运行所有权")
        await worker.execute_run(run.run_id, claimed[0])
        progress = await repository.load_progress(destination.factory, run.run_id)
        save("progress.json", progress)
        if (await core.get_run(destination.factory, run.run_id)).status.value != "succeeded":
            raise ValueError("工作流未成功，查看progress")
        if len(progress["states"]) != 8 or any(s["status"] != "passed" for s in progress["states"]):
            raise ValueError("八阶段未全部通过")
        async with destination.factory() as session:
            publication = await published_report(session, run.run_id)
            ledger = await session.scalar(text("SELECT count(*) FROM budget_ledger"))
            receipts = await session.scalar(
                text("SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL")
            )
            count = await session.scalar(text("SELECT count(*) FROM diligence_publications"))
        if publication["report"] != expected or (ledger, receipts, count) != (0, 0, 1):
            raise ValueError("实际发布报告或费用／发布次数不符")
        save("publication.json", publication)
        result = {
            "input_sha256": digest,
            "run_id": str(run.run_id),
            "owned_schema": destination.schema,
            "actual_source_readback": True,
            "committed_input_reloaded": True,
            "states_passed": 8,
            "published_report_equals_offline": True,
            "publications": count,
            "budget_ledger": ledger,
            "supplier_receipts": receipts,
            "r11_outcome": "triggered",
            "new_gold": 0,
            "model_calls": 0,
        }
    result["owned_schema_context_exited"] = True
    save("result.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    asyncio.run(main())
