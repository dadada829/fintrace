"""双真实签收输入的来源断开后八State发布验证；仅随机自有schema。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text

from app.db.diligence_guards import GUARD_DDL
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import compare_peers
from app.diligence.store import artifact, checked, load_inputs, published_report
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.worker import RunWorker
from app.workflow import repository
from scripts.p5_register_publication_candidate import run

BASE = ROOT / "docs/review/2026-10-29-p5-r10-signed-profile-workflow-evidence"
SOURCE = ROOT / "docs/review/2026-10-29-p5-r10-okta-profile-admission-evidence"
INPUT_SHA = "008027f2a1ec5442471d649db6c1786c61e4b3da18bd40fd4511a745f74479e7"


def save(name, value):
    path = BASE / name
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("不得覆盖已冻结工作流证据：" + name)
    path.write_bytes(raw)


async def publish(destination, value):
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
        await session.commit()
    registry = ActionRegistry([DiligenceAction()])
    created = await create_diligence(
        destination.factory,
        input_sha256=value.sha256,
        request_id=uuid4(),
        namespace="signed-profile-development-verification",
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
        execution_config={"action_registry_version": registry_version(registry)},
    )
    worker = RunWorker(
        destination.factory,
        registry=registry,
        provider_root=str(ROOT / "backend/var/p5-signed-profile-workflow-20261029"),
        workflow_enabled=True,
    )
    claimed = await core.claim_run(
        destination.factory,
        created.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    if not claimed:
        raise ValueError("未取得真实执行所有权")
    await worker.execute_run(created.run_id, claimed[0])
    final = await core.get_run(destination.factory, created.run_id)
    progress = await repository.load_progress(destination.factory, created.run_id)
    save("progress.json", progress)
    if final.status.value != "succeeded":
        raise ValueError("工作流未完成，查看独立progress证据")
    if len(progress["states"]) != 8 or any(s["status"] != "passed" for s in progress["states"]):
        raise ValueError("八个实际State未全部通过")
    async with destination.factory() as session:
        restored = await load_inputs(session, value.sha256)
        publication = await published_report(session, created.run_id)
        peers = checked(await artifact(session, created.run_id, "peers/0"))
        counts = {
            name: await session.scalar(text(query))
            for name, query in {
                "budget_ledger": "SELECT count(*) FROM budget_ledger",
                "supplier_receipts": "SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL",
                "publications": "SELECT count(*) FROM diligence_publications",
                "bindings": "SELECT count(*) FROM diligence_bindings",
            }.items()
        }
    expected = compare_peers(restored, restored.target.snapshot.analysis.periods[0])
    if restored != value or peers["comparisons"] != [expected.model_dump(mode="json")]:
        raise ValueError("持久化输入或同业阶段与冻结输入不同")
    report = publication["report"]
    if report != analyze_diligence(restored).model_dump(mode="json"):
        raise ValueError("实际发布报告与同一输入的离线报告不同")
    if counts != {"budget_ledger": 0, "supplier_receipts": 0, "publications": 1, "bindings": 1}:
        raise ValueError("费用或发布计数不符合零调用单发布约束")
    if len(expected.values) != 1 or expected.reason != "policy_unconfigured":
        raise ValueError("不得丢失真实同业值或补入统计政策")
    if len(report["source_validation"]) != 12 or report["status"] != "degraded":
        raise ValueError("不得隐藏来源状态或未评估项")
    save("published-report.json", publication)
    save("persisted-peers.json", peers)
    save(
        "workflow-result.json",
        {
            "input_sha256": value.sha256,
            "run_id": str(created.run_id),
            "owned_schema": destination.schema,
            "states_passed": len(progress["states"]),
            "source_connections_disposed_before_workflow": True,
            "offline_report_equal": True,
            "native_peer_values": len(expected.values),
            "native_peer_exclusions": len(expected.exclusions),
            "statistics_reason": expected.reason,
            "runtime_profile_gaps": len(value.profile_gaps()),
            "complete_profiles_reviewed": 2,
            "report_status": report["status"],
            "source_validation": len(report["source_validation"]),
            **counts,
            "new_gold": 0,
            "model_calls": 0,
        },
    )


async def main():
    if (BASE / "workflow-result.json").exists():
        raise ValueError("已有工作流回执，不重复写入")
    value = DiligenceInputs.model_validate_json((SOURCE / "inputs.json").read_bytes())
    if value.sha256 != INPUT_SHA:
        raise ValueError("不得替换真实签收候选")
    profiles = [value.target_profile, *[p.profile for p in value.peers]]
    approved = frozenset(p.receipt.sha256 for p in profiles if p.receipt is not None)
    if len(approved) != 2:
        raise ValueError("应保留两份真实签收")
    BASE.mkdir(exist_ok=True)
    for name in ("inputs.json", "evidence-content.json", "summary.json"):
        raw = (SOURCE / name).read_bytes()
        destination = BASE / name
        if destination.exists() and destination.read_bytes() != raw:
            raise ValueError("不得覆盖不同输入")
        destination.write_bytes(raw)
    await run(base=BASE, approved_review_hashes=approved, after_reload=publish)
    print((BASE / "workflow-result.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    asyncio.run(main())
