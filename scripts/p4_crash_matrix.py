"""P4-A 崩溃矩阵（ADR-0034 D4；ROADMAP §Phase 4 退出门「真实崩溃恢复」）。

做法（与 ADR 逐条对应）：

1. **真实环境**：真实 PostgreSQL（隔离 schema，跑完即删）、**独立 worker 进程**
   （scripts/p4_crash_driver.py 子进程）、**独立持久假供应商**（每 run 一个回执文件，
   worker 被杀时供应商与数据库保持运行）。
2. **精确注入**：worker 在注入点先写同步探针（PID/run/step/attempt/ref/指纹），
   再向自己投递真实 SIGKILL —— 不跑 finally、不关连接、不提交事务。
3. **四窗口**：W1 领取后 / W2 外调前 / W3 外调成功后本地提交前 / W4 提交后。
4. **判定**：W1/W2/W4（及可查询的 W3）的恢复结果必须与**无崩溃基线**同状态、
   同结果 digest（digest 只覆盖业务结果，排除身份/时间/attempt/fencing/事件序号）；
   外部调用次数与预算总额单独核验，不用 digest 隐藏重复消费。
5. **外部不确定性**：intent 提交后发送前、无查询协议、回执缺用量、结算事务提交期间
   被杀 —— 正确结果是停在 `unknown`（可查询的例外），不混入可恢复分母。

用法：
    backend/.venv/Scripts/python.exe scripts/p4_crash_matrix.py --repeat 1   # 冒烟
    backend/.venv/Scripts/python.exe scripts/p4_crash_matrix.py              # 完整（每窗口 10 次）

退出码：0 = 全部通过；1 = 有失败（证据照常落盘）。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(REPO))

from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.runs import (
    BudgetDimension,
    LedgerOp,
    Run,
    RunStep,
)
from app.runs import repository
from app.runs.actions import ActionRegistry, registry_version
from app.runs.budget import BudgetState, LedgerEntry, parse_limits
from app.runs.digest import digest_hex, event_continuity_ok, run_digest
from app.runs.repository import PlanStep

DRIVER = REPO / "scripts" / "p4_crash_driver.py"
TERMINAL = {"succeeded", "failed", "canceled"}

# 计划：三步线性 fake.noop，usage 确定（digest 与预算判定可精确预期）。
PLAN = [
    PlanStep(
        logical_step_id=f"step-{index}",
        operation="fake.noop@1",
        canonical_args={
            "doc_scope": {"allowed_doc_ids": [f"doc-{index}"]},
            "max_tokens": 100,
            "actual_tokens": 30 + index,
        },
    )
    for index in range(3)
]
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}
EXPECTED_SPENT_TOKENS = sum(30 + index for index in range(3))  # 93

WINDOWS: dict[str, dict[str, Any]] = {
    "W1": {"point": "W1_claim_committed", "recoverable": True},
    "W2": {"point": "W2_reserve_committed", "recoverable": True},
    "W3": {"point": "W3_send_done_before_settle", "recoverable": True},
    "W4": {"point": "W4_step_succeeded_committed", "recoverable": True},
}

# 外部不确定性变体：正确结果是停在 unknown（或可查询时对账成功），不进可恢复分母。
VARIANTS: dict[str, dict[str, Any]] = {
    "INTENT_before_send": {
        "point": "INTENT_committed_before_send",
        "expect": "unknown",
        "reason": "intent 已提交、实际发送前被杀：按可能已发送处理，无回执 → unknown",
    },
    "W3_no_protocol": {
        "point": "W3_send_done_before_settle",
        "no_query": True,
        "expect": "unknown",
        "reason": "供应商无查询协议：回执在盘上但对账方查不到，保持 unknown",
    },
    "W3_usage_missing": {
        "point": "W3_send_done_before_settle",
        "usage_missing": True,
        "expect": "unknown",
        "reason": "回执缺用量：不能当 0，保持 unknown 且预留不释放",
    },
    "W3_settle_flushed": {
        "point": "W3_settle_flushed_before_commit",
        "expect": "recovered",
        "reason": "结算事务提交期间被杀：整事务回滚，恢复后按回执对账成功",
    },
}


def log(message: str) -> None:
    print(f"[{datetime.now(UTC).strftime('%H:%M:%S')}] {message}", flush=True)


# ---------------------------------------------------------------------------
# 隔离 schema
# ---------------------------------------------------------------------------


async def setup_schema(dsn: str) -> tuple[str, async_sessionmaker]:
    schema = "p4_matrix_" + uuid.uuid4().hex[:12]
    admin = create_engine(dsn.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        dsn, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    async with engine.begin() as connection:
        await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    return schema, factory


async def teardown_schema(dsn: str, schema: str) -> None:
    admin = create_engine(dsn.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    admin.dispose()


# ---------------------------------------------------------------------------
# run 创建与观测
# ---------------------------------------------------------------------------


async def create_matrix_run(factory, *, provider_dir: Path, usage_missing: bool = False) -> str:
    # 故障注入走进程内侧信道（P4_INJECT → 驱动进程的 InjectionRegistry），
    # **不掺进 canonical_args**：那是参与 hash 与动作身份的可恢复业务参数，
    # 掺注入键会让同一逻辑动作的身份随测试探针变化，还会通过 result echo
    # 改变业务 digest。用法：'{"step-0":{"usage_missing":true}}'。
    plan = PLAN
    if usage_missing:
        plan = [
            PlanStep(
                logical_step_id=step.logical_step_id,
                operation=step.operation,
                canonical_args=step.canonical_args,
            )
            for step in PLAN
        ]
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=plan,
        budget_limits=LIMITS,
        execution_config={
            # 必须与 worker 实际注册表一致，否则能力预检会把步骤判 denied
            "action_registry_version": registry_version(ActionRegistry()),
            "lease_ttl_s": int(os.environ.get("P4_LEASE_TTL_S", "60")),
            "heartbeat_interval_s": 20.0,
            "max_attempts": 3,
        },
        trace_id=f"matrix-{uuid.uuid4().hex[:8]}",
    )
    return str(run.run_id)


async def snapshot_run(factory, run_id: str) -> dict[str, Any]:
    async with factory() as session:
        run = await session.get(Run, uuid.UUID(run_id))
        steps = list(
            (
                await session.scalars(
                    select(RunStep)
                    .where(RunStep.run_id == uuid.UUID(run_id))
                    .order_by(RunStep.step_seq)
                )
            ).all()
        )
        if run is None:  # pragma: no cover - 矩阵内经 get_run 创建后立即快照
            raise RuntimeError(f"run 不存在：{run_id}")
        ledger = list(
            (
                await session.execute(
                    text(
                        "SELECT dimension, op, amount, ref FROM budget_ledger"
                        " WHERE run_id = :r ORDER BY entry_id"
                    ),
                    {"r": run_id},
                )
            ).all()
        )
        events = (
            await session.execute(
                text("SELECT max(event_id) AS m, count(*) AS c FROM run_events WHERE run_id = :r"),
                {"r": run_id},
            )
        ).first()
        seq = await session.scalar(
            text("SELECT event_seq FROM runs WHERE run_id = :r"), {"r": run_id}
        )
    return {
        "status": run.status.value,
        "digest": digest_hex(run, steps),
        "digest_payload": run_digest(run, steps),
        "steps": [
            {
                "step_seq": step.step_seq,
                "logical_step_id": step.logical_step_id,
                "status": step.status.value,
                "attempt": step.attempt,
            }
            for step in sorted(steps, key=lambda item: item.step_seq)
        ],
        "ledger": [
            {"dimension": row[0], "op": row[1], "amount": str(row[2]), "ref": row[3]}
            for row in ledger
        ],
        "event_seq": int(seq or 0),
        "max_event_id": int(events[0]) if events and events[0] is not None else None,
        "event_count": int(events[1]) if events else 0,
        "budget_snapshot": run.budget_snapshot,
    }


def receipts_count(provider_dir: Path, run_id: str) -> int:
    path = provider_dir / f"receipts-{uuid.UUID(run_id).hex}.jsonl"
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _replay(snap: dict[str, Any]) -> BudgetState:
    state = BudgetState(limits=parse_limits(LIMITS))
    for row in snap["ledger"]:
        state.apply(
            LedgerEntry(
                dimension=BudgetDimension(row["dimension"]),
                # DB 读出的是字符串，必须转回枚举（apply 用 `is` 比较）
                op=LedgerOp(row["op"]),
                amount=Decimal(row["amount"]),
                ref=row["ref"],
            )
        )
    return state


def ledger_replay_matches_snapshot(snap: dict[str, Any]) -> bool:
    """账本重放与 runs.budget_snapshot 必须一致（原子预算门的重放判定）。"""
    state = _replay(snap)
    stored = snap["budget_snapshot"] or {}
    for dimension in BudgetDimension:
        entry = stored.get(dimension.value) or {}
        if str(state.spent(dimension)) != entry.get("spent"):
            return False
        if str(state.reserved(dimension)) != entry.get("reserved"):
            return False
    return True


def reserved_total(snap: dict[str, Any]) -> Decimal:
    state = _replay(snap)
    return sum((state.reserved(d) for d in BudgetDimension), Decimal(0))


# ---------------------------------------------------------------------------
# 子进程驱动
# ---------------------------------------------------------------------------


def spawn_driver(
    *,
    run_id: str,
    dsn: str,
    schema: str,
    provider_dir: Path,
    probe: Path,
    crash_point: str | None,
    lease_ttl_s: int,
    no_query: bool = False,
    inject: dict[str, dict[str, bool]] | None = None,
) -> subprocess.Popen:
    env = dict(os.environ)
    env.update(
        {
            "P4_RUN_ID": run_id,
            "FINTRACE_DATABASE_URL": dsn,
            "P4_SCHEMA": schema,
            "P4_PROVIDER_DIR": str(provider_dir),
            "P4_PROBE": str(probe),
            "P4_LEASE_TTL_S": str(lease_ttl_s),
            "P4_CLAIM_TIMEOUT_S": "180",
            "PYTHONUNBUFFERED": "1",
        }
    )
    if crash_point:
        env["P4_CRASH_POINT"] = crash_point
    else:
        env.pop("P4_CRASH_POINT", None)
    if no_query:
        env["P4_NO_QUERY"] = "1"
    else:
        env.pop("P4_NO_QUERY", None)
    # 故障注入走侧信道：不掺 canonical_args（不参与 hash/动作身份，也不进 digest）
    if inject:
        env["P4_INJECT"] = json.dumps(inject, ensure_ascii=False)
    else:
        env.pop("P4_INJECT", None)
    return subprocess.Popen(
        [sys.executable, str(DRIVER)],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def wait_process(process: subprocess.Popen, timeout_s: float) -> tuple[int, str]:
    try:
        out, _ = process.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        process.kill()
        out, _ = process.communicate()
        return -999, out or ""
    return process.returncode, out or ""


def was_hard_killed(code: int) -> bool:
    """崩溃进程是否被硬杀：POSIX 信号杀为负返回码；Windows 无 SIGKILL，
    crash_hook 兜底 os._exit(9) —— 9 同样是"已被硬杀"的正确证据。"""
    return code < 0 or code == 9


def read_probe(probe: Path, run_id: str) -> list[dict[str, Any]]:
    if not probe.exists():
        return []
    records = []
    for line in probe.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("run_id") == run_id:
            records.append(record)
    return records


async def wait_run_terminal(factory, run_id: str, timeout_s: float) -> str:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        snap = await snapshot_run(factory, run_id)
        if snap["status"] in TERMINAL:
            return snap["status"]
        await asyncio.sleep(0.2)
    return (await snapshot_run(factory, run_id))["status"]


# ---------------------------------------------------------------------------
# 崩溃形态断言
# ---------------------------------------------------------------------------


def assert_crash_state(window: str, snap: dict[str, Any], receipts: int, label: str) -> list[str]:
    """崩溃瞬间的 DB/供应商形态（同步探针之外的二次确认）。"""
    problems: list[str] = []
    steps = {step["step_seq"]: step for step in snap["steps"]}
    reserves = [row for row in snap["ledger"] if row["op"] == "reserve"]
    settles = [row for row in snap["ledger"] if row["op"] == "settle"]
    if window == "W1":
        if steps.get(0, {}).get("status") != "running":
            problems.append(
                f"{label}: W1 期望 step0 running，实际 {steps.get(0, {}).get('status')}"
            )
        if reserves:
            problems.append(f"{label}: W1 不应有预留，实际 {len(reserves)} 行")
    elif window == "W2":
        if steps.get(0, {}).get("status") != "running":
            problems.append(
                f"{label}: W2 期望 step0 running，实际 {steps.get(0, {}).get('status')}"
            )
        if not reserves:
            problems.append(f"{label}: W2 应有预留，实际 0 行")
    elif window == "W4":
        if steps.get(0, {}).get("status") != "succeeded":
            problems.append(
                f"{label}: W4 期望 step0 succeeded，实际 {steps.get(0, {}).get('status')}"
            )
        if steps.get(1, {}).get("status") != "pending":
            problems.append(
                f"{label}: W4 期望 step1 pending，实际 {steps.get(1, {}).get('status')}"
            )
    else:
        # W3 / INTENT_before_send / W3_no_protocol / W3_usage_missing / W3_settle_flushed
        if steps.get(0, {}).get("status") != "running":
            problems.append(
                f"{label}: {window} 期望 step0 running，实际 {steps.get(0, {}).get('status')}"
            )
        if window == "W3_settle_flushed" and settles:
            problems.append(f"{label}: 结算事务应整事务回滚，实际有 settle 行")
        if window == "INTENT_before_send" and receipts != 0:
            problems.append(f"{label}: intent 后发送前被杀，供应商不应有回执，实际 {receipts}")
        if (
            window in {"W3", "W3_no_protocol", "W3_usage_missing", "W3_settle_flushed"}
            and receipts != 1
        ):
            problems.append(f"{label}: 外调后崩溃应有 1 条回执，实际 {receipts}")
    return problems


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


async def run_matrix(args: argparse.Namespace) -> int:
    dsn = EnvSettings().database_url
    lease_ttl_s = args.lease_ttl_s
    schema, factory = await setup_schema(dsn)
    workdir = BACKEND / "var" / "p4-matrix" / uuid.uuid4().hex[:8]  # backend/var/ 已被 gitignore
    provider_root = workdir / "provider"
    provider_root.mkdir(parents=True, exist_ok=True)
    evidence: dict[str, Any] = {
        "started_at": datetime.now(UTC).isoformat(),
        "database": dsn.split("@")[-1],
        "schema": schema,
        "lease_ttl_s": lease_ttl_s,
        "repeat": args.repeat,
        "plan_steps": len(PLAN),
        "expected_spent_tokens": EXPECTED_SPENT_TOKENS,
        "baseline": None,
        "windows": {},
        "variants": {},
        "failures": [],
        "completed": False,
    }
    failures: list[str] = []

    try:
        # ---- 基线（无崩溃） ----
        log("基线：无崩溃完整执行")
        baseline_run = await create_matrix_run(factory, provider_dir=provider_root)
        process = spawn_driver(
            run_id=baseline_run,
            dsn=dsn,
            schema=schema,
            provider_dir=provider_root,
            probe=workdir / "probe-baseline.jsonl",
            crash_point=None,
            lease_ttl_s=lease_ttl_s,
        )
        code, out = wait_process(process, timeout_s=120)
        status = await wait_run_terminal(factory, baseline_run, timeout_s=60)
        baseline = await snapshot_run(factory, baseline_run)
        baseline["receipts"] = receipts_count(provider_root, baseline_run)
        evidence["baseline"] = {"run_id": baseline_run, "exit": code, **baseline}
        if status != "succeeded":
            failures.append(f"基线未 succeeded：{status}；driver 输出：{out[-500:]}")
        if baseline["digest_payload"]["budget_spent"]["tokens"] != str(EXPECTED_SPENT_TOKENS):
            failures.append(f"基线 spent 异常：{baseline['digest_payload']['budget_spent']}")
        if not event_continuity_ok(
            baseline["event_seq"], baseline["max_event_id"], baseline["event_count"]
        ):
            failures.append("基线事件不连续")
        if not ledger_replay_matches_snapshot(baseline):
            failures.append("基线账本重放与 snapshot 不一致")
        if baseline["receipts"] != len(PLAN):
            failures.append(f"基线回执数 {baseline['receipts']} != 步骤数 {len(PLAN)}")
        log(
            f"基线 digest={baseline['digest'][:12]} status={status} receipts={baseline['receipts']}"
        )
        if failures:
            return 1

        # ---- 四窗口 ----
        for window in args.windows:
            spec = WINDOWS[window]
            log(f"窗口 {window}（注入点 {spec['point']}，{args.repeat} 次并发 SIGKILL）")
            crashes: list[tuple[str, subprocess.Popen, Path]] = []
            for index in range(args.repeat):
                run_id = await create_matrix_run(factory, provider_dir=provider_root)
                probe = workdir / f"probe-{window}-{index}.jsonl"
                process = spawn_driver(
                    run_id=run_id,
                    dsn=dsn,
                    schema=schema,
                    provider_dir=provider_root,
                    probe=probe,
                    crash_point=spec["point"],
                    lease_ttl_s=lease_ttl_s,
                )
                crashes.append((run_id, process, probe))
            records = []
            for run_id, process, probe in crashes:
                code, out = wait_process(process, timeout_s=120)
                await asyncio.sleep(0.8)
                snap = await snapshot_run(factory, run_id)
                receipts = receipts_count(provider_root, run_id)
                probes = read_probe(probe, run_id)
                problems = assert_crash_state(window, snap, receipts, f"{window}/{run_id[:8]}")
                if not was_hard_killed(code):
                    problems.append(
                        f"{window}: 崩溃进程退出码 {code}（期望被杀）；输出：{out[-300:]}"
                    )
                if not probes:
                    problems.append(f"{window}: 探针无记录（进程未在注入点死）")
                elif probes[0].get("point") != spec["point"]:
                    problems.append(f"{window}: 探针点 {probes[0].get('point')} != {spec['point']}")
                records.append(
                    {
                        "run_id": run_id,
                        "exit_code": code,
                        "probe": probes[0] if probes else None,
                        "crash_state": snap,
                        "receipts_at_crash": receipts,
                        "crash_problems": problems,
                    }
                )
                failures.extend(problems)

            # 恢复：每个 run 一个恢复进程（lease 到期后接管）。
            # 先全部拉起再统一等待：lease 到期等待并行，否则 10 次 × TTL 串行跑不完。
            recoveries: list[tuple[str, subprocess.Popen]] = []
            for record in records:
                run_id = record["run_id"]
                process = spawn_driver(
                    run_id=run_id,
                    dsn=dsn,
                    schema=schema,
                    provider_dir=provider_root,
                    probe=workdir / f"probe-{window}-recover-{run_id[:8]}.jsonl",
                    crash_point=None,
                    lease_ttl_s=lease_ttl_s,
                )
                recoveries.append((run_id, process))
            outputs = {
                run_id: wait_process(process, timeout_s=lease_ttl_s + 150)
                for run_id, process in recoveries
            }
            for record in records:
                run_id = record["run_id"]
                code, out = outputs[run_id]
                if code != 0:
                    failures.append(f"{window}: 恢复进程退出码 {code}；输出：{out[-500:]}")
                snap = await snapshot_run(factory, run_id)
                receipts = receipts_count(provider_root, run_id)
                problems = []
                if snap["status"] != "succeeded":
                    problems.append(f"{window}: 恢复后 status={snap['status']}（期望 succeeded）")
                if snap["digest"] != baseline["digest"]:
                    problems.append(
                        f"{window}: digest 与基线不一致；基线={baseline['digest'][:16]}"
                        f" 实际={snap['digest'][:16]}"
                    )
                if receipts != len(PLAN):
                    problems.append(f"{window}: 回执数 {receipts} != {len(PLAN)}（重复外发？）")
                if snap["digest_payload"]["budget_spent"]["tokens"] != str(EXPECTED_SPENT_TOKENS):
                    problems.append(f"{window}: spent {snap['digest_payload']['budget_spent']}")
                if not event_continuity_ok(
                    snap["event_seq"], snap["max_event_id"], snap["event_count"]
                ):
                    problems.append(f"{window}: 恢复后事件不连续")
                if not ledger_replay_matches_snapshot(snap):
                    problems.append(f"{window}: 账本重放与 snapshot 不一致")
                record["recovery"] = {
                    "status": snap["status"],
                    "digest": snap["digest"],
                    "digest_match": snap["digest"] == baseline["digest"],
                    "receipts": receipts,
                    "steps": snap["steps"],
                    "event_seq": snap["event_seq"],
                }
                record["recovery_problems"] = problems
                failures.extend(f"{window}/{run_id[:8]}: {p}" for p in problems)
            evidence["windows"][window] = {
                "point": spec["point"],
                "repeat": args.repeat,
                "records": records,
            }
            passed = sum(
                1 for r in records if not r["crash_problems"] and not r["recovery_problems"]
            )
            log(f"窗口 {window}：{passed}/{args.repeat} 通过")

        # ---- 外部不确定性变体 ----
        for name in args.variants:
            spec = VARIANTS[name]
            log(f"变体 {name}（注入点 {spec['point']}，期望 {spec['expect']}）")
            usage_missing = bool(spec.get("usage_missing"))
            run_id = await create_matrix_run(
                factory, provider_dir=provider_root, usage_missing=usage_missing
            )
            # 注入走侧信道：按逻辑步骤登记，不掺 canonical_args（不参与 hash/动作身份）
            inject = (
                {step.logical_step_id: {"usage_missing": True} for step in PLAN}
                if usage_missing
                else None
            )
            process = spawn_driver(
                run_id=run_id,
                dsn=dsn,
                schema=schema,
                provider_dir=provider_root,
                probe=workdir / f"probe-{name}.jsonl",
                crash_point=spec["point"],
                lease_ttl_s=lease_ttl_s,
                no_query=bool(spec.get("no_query")),
                inject=inject,
            )
            code, out = wait_process(process, timeout_s=120)
            await asyncio.sleep(0.8)
            crash_snap = await snapshot_run(factory, run_id)
            crash_receipts = receipts_count(provider_root, run_id)
            problems = assert_crash_state(name, crash_snap, crash_receipts, name)
            probes = read_probe(workdir / f"probe-{name}.jsonl", run_id)
            if not was_hard_killed(code):
                problems.append(f"{name}: 崩溃进程异常退出码 {code}")
            if not probes or probes[0].get("point") != spec["point"]:
                problems.append(f"{name}: 探针缺失或点不符")
            # 恢复
            process = spawn_driver(
                run_id=run_id,
                dsn=dsn,
                schema=schema,
                provider_dir=provider_root,
                probe=workdir / f"probe-{name}-recover.jsonl",
                crash_point=None,
                lease_ttl_s=lease_ttl_s,
                no_query=bool(spec.get("no_query")),
                inject=inject,
            )
            code, out = wait_process(process, timeout_s=lease_ttl_s + 150)
            final = await snapshot_run(factory, run_id)
            receipts = receipts_count(provider_root, run_id)
            if spec["expect"] == "unknown":
                if final["status"] != "running":
                    problems.append(f"{name}: 期望 run 仍 running，实际 {final['status']}")
                if final["steps"][0]["status"] != "unknown":
                    problems.append(
                        f"{name}: 期望 step0 unknown，实际 {final['steps'][0]['status']}"
                    )
                if reserved_total(final) <= 0:
                    problems.append(f"{name}: unknown 必须保留预留，实际 reserved=0")
            else:
                if final["status"] != "succeeded":
                    problems.append(f"{name}: 期望恢复成功，实际 {final['status']}")
                if final["digest"] != baseline["digest"]:
                    problems.append(f"{name}: digest 与基线不一致")
            evidence["variants"][name] = {
                "expect": spec["expect"],
                "reason": spec["reason"],
                "crash_state": crash_snap,
                "receipts_at_crash": crash_receipts,
                "final": final,
                "final_receipts": receipts,
                "problems": problems,
            }
            failures.extend(f"{name}: {p}" for p in problems)
            log(f"变体 {name}：{'通过' if not problems else '失败 ' + '; '.join(problems)}")

        # 跑到这里才算完整执行。必须设在 finally **之前**：finally 负责落盘，
        # 若在 finally 之后才置位，即使全部通过证据文件也会写 passed=False。
        evidence["completed"] = True

    finally:
        evidence["finished_at"] = datetime.now(UTC).isoformat()
        evidence["failures"] = failures
        # completed=False（异常/中断退出）永远不算通过：零失败 ≠ 通过
        evidence["passed"] = bool(evidence["completed"]) and not failures
        _write_evidence(args.out, evidence)
        await factory.bind.dispose() if hasattr(factory, "bind") else None
        if not args.keep_schema:
            await teardown_schema(dsn, schema)
        else:
            log(f"保留隔离 schema：{schema}")
        if not args.keep_workdir:
            shutil.rmtree(workdir, ignore_errors=True)

    log(f"矩阵完成：{'全部通过' if not failures else str(len(failures)) + ' 项失败'}")
    return 0 if not failures else 1


def _write_evidence(out: Path, evidence: dict[str, Any]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    lines = [
        "# P4-A 崩溃矩阵证据（ADR-0034 D4）",
        "",
        f"- 时间：{evidence['started_at']} ~ {evidence['finished_at']}",
        f"- 数据库：{evidence['database']}（隔离 schema `{evidence['schema']}`，跑完即删）",
        f"- lease_ttl_s={evidence['lease_ttl_s']}；每窗口 {evidence['repeat']} 次独立进程 SIGKILL",
        f"- 计划 {evidence['plan_steps']} 步；"
        f"基线预期 spent tokens={evidence['expected_spent_tokens']}",
        "",
        "## 判定口径",
        "",
        "- W1/W2/W4 与可查询的 W3：恢复后必须与无崩溃基线**同状态、同 digest**；",
        "  digest 只覆盖业务结果（kind/status/步骤状态与 result/预算 spent），",
        "  排除 run/trace 身份、时间、attempt、fencing 与事件序号。",
        "- 外部调用次数（假供应商回执数）与账本重放单独核验，不用 digest 隐藏重复消费。",
        "- 外部不确定性变体的正确结果是停在 `unknown`（可查询时对账成功），不进可恢复分母。",
        "",
        "## 结果",
        "",
    ]
    baseline = evidence.get("baseline") or {}
    if baseline:
        lines.append(
            f"- 基线：status={baseline.get('status')} digest=`{baseline.get('digest', '')[:16]}` "
            f"receipts={baseline.get('receipts')}"
        )
    for window, payload in (evidence.get("windows") or {}).items():
        records = payload.get("records", [])
        ok = sum(
            1 for r in records if not r.get("crash_problems") and not r.get("recovery_problems")
        )
        lines.append(f"- {window}（{payload.get('point')}）：{ok}/{len(records)} 通过")
    for name, payload in (evidence.get("variants") or {}).items():
        state = "通过" if not payload.get("problems") else "失败"
        lines.append(
            f"- 变体 {name}（期望 {payload.get('expect')}）：{state} —— {payload.get('reason', '')}"
        )
    lines.append("")
    if evidence.get("failures"):
        lines.append("## 失败明细")
        lines.append("")
        for item in evidence["failures"]:
            lines.append(f"- {item}")
    else:
        lines.append("## 结论")
        lines.append("")
        lines.append(
            "全部窗口与变体通过：崩溃恢复与无崩溃基线同状态同 digest，无重复外发，账本可重放。"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="P4-A 崩溃矩阵（ADR-0034 D4）")
    parser.add_argument("--windows", default="W1,W2,W3,W4")
    parser.add_argument(
        "--variants",
        default="INTENT_before_send,W3_no_protocol,W3_usage_missing,W3_settle_flushed",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=10,
        help="每窗口独立进程崩溃次数（ROADMAP 门为 10）",
    )
    parser.add_argument("--lease-ttl-s", type=int, default=60)
    parser.add_argument("--keep-schema", action="store_true")
    parser.add_argument("--keep-workdir", action="store_true")
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO / "docs" / "review" / "2026-10-12-p4-crash-matrix",
    )
    args = parser.parse_args()
    args.windows = [w.strip() for w in args.windows.split(",") if w.strip()]
    args.variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    return asyncio.run(run_matrix(args))


if __name__ == "__main__":
    raise SystemExit(main())
