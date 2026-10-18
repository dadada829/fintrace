"""P4-B 固定 20 次独立进程终止；真实 PG、持久假供应商、60 秒自然 lease。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import select, text

from app.db.models.runs import BudgetLedger, RunEvent
from app.db.models.workflow import PromptTemplate, RunPlanRevision, RunState
from app.db.workflow_guards import GUARD_DDL
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID, DEFAULT_VARIABLES
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.budget import BudgetState, LedgerEntry, parse_limits
from app.runs.digest import event_continuity_ok
from app.runs.fake_provider import FakeProvider, Receipt
from app.workflow.domain import Goal, Plan, WorkflowRequest
from app.workflow.repository import create_workflow, load_progress
from scripts.p4_oq9_acceptance import stop_child
from scripts.p4_oq9_fixture import oq9_fixture

CASES = [
    (point, stage, scenario)
    for point, stage, scenario in (
        ("P4B_group_before_dispatch", None, "pass"),
        ("W3_send_done_before_settle", None, "pass"),
        ("W4_step_succeeded_committed", None, "pass"),
        ("P4B_progress_flushed_before_commit", "goal_lock", "pass"),
        ("P4B_progress_flushed_before_commit", "plan_generation", "pass"),
        ("P4B_progress_flushed_before_commit", "step_merge", "pass"),
        ("P4B_progress_committed", "step_merge", "pass"),
        ("P4B_progress_flushed_before_commit", "plan_replan", "repair"),
        ("P4B_progress_committed", "plan_replan", "repair"),
        ("P4B_progress_committed", "report_generation", "repair"),
    )
    for _ in range(2)
]


async def run_matrix(out: Path) -> None:
    await asyncio.to_thread(out.mkdir, parents=True, exist_ok=False)
    (out / "manifest.json").write_text(
        json.dumps(
            {
                "version": "p4b-crash-v1",
                "cases": CASES,
                "repeat": 2,
                "lease_ttl_s": 60,
                "natural_expiry": True,
                "concurrency": 6,
                "real_paid_calls": 0,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    records = []
    started = time.monotonic()
    async with oq9_fixture() as fixture:
        async with fixture.writer() as session:
            for ddl in GUARD_DDL:
                await session.execute(text(ddl))
            session.add(
                PromptTemplate(
                    template_id=DEFAULT_TEMPLATE_ID,
                    version=1,
                    content=DEFAULT_TEMPLATE,
                    content_sha256=hashlib.sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
                    variables=list(DEFAULT_VARIABLES),
                    active=True,
                )
            )
            await session.commit()
        goal = Goal(
            subject="进程协议夹具",
            periods=("2025",),
            allowed_doc_ids=(fixture.doc_id,),
            parser_version="fixture-v1",
            manifest_sha256=fixture.binding.fingerprint,
        )
        env = {
            **os.environ,
            "FINTRACE_DATABASE_URL": fixture.writer.kw["bind"].url.render_as_string(
                hide_password=False
            ),
            "P4B_WRITE_SCHEMA": fixture.write_schema,
            "P4B_PROVIDER_ROOT": str(out / "provider"),
            "PYTHONPATH": str(ROOT / "backend") + os.pathsep + str(ROOT),
            "PYTHONIOENCODING": "utf-8",
        }
        for name in ("P4_CRASH_POINT", "P4_CRASH_STAGE", "P4_PROBE"):
            env.pop(name, None)

        async def create(scenario):
            return await create_workflow(
                fixture.writer,
                WorkflowRequest(goal=goal, scenario=scenario),
                budget_limits={"tokens": "1000", "tool_calls": "20", "replans": "2"},
                execution_config={
                    "action_registry_version": registry_version(ActionRegistry()),
                    "lease_ttl_s": 60,
                    "heartbeat_interval_s": 20,
                    "max_attempts": 3,
                },
            )

        async def process(run_id, label, case=None):
            pid_file, probe = out / f"{label}.pid", out / f"{label}.probe.jsonl"
            local_env = {**env, "P4B_RUN_ID": str(run_id), "P4B_PID_FILE": str(pid_file)}
            if case:
                local_env.update(P4_CRASH_POINT=case[0], P4_PROBE=str(probe))
                if case[1]:
                    local_env["P4_CRASH_STAGE"] = case[1]
            with (out / f"{label}.log").open("w", encoding="utf-8") as log:
                child = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-u",
                    str(ROOT / "scripts/p4b_crash_driver.py"),
                    env=local_env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                try:
                    code = await asyncio.wait_for(child.wait(), timeout=220)
                finally:
                    await stop_child(child)
            if case:
                fact = (
                    json.loads(probe.read_text(encoding="utf-8").splitlines()[-1])
                    if probe.exists()
                    else None
                )
                if (
                    not code
                    or not fact
                    or fact["point"] != case[0]
                    or fact["run_id"] != str(run_id)
                    or fact["pid"] != int(pid_file.read_text())
                ):
                    raise RuntimeError(f"未命中独立进程终止点：{label}")
            elif code:
                raise RuntimeError(f"恢复进程失败：{label}")
            return {"pid": int(pid_file.read_text()), "exit_code": code}

        async def inspect_run(run_id, scenario):
            run = await core.get_run(fixture.writer, run_id)
            progress = await load_progress(fixture.writer, run_id)
            steps = await core.list_steps(fixture.writer, run_id)
            receipt_path = FakeProvider(out / "provider", run_id=run_id).path
            calls = (
                [
                    Receipt.from_json(json.loads(line))
                    for line in receipt_path.read_text(encoding="utf-8").splitlines()
                ]
                if receipt_path.exists()
                else []
            )
            # FakeProvider 的真实回执逐条读取，不用业务 digest 掩盖重复发送。
            if calls is None:
                raise RuntimeError("回执不可读")
            async with fixture.writer() as session:
                events = list(
                    (await session.scalars(select(RunEvent).where(RunEvent.run_id == run_id))).all()
                )
                revisions = list(
                    (
                        await session.scalars(
                            select(RunPlanRevision)
                            .where(RunPlanRevision.run_id == run_id)
                            .order_by(RunPlanRevision.revision)
                        )
                    ).all()
                )
                states = list(
                    (await session.scalars(select(RunState).where(RunState.run_id == run_id))).all()
                )
                ledger = list(
                    (
                        await session.scalars(
                            select(BudgetLedger)
                            .where(BudgetLedger.run_id == run_id)
                            .order_by(BudgetLedger.entry_id)
                        )
                    ).all()
                )
            replay = BudgetState(limits=parse_limits(run.budget_limits))
            replay.replay(
                [LedgerEntry(row.dimension, row.op, row.amount, row.ref) for row in ledger]
            )
            ledger_matches = replay.snapshot() == run.budget_snapshot
            expected = 4 if scenario == "repair" else 2
            unique = {receipt.request_fingerprint for receipt in calls}
            business = [step for step in steps if step.operation == "fake.noop@1"]
            valid = (
                ledger_matches
                and run.status.value == "succeeded"
                and progress["phase"] == "done"
                and run.goal == goal.model_dump(mode="json")
                and run.goal_sha256 == goal.fingerprint
                and len(calls) == len(unique) == len(business) == expected
                and run.budget_snapshot["tokens"]["spent"] == str(expected * 2)
                and run.budget_snapshot["tool_calls"]["spent"] == str(expected)
                and run.budget_snapshot["replans"]["spent"]
                == ("1" if scenario == "repair" else "0")
                and all(value["reserved"] == "0" for value in run.budget_snapshot.values())
                and all(step.status.value == "succeeded" for step in steps)
                and all(
                    Plan.model_validate(rev.plan).fingerprint == rev.plan_sha256
                    for rev in revisions
                )
                and len(revisions) == (2 if scenario == "repair" else 1)
                and sum(event.type == "parallel_group_joined" for event in events) == len(states)
                and event_continuity_ok(
                    run.event_seq, max(event.event_id for event in events), len(events)
                )
            )
            projection = {
                "schema_version": "fixture-workflow-result-v1",
                "status": run.status.value,
                "goal_sha256": run.goal_sha256,
                "spent": {key: value["spent"] for key, value in run.budget_snapshot.items()},
                "state_results": sorted(
                    (state.kind, state.status, len(state.merged or {})) for state in states
                ),
                "action_results": sorted(
                    (step.result["ok"], step.result["echo"]["actual_tokens"])
                    for step in business
                    if step.result
                ),
            }
            return {
                "passed": valid,
                "run_id": str(run_id),
                "calls": len(calls),
                "ledger_replay_matches": ledger_matches,
                "budget": run.budget_snapshot,
                "result_digest": hashlib.sha256(
                    json.dumps(projection, sort_keys=True).encode()
                ).hexdigest(),
            }

        baselines = {}
        for scenario in ("pass", "repair"):
            run = await create(scenario)
            await process(run.run_id, "baseline-" + scenario)
            baselines[scenario] = await inspect_run(run.run_id, scenario)
            if not baselines[scenario]["passed"]:
                raise RuntimeError("无崩溃基线未通过")
        semaphore = asyncio.Semaphore(6)

        async def one(index, case):
            async with semaphore:
                run = await create(case[2])
                killed = await process(run.run_id, f"case-{index:02d}-kill", case)
                resumed = await process(run.run_id, f"case-{index:02d}-resume")
                final = await inspect_run(run.run_id, case[2])
                final["passed"] = (
                    final["passed"]
                    and final["result_digest"] == baselines[case[2]]["result_digest"]
                )
                records.append(
                    {"index": index, "case": case, "killed": killed, "resumed": resumed, **final}
                )
                print(
                    json.dumps(
                        {
                            "completed": len(records),
                            "total": len(CASES),
                            "case": index,
                            "passed": final["passed"],
                        }
                    ),
                    flush=True,
                )

        async with asyncio.TaskGroup() as group:
            for index, case in enumerate(CASES):
                group.create_task(one(index, case))
        result = {
            "completed": True,
            "passed": all(record["passed"] for record in records),
            "forced_terminations": len(records),
            "duration_s": round(time.monotonic() - started, 2),
            "lease_ttl_s": 60,
            "real_paid_calls": 0,
            "baselines": baselines,
            "records": sorted(records, key=lambda record: record["index"]),
        }
        (out / "evidence.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out / "report.md").write_text(
            "# P4-B 进程终止协议矩阵\n\n"
            f"独立 worker 强制终止 {len(records)} 次，"
            f"符合预期 {sum(record['passed'] for record in records)}/{len(CASES)}。"
            f"60 秒自然 lease；耗时 {result['duration_s']} 秒；真实付费调用 0。\n\n"
            "对照 digest 使用已登记的假业务结果字段；"
            "动作身份、原始请求数、计划 hash 和账本另行核验。"
            "不代表真实供应商/P3 保护环境或 P6 审批验收。\n",
            encoding="utf-8",
        )
        if not result["passed"]:
            raise RuntimeError("P4-B 进程矩阵存在失败")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(run_matrix(args.out.resolve()))
