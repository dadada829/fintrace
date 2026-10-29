"""SAP已签收现金源格快照两版本的真实八阶段发布；零供应商调用。"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.diligence_guards import GUARD_DDL
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.cost_sources import CostSourceContext
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import load_inputs, published_report, register_inputs
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.isolation import EnvironmentBinding
from app.runs.worker import RunWorker
from app.workflow import repository
from scripts.p5_local_probe import local_probe
from scripts.p5_register_lottery_fy2023_source import helper

BASE = ROOT / "docs/review/2026-10-29-p5-sap-qualified-cost-workflow-evidence"
PREVIOUS = ROOT / "docs/review/2026-10-29-p5-sap-reviewed-cash-admission-evidence"
PREP = ROOT / "docs/review/2026-10-29-p5-r04-cost-presentation-preparation-evidence"
RUNTIME = ROOT / "docs/review/2026-10-29-p5-sap-r01-runtime-evidence"


def prepare(key):
    data = json.loads((PREVIOUS / key / "inputs.json").read_bytes())
    prepared = json.loads((PREP / (key + ".json")).read_bytes())
    snapshot = data["target"]["snapshot"]
    snapshot["facts"].extend(prepared["facts"])
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    data["r04_cost_presentations"] = prepared["cost_presentations"]
    data["policy"]["r04_cost_basis"] = "qualified_negative_expense_v1"
    data["policy"]["revenue_metric"] = "total_revenue"
    from app.diligence.inputs import R04CostPresentation

    data["policy"]["qualification_hashes"].extend(
        R04CostPresentation.model_validate(r).receipt.sha256 for r in prepared["cost_presentations"]
    )
    data["resources"]["profile"] = "sap-qualified-cost-source-cell-snapshot"
    data["resources"]["max_facts"] = len(frozen.facts)
    data["resources"]["max_text_bytes"] = sum(
        len(f.source.raw_text.encode()) for f in frozen.facts
    ) + sum(len(c["source"]["raw_text"].encode()) for c in data["cash_compositions"])
    data["resources"]["basis"] = [
        "原件字节不变；33快照事实含6原生、18已签收现金及9已签收损益原格。",
        "仅开发源格快照；L1实际other、原库L3六事实及no_data保持，不写L3。",
        "沿用1MiB存储和报告上限；仅R04计算派生正成本。",
    ]
    return DiligenceInputs.model_validate(data)


@asynccontextmanager
async def source_context(key):
    runtime = RUNTIME / key
    registration = json.loads((runtime / "ingestion.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json((runtime / "reader-binding.json").read_bytes())
    helpers = helper()
    helpers.PRIVATE = ROOT / "backend/var/p5-sap-r01-20261029" / key
    engine = create_async_engine(
        helpers.reader_url(),
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    evidence = {}
    review = (
        ROOT / "docs/review/2026-10-29-p5-sap-cash-equations-evidence/user-decision.json"
    ).read_bytes()
    digest = hashlib.sha256(review).hexdigest()
    evidence[digest] = review
    for packet in json.loads(review)["reviewed_packets"]:
        for filename, field in (
            ("review.md", "review_card_sha256"),
            ("cases.json", "cases_sha256"),
        ):
            evidence[packet[field]] = (ROOT / packet["directory"] / filename).read_bytes()
    try:
        yield CostSourceContext(
            async_sessionmaker(engine),
            binding,
            {UUID(registration["doc_id"]): UUID(registration["job_id"])},
            {UUID(registration["entity_id"]): "1000184"},
            frozenset({digest}),
            evidence,
        )
    finally:
        await engine.dispose()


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
    value = prepare(key)
    report = analyze_diligence(value)
    expected = report.model_dump(mode="json")
    from app.diligence.analysis import render_diligence, verify_diligence

    verify_diligence(report, value)
    save(out / "inputs.json", value.model_dump(mode="json"))
    save(out / "report.json", expected)
    (out / "report.md").write_bytes(render_diligence(report).markdown.encode())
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
            async with source_context(key) as source:
                digest = await register_inputs(
                    session,
                    value,
                    prepared_by="sap-qualified-cost-source-review-workflow",
                    cost_sources=source,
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
            namespace="sap-qualified-cost-development-" + key,
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": registry_version(registry)},
        )
        worker = RunWorker(
            destination.factory,
            registry=registry,
            workflow_enabled=True,
            provider_root=str(ROOT / "backend/var/p5-sap-qualified-cost-workflow-20261029"),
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
            "actual_source_cell_readback": True,
            "source_mode": "reviewed_source_cell_snapshot",
            "source_l3_writes": 0,
            "native_fact_extraction_complete": False,
            "committed_input_reloaded": True,
            "states_passed": 8,
            "published_report_equals_offline": True,
            "publications": count,
            "budget_ledger": ledger,
            "supplier_receipts": receipts,
            "r04_outcomes": [r["outcome"] for r in expected["rules"] if r["code"] in ("R04",)],
            "source_validation": len(expected["source_validation"]),
            "new_gold": 0,
            "model_calls": 0,
        }
    result["owned_schema_context_exited"] = True
    save(out / "result.json", result)
    notes = (PREVIOUS / key / "review-notes.md").read_bytes()
    (out / "review-notes.md").write_bytes(notes)
    print(json.dumps(result))
    return result


async def main():
    results = [await verify(key) for key in ("sap-2025", "sap-2024")]
    outcomes = [o for r in results for o in r["r04_outcomes"]]
    if outcomes.count("clear") != 2 or outcomes.count("triggered") != 4:
        raise ValueError("发布候选的六视图结果不符")
    save(
        BASE / "summary.json",
        {
            "runs": results,
            "states_passed": sum(r["states_passed"] for r in results),
            "clear": 2,
            "triggered": 4,
            "new_gold": 0,
            "model_calls": 0,
        },
    )


if __name__ == "__main__":
    asyncio.run(main())
