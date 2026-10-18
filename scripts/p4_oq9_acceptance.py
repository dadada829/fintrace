"""OQ9 零付费进程终止矩阵；独立 HTTP 服务、真实 PG、60 秒自然租约、固定 24 次终止。"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import text

from app.db.models.runs import BudgetDimension, LedgerOp
from app.runs import repository
from app.runs.actions import ActionRegistry, NoopAction, registry_version
from app.runs.budget import BudgetState, LedgerEntry, parse_limits
from app.runs.digest import digest_hex, event_continuity_ok
from app.runs.isolation import verify_environment
from app.runs.retrieval import RetrievalAction, RetrievalManifest
from app.runs.usage import ProviderProfile
from scripts.p4_oq9_driver import fixture_retrieval
from scripts.p4_oq9_fixture import oq9_fixture

LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}
CALL_POINTS = (
    "OQ9_before_send",
    "OQ9_response_before_settle",
    "OQ9_call_settle_flushed_before_commit",
    "OQ9_call_completed",
)
PARENT_POINTS = (
    "OQ9_parent_before_commit",
    "OQ9_parent_flushed_before_commit",
    "OQ9_parent_committed",
)
CASES = (
    [
        {"point": point, "stage": stage, "repeat": repeat, "drop": False}
        for repeat in range(2)
        for stage in ("embedding", "rerank")
        for point in CALL_POINTS
    ]
    + [
        {"point": point, "stage": "parent", "repeat": repeat, "drop": False}
        for repeat in range(2)
        for point in PARENT_POINTS
    ]
    + [
        {"point": "OQ9_lookup_completed", "stage": "embedding", "repeat": repeat, "drop": True}
        for repeat in range(2)
    ]
)


def capabilities(base_url: str, kind: str) -> ProviderProfile:
    return ProviderProfile(
        provider="persistent-local-http",
        base_url=base_url,
        kind=kind,
        model="fixture",
        usage_schema="rerank-meta-v1" if kind == "rerank" else "embedding-usage-v1",
        tokens_per_input=0 if kind == "lookup" else 10,
        max_attempts=1,
        verified=True,
        test_only=True,
        request_id_header="X-Trace-Id",
        evidence_url="fixture://oq9-http-v1",
        evidence_sha256="0" * 64,
    )


async def snapshot(factory, run_id: uuid.UUID) -> dict[str, Any]:
    run = await repository.get_run(factory, run_id)
    steps = await repository.list_steps(factory, run_id)
    async with factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT ref,dimension,op,amount FROM budget_ledger "
                    "WHERE run_id=:r ORDER BY entry_id"
                ),
                {"r": run_id},
            )
        ).all()
        event = (
            await session.execute(
                text("SELECT max(event_id),count(*) FROM run_events WHERE run_id=:r"), {"r": run_id}
            )
        ).one()
    state = BudgetState(limits=parse_limits(LIMITS))
    state.replay(
        [
            LedgerEntry(BudgetDimension(row.dimension), LedgerOp(row.op), row.amount, row.ref)
            for row in rows
        ]
    )
    return {
        "run_id": str(run_id),
        "status": run.status.value,
        "step_status": steps[0].status.value,
        "digest": digest_hex(run, steps),
        "budget": run.budget_snapshot,
        "ledger_replay_matches": state.snapshot() == run.budget_snapshot,
        "event_continuity": event_continuity_ok(run.event_seq, event[0], event[1]),
        "refs": sorted({row.ref for row in rows}),
        "ledger_rows": len(rows),
        "pending_calls": repository.pending_model_calls(steps[0]),
    }


async def stop_child(child: asyncio.subprocess.Process) -> None:
    """只终止本驱动仍持有的子进程；Windows 同时结束虚拟环境启动器的进程树。"""
    if child.returncode is not None:
        return
    if os.name == "nt":
        killer = await asyncio.create_subprocess_exec(
            "taskkill",
            "/PID",
            str(child.pid),
            "/T",
            "/F",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        await killer.wait()
    else:
        child.kill()
    await child.wait()


async def run_matrix(out: Path) -> None:
    await asyncio.to_thread(out.mkdir, parents=True, exist_ok=False)
    frozen = {
        "schema_version": "p4-oq9-crash-manifest-v1",
        "lease_ttl_s": 60,
        "max_concurrency": 8,
        "real_model_calls": 0,
        "cases": CASES,
        "scope": "复合动作与真实 HTTP/PG 协议；不替代真实供应商或 P3 质量验收",
    }
    (out / "acceptance-manifest.json").write_text(
        json.dumps(frozen, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "backend") + os.pathsep + str(ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    provider_log = (out / "provider.log").open("w", encoding="utf-8")
    provider = await asyncio.create_subprocess_exec(
        sys.executable,
        "-u",
        str(ROOT / "scripts/p4_oq9_server.py"),
        "--port-file",
        str(out / "provider-port.json"),
        "--receipts",
        str(out / "provider-calls.jsonl"),
        env=env,
        stdout=provider_log,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    records = []
    started = time.time()
    try:
        for _ in range(200):
            if (out / "provider-port.json").exists():
                break
            if provider.returncode is not None:
                raise RuntimeError("HTTP 假供应商启动失败")
            await asyncio.sleep(0.1)
        else:
            raise RuntimeError("HTTP 假供应商启动超时")
        port = json.loads((out / "provider-port.json").read_text())["port"]
        base_url = f"http://127.0.0.1:{port}/v1"
        async with oq9_fixture() as fixture:
            (out / "fixture-cleanup-targets.json").write_text(
                json.dumps(
                    {
                        "database": fixture.binding.database,
                        "host": fixture.binding.host,
                        "port": fixture.binding.port,
                        "schemas": [fixture.read_schema, fixture.write_schema],
                        "role": fixture.role,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            manifest = RetrievalManifest(
                parser_version="fixture-parser-v1",
                allowed_doc_ids=[str(fixture.doc_id)],
                embedding=capabilities(base_url, "embedding"),
                rerank=capabilities(base_url, "rerank"),
                reader=fixture.binding,
                receipt_lookups={
                    kind: capabilities(base_url, "lookup") for kind in ("embedding", "rerank")
                },
            )
            manifest_path = out / "runtime-manifest.json"
            manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
            action = RetrievalAction(
                manifest,
                fixture.reader,
                embedding_api_key="fixture",
                rerank_api_key="fixture",
                retrieval_function=fixture_retrieval,
            )
            registry = ActionRegistry([NoopAction(), action])
            before = await verify_environment(fixture.reader, fixture.binding)
            driver_env = {
                **env,
                "FINTRACE_DATABASE_URL": fixture.writer.kw["bind"].url.render_as_string(
                    hide_password=False
                ),
                "OQ9_MANIFEST": str(manifest_path),
                "OQ9_WRITE_SCHEMA": fixture.write_schema,
                "FINTRACE_RUNS_RETRIEVAL_DATABASE_URL": fixture.reader.kw[
                    "bind"
                ].url.render_as_string(hide_password=False),
            }
            for name in ("P4_CRASH_POINT", "P4_CRASH_STAGE", "P4_PROBE"):
                driver_env.pop(name, None)

            async def create_run() -> uuid.UUID:
                run = await repository.create_run(
                    fixture.writer,
                    kind="linear_audit",
                    plan=[
                        repository.PlanStep(
                            logical_step_id="retrieve",
                            operation=action.operation,
                            canonical_args={
                                "query": "q",
                                "allowed_doc_ids": [str(fixture.doc_id)],
                                "manifest": {"parser_version": manifest.parser_version},
                            },
                        )
                    ],
                    budget_limits=LIMITS,
                    execution_config={
                        "action_registry_version": registry_version(registry),
                        "lease_ttl_s": 60,
                        "heartbeat_interval_s": 20.0,
                        "max_attempts": 3,
                        "suspect_after_missed_heartbeats": 2,
                        **action.frozen_config(),
                    },
                )
                return run.run_id

            async def process(run_id: uuid.UUID, label: str, *, case=None) -> dict[str, Any]:
                pid_path = out / f"{label}.pid"
                process_env = {
                    **driver_env,
                    "OQ9_RUN_ID": str(run_id),
                    "OQ9_PID_FILE": str(pid_path),
                }
                if case and case.get("drop"):
                    process_env["OQ9_DROP_RESPONSE"] = "1"
                if case and case.get("point"):
                    process_env.update(
                        P4_CRASH_POINT=case["point"],
                        P4_CRASH_STAGE=case["stage"],
                        P4_PROBE=str(out / f"{label}.probe.jsonl"),
                    )
                with (out / f"{label}.log").open("w", encoding="utf-8") as log:
                    child = await asyncio.create_subprocess_exec(
                        sys.executable,
                        "-u",
                        str(ROOT / "scripts/p4_oq9_driver.py"),
                        env=process_env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        creationflags=flags,
                    )
                    try:
                        code = await asyncio.wait_for(child.wait(), timeout=220)
                    finally:
                        await stop_child(child)
                if case and case.get("point"):
                    path = out / f"{label}.probe.jsonl"
                    probe = json.loads(path.read_text().splitlines()[-1]) if path.exists() else None
                    if (
                        code == 0
                        or not probe
                        or probe["pid"] != int(pid_path.read_text())
                        or probe["run_id"] != str(run_id)
                        or probe["point"] != case["point"]
                    ):
                        raise RuntimeError(f"强制终止探针未命中：{label}")
                elif code:
                    raise RuntimeError(f"worker 异常退出：{label}，见独立日志")
                return {
                    "launcher_pid": child.pid,
                    "pid": int(pid_path.read_text()),
                    "exit_code": code,
                }

            async def baseline(drop: bool) -> dict[str, Any]:
                run_id = await create_run()
                label = "baseline-lookup" if drop else "baseline"
                await process(run_id, label, case={"drop": drop})
                if drop:
                    await process(run_id, label + "-recover", case={"drop": True})
                return await snapshot(fixture.writer, run_id)

            normal = await baseline(False)
            lookup_task = asyncio.create_task(baseline(True))
            semaphore = asyncio.Semaphore(8)

            async def one(index, case):
                async with semaphore:
                    run_id = await create_run()
                    label = f"case-{index:02d}"
                    if case["drop"]:
                        await process(run_id, label + "-prepare", case={"drop": True})
                    killed = await process(run_id, label + "-kill", case=case)
                    at_crash = await snapshot(fixture.writer, run_id)
                    resumed = await process(run_id, label + "-resume", case={"drop": case["drop"]})
                    final = await snapshot(fixture.writer, run_id)
                    record = {
                        "index": index,
                        **case,
                        "killed": killed,
                        "resumed": resumed,
                        "at_crash": at_crash,
                        "final": final,
                    }
                    records.append(record)
                    print(
                        json.dumps(
                            {
                                "completed": len(records),
                                "total": len(CASES),
                                "case": index,
                                "status": final["status"],
                            }
                        ),
                        flush=True,
                    )

            try:
                async with asyncio.TaskGroup() as group:
                    for index, case in enumerate(CASES):
                        group.create_task(one(index, case))
                lookup_baseline = await lookup_task
            finally:
                if not lookup_task.done():
                    lookup_task.cancel()
                await asyncio.gather(lookup_task, return_exceptions=True)
            after = await verify_environment(fixture.reader, fixture.binding)
            calls = [
                json.loads(line) for line in (out / "provider-calls.jsonl").read_text().splitlines()
            ]
            problems = []
            for record in records:
                final = record["final"]
                wire_ids = {ref.rsplit(":", 1)[-1] for ref in final["refs"]}
                counts = Counter(item["path"] for item in calls if item["call_id"] in wire_ids)
                before_send = record["point"] == "OQ9_before_send"
                needs_query = record["point"] in (
                    "OQ9_response_before_settle",
                    "OQ9_call_settle_flushed_before_commit",
                    "OQ9_lookup_completed",
                )
                if before_send:
                    expected = {"/v1/receipts": 1}
                    if record["stage"] == "rerank":
                        expected["/v1/embeddings"] = 1
                    valid = final["status"] == "running" and final["step_status"] == "unknown"
                else:
                    expected = {"/v1/embeddings": 1, "/v1/rerank": 1}
                    if needs_query:
                        expected["/v1/receipts"] = 1
                    target = lookup_baseline if needs_query else normal
                    valid = final["status"] == "succeeded" and final["digest"] == target["digest"]
                record["wire_counts"] = dict(counts)
                record["passed"] = (
                    valid
                    and dict(counts) == expected
                    and final["ledger_replay_matches"]
                    and final["event_continuity"]
                )
                if not record["passed"]:
                    problems.append(record["index"])
            all_refs = {
                ref.rsplit(":", 1)[-1]
                for item in [normal, lookup_baseline, *(r["final"] for r in records)]
                for ref in item["refs"]
            }
            call_ids = [item["call_id"] for item in calls]
            if len(set(call_ids)) != len(call_ids) or any(
                value not in all_refs for value in call_ids
            ):
                problems.append("unreserved_or_duplicate_wire_send")
            if before != after:
                problems.append("readonly_corpus_changed")
            result = {
                "completed": True,
                "passed": not problems,
                "problems": problems,
                "duration_s": round(time.time() - started, 2),
                "real_model_calls": 0,
                "forced_terminations": len(records),
                "expected_unknown": sum(r["point"] == "OQ9_before_send" for r in records),
                "baselines": {"normal": normal, "with_lookup": lookup_baseline},
                "records": sorted(records, key=lambda item: item["index"]),
                "corpus_fingerprint_unchanged": before == after,
                "corpus": before,
                "production_oq9_gates_closed": False,
                "remaining": ["真实供应商能力及有界付费验证", "P3 登记保护环境的独立只读前后指纹"],
            }
            (out / "evidence.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (out / "report.md").write_text(
                "# OQ9 零付费进程终止验收\n\n"
                f"固定 {len(CASES)} 次独立 worker 强制终止，lease=60 秒、自然到期；"
                f"符合预期 {sum(r['passed'] for r in records)}/{len(CASES)}，"
                f"其中 {result['expected_unknown']} 项应保持 unknown。\n\n"
                f"只读夹具前后全表/schema 指纹一致：{before == after}；"
                f"真实模型调用：0；耗时 {result['duration_s']} 秒。\n\n"
                "本报告验证复合动作与 HTTP/PG 协议；真实供应商及 P3 保护环境两项验证保持开放。\n",
                encoding="utf-8",
            )
            if problems:
                raise RuntimeError(f"OQ9 矩阵未通过：{problems}")
    finally:
        await stop_child(provider)
        provider_log.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(run_matrix(args.out.resolve()))
