"""SAP两冻结版本的真实八阶段发布；零供应商调用。"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.diligence_guards import GUARD_DDL
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.snapshot import read_snapshot
from app.diligence.store import load_inputs, published_report, register_inputs
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.isolation import EnvironmentBinding
from app.runs.worker import RunWorker
from app.workflow import repository
from scripts.p5_local_probe import local_probe
from scripts.p5_register_lottery_fy2023_source import helper

BASE = ROOT / "docs/review/2026-10-29-p5-subtotal-workflow-evidence"
ADMISSION = ROOT / "docs/review/2026-10-29-p5-subtotal-admission-evidence"


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("禁止覆盖冻结工作流回执")
    path.write_bytes(raw)


async def verify(key):
    out = BASE / key
    out.mkdir(parents=True, exist_ok=True)
    if (out / "result.json").exists():
        raise ValueError("已有成功发布回执，不重复运行")
    value = DiligenceInputs.model_validate_json((ADMISSION / key / "inputs.json").read_bytes())
    expected = json.loads((ADMISSION / key / "report.json").read_bytes())
    if analyze_diligence(value).model_dump(mode="json") != expected:
        raise ValueError("离线报告无法从同一输入重放")
    runtime = ROOT / "docs/review/2026-10-29-p5-subtotal-runtime-evidence" / key
    helpers = helper()
    helpers.OUT = runtime / "auditable-source"
    helpers.PRIVATE = ROOT / ("backend/var/p5-sap-subtotals-20261029/" + key)
    await helpers.freeze_environment(check=True)
    binding = EnvironmentBinding.model_validate_json(
        (helpers.OUT / "reader-binding.json").read_bytes()
    )
    engine = create_async_engine(
        helpers.reader_url(),
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    try:
        checked = await read_snapshot(
            async_sessionmaker(engine),
            binding=binding,
            analysis=value.target.snapshot.analysis,
            parser_version=value.target.snapshot.analysis.documents[0].parser_version,
            decimal_policy=value.target.snapshot.decimal_policy,
            resources=value.resources,
        )
        if checked.artifact != value.target:
            raise ValueError("实际来源快照与已签收输入不一致")
    finally:
        await engine.dispose()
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
                session, value, prepared_by="sap-subtotal-independent-review-workflow"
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
            namespace="sap-subtotal-development-" + key,
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": registry_version(registry)},
        )
        worker = RunWorker(
            destination.factory,
            registry=registry,
            workflow_enabled=True,
            provider_root=str(ROOT / "backend/var/p5-sap-subtotal-workflow-20261029"),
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
        save(out / "progress.json", progress)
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
        save(out / "publication.json", publication)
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
            "subtotal_outcomes": [
                r["outcome"] for r in expected["rules"] if r["code"] in ("R02", "R03")
            ],
            "source_validation": len(expected["source_validation"]),
            "new_gold": 0,
            "model_calls": 0,
        }
    result["owned_schema_context_exited"] = True
    save(out / "result.json", result)
    notes = (ADMISSION / key / "review-notes.md").read_bytes()
    (out / "review-notes.md").write_bytes(notes)
    print(json.dumps(result))
    return result


async def main():
    results = [await verify(key) for key in ("sap-2025", "sap-2024")]
    outcomes = [o for r in results for o in r["subtotal_outcomes"]]
    if outcomes.count("clear") != 7 or outcomes.count("triggered") != 1:
        raise ValueError("发布候选的八视图结果不符")
    save(
        BASE / "summary.json",
        {
            "runs": results,
            "states_passed": sum(r["states_passed"] for r in results),
            "clear": 7,
            "triggered": 1,
            "new_gold": 0,
            "model_calls": 0,
        },
    )


if __name__ == "__main__":
    asyncio.run(main())
