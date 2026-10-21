"""只在自有 P6 schema 内阻塞 worker 主线程，跨自然 lease 接管后再释放。"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import text

from app.gating import gateway
from app.runs import repository
from scripts import p6_workflow_probe

POINTS = ("P6_before_send", "P6_after_response")
TOOLS = ("export_report", "import_document", "delete_document", "purge_run_data")


class PauseGate:
    def __init__(self, args):
        if re.fullmatch(r"p6_test_[0-9a-f]{32}", args.schema) is None:
            raise ValueError("仅接受 P6 随机测试 schema")
        if args.pause_point not in POINTS or args.tool not in TOOLS:
            raise ValueError("未登记的暂停点或工具")
        if not 0 < args.pause_timeout <= 90:
            raise ValueError("暂停超时必须在 0～90 秒内")
        self.args = args
        self.paused = False
        self.released = False
        self.facts = {}
        self.directory = args.control_dir.resolve()
        self.proof = self.directory / "events.jsonl"
        self.release = self.directory / "release.json"
        if self.proof.exists() or self.release.exists():
            raise ValueError("控制目录已有探针/释放文件，拒绝复用")
        self.directory.mkdir(parents=True, exist_ok=True)

    def record(self, event, **facts):
        value = {
            **self.facts,
            **facts,
            "event": event,
            "pid": os.getpid(),
            "at": datetime.now(UTC).isoformat(),
        }
        with self.proof.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(value, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def wait(self, point, **facts):
        if point != self.args.pause_point or facts.get("stage") != self.args.tool:
            return False
        if self.paused or facts.get("run_id") != str(self.args.run_id):
            raise ValueError("暂停点重复命中或 run 归属不符")
        self.paused = True
        self.facts = {"point": point, **facts}
        self.record("paused", mode="blocking_main_thread", timeout_s=self.args.pause_timeout)
        deadline = time.monotonic() + self.args.pause_timeout
        # 同步阻塞事件循环：业务协程与 heartbeat 一起停止，进程仍存活。
        while time.monotonic() < deadline:
            if self.release.exists():
                released = json.loads(self.release.read_text(encoding="utf-8"))
                if released != {
                    "run_id": str(self.args.run_id),
                    "token": str(self.args.release_token),
                }:
                    raise ValueError("释放凭据或 run 归属不符")
                self.released = True
                self.record("resumed")
                return True
            time.sleep(0.05)
        raise TimeoutError("暂停探针等候释放超时，停止旧 worker")


class HeartbeatBarrier:
    """暂停前排空真实心跳事务，防止把持有 run 行锁的事务一起冻结。"""

    def __init__(self, heartbeat):
        self.original = heartbeat
        self.active = 0
        self.blocked = False
        self.drained = asyncio.Event()
        self.drained.set()

    async def heartbeat(self, *args, **kwargs):
        if self.blocked:
            return True
        self.active += 1
        self.drained.clear()
        try:
            return await self.original(*args, **kwargs)
        finally:
            self.active -= 1
            if not self.active:
                self.drained.set()

    async def stop(self):
        self.blocked = True
        async with asyncio.timeout(5):
            await self.drained.wait()


def validate_claim_window(expiry, started_at, finished_at, acquired):
    if finished_at < started_at:
        raise AssertionError("PostgreSQL 时钟倒退，不能判定租约窗口")
    if acquired and finished_at < expiry:
        raise AssertionError("旧租约未到期却接管成功")
    if not acquired and started_at >= expiry:
        raise AssertionError("旧租约已到期却未接管")


async def execute(args):
    gate = PauseGate(args)
    original_crash, original_settle = gateway.crash, repository.settle_and_succeed
    original_heartbeat = repository.heartbeat
    original_intent = repository.record_dispatch_intent
    original_call = gateway.McpClientPool.call_tool
    barrier = HeartbeatBarrier(original_heartbeat)
    dispatch_context = None
    pause_facts = None

    async def prepare_pause():
        nonlocal pause_facts
        if pause_facts is not None:
            return
        if dispatch_context is None:
            raise RuntimeError("缺少真实发送事务身份，不能准备暂停")
        await barrier.stop()
        factory, run_id, owner = dispatch_context
        # 走正式心跳提交一次有效续租；不直接设置 owner、fencing 或过期时间。
        if not await original_heartbeat(factory, run_id, **owner, lease_ttl_s=6):
            raise repository.LeaseLostError("暂停前真实心跳已失权")
        async with factory() as session:
            clock, expiry = (
                await session.execute(
                    text("SELECT clock_timestamp(),lease_expires_at FROM runs WHERE run_id=:run"),
                    {"run": run_id},
                )
            ).one()
        if expiry is None or clock >= expiry:
            raise repository.LeaseLostError("暂停前租约已到期")
        pause_facts = {
            "heartbeat_quiesced": True,
            "heartbeat_inflight": barrier.active,
            "pg_pause_at": clock.isoformat(),
            "lease_expires_at": expiry.isoformat(),
        }

    async def intent(*positional, **keywords):
        nonlocal dispatch_context
        result = await original_intent(*positional, **keywords)
        if str(positional[1]) == str(args.run_id):
            dispatch_context = (
                positional[0],
                positional[1],
                {
                    "worker_instance": keywords["worker_instance"],
                    "fencing_token": keywords["fencing_token"],
                },
            )
            if args.pause_point == "P6_before_send":
                await prepare_pause()
        return result

    async def call(pool, name, *positional, **keywords):
        result = await original_call(pool, name, *positional, **keywords)
        if name == args.tool and args.pause_point == "P6_after_response":
            await prepare_pause()
        return result

    def checkpoint(point, **facts):
        if point == args.pause_point and facts.get("stage") == args.tool:
            if pause_facts is None:
                raise RuntimeError("尚未排空心跳事务，不允许阻塞事件循环")
            facts = {**facts, **pause_facts}
        if not gate.wait(point, **facts):
            original_crash(point, **facts)

    async def settle(*positional, **keywords):
        try:
            return await original_settle(*positional, **keywords)
        except repository.LeaseLostError:
            if gate.released:
                gate.record("stale_settlement_rejected", fencing_token=keywords["fencing_token"])
            raise

    gateway.crash = checkpoint
    repository.settle_and_succeed = settle
    repository.heartbeat = barrier.heartbeat
    repository.record_dispatch_intent = intent
    gateway.McpClientPool.call_tool = call
    try:
        try:
            # 复用既有 schema/业务表/审计函数与零模型能力校验，实际执行原 worker。
            await p6_workflow_probe.execute(args)
        except* repository.LeaseLostError:
            if not gate.released:
                raise
            gate.record("lease_lost")
        else:
            if not gate.released:
                raise RuntimeError("worker 未经过完整暂停/恢复协议")
            gate.record("worker_returned")
    finally:
        gateway.crash = original_crash
        repository.settle_and_succeed = original_settle
        repository.heartbeat = original_heartbeat
        repository.record_dispatch_intent = original_intent
        gateway.McpClientPool.call_tool = original_call


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--run-id", required=True, type=UUID)
    parser.add_argument("--provider-root", required=True, type=Path)
    parser.add_argument("--pause-point", required=True, choices=POINTS)
    parser.add_argument("--tool", required=True, choices=TOOLS)
    parser.add_argument("--control-dir", required=True, type=Path)
    parser.add_argument("--release-token", required=True, type=UUID)
    parser.add_argument("--pause-timeout", type=float, default=60)
    asyncio.run(execute(parser.parse_args()))


if __name__ == "__main__":
    main()
