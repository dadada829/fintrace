"""P4-A 崩溃矩阵的 worker 驱动（由 scripts/p4_crash_matrix.py 生成到临时目录）。

与 `python -m app.runs.worker` 的差别：只处理**指定的一个 run**（P4_RUN_ID），
领取时竞争失败就重试直到 lease 过期可接管 —— 矩阵需要精确控制"哪个进程在哪一刻死"。

环境变量：
- P4_RUN_ID            要领取执行的 run
- P4_LEASE_TTL_S       lease 时长（与创建 run 时冻结的一致）
- P4_PROVIDER_DIR      假供应商回执根目录
- P4_PROBE             崩溃探针文件（crash_hook 追加 JSON 行）
- P4_NO_QUERY=1        对账时供应商无查询协议（query 恒 None）—— 外部不确定性变体
- P4_CRASH_POINT       crash_hook 的注入点（不设 = 正常执行）
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.runs import repository
from app.runs.actions import ActionRegistry
from app.runs.fake_provider import FakeProvider
from app.runs.injection import InjectionRegistry
from app.runs.worker import RunWorker


class NoQueryProvider(FakeProvider):
    """无查询协议的供应商：回执照常持久，但对账方查不到（W3 不可确认变体）。"""

    def query(self, request_fingerprint: str):  # type: ignore[override]
        return None


async def main() -> int:
    run_id = uuid.UUID(os.environ["P4_RUN_ID"])
    lease_ttl_s = int(os.environ.get("P4_LEASE_TTL_S", "60"))
    dsn = os.environ["FINTRACE_DATABASE_URL"]
    # 矩阵在隔离 schema 里建 run：asyncpg 不支持 URL 里的 options 参数，
    # 只能用 server_settings 显式设 search_path（否则会连到 public，
    # 表存在但 run 不在那里 —— 表现为永远 claim 不到，静默挂死）。
    connect_args: dict[str, object] = {}
    schema = os.environ.get("P4_SCHEMA")
    if schema:
        connect_args["server_settings"] = {"search_path": f"{schema},public"}
    engine = create_async_engine(dsn, connect_args=connect_args)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    provider_root = os.environ["P4_PROVIDER_DIR"]
    provider = (
        NoQueryProvider(provider_root, run_id=run_id)
        if os.environ.get("P4_NO_QUERY") == "1"
        else FakeProvider(provider_root, run_id=run_id)
    )
    provider_factory = NoQueryProvider if os.environ.get("P4_NO_QUERY") == "1" else FakeProvider
    # 故障注入走进程内侧信道（InjectionRegistry）：矩阵用 P4_INJECT 把注入意图传给
    # 驱动进程，形如 '{"step-0":{"usage_missing":true}}'。**不读 canonical_args** ——
    # 那是参与 hash 与动作身份的可恢复业务参数，掺注入键会污染身份、让公开 POST /runs
    # 能绕过供应商幂等并双扣预算，还会通过 result echo 改变业务 digest。
    injections = InjectionRegistry()
    raw_inject = os.environ.get("P4_INJECT")
    if raw_inject:
        try:
            injections.register_many(run_id, json.loads(raw_inject))
        except ValueError as exc:
            print(f"P4_INJECT 解析失败：{exc}", flush=True)
            return 4
    worker = RunWorker(
        factory,
        registry=ActionRegistry(),
        provider_root=provider_root,
        provider_factory=provider_factory,
        lease_ttl_s=lease_ttl_s,
        heartbeat_interval_s=max(1.0, lease_ttl_s / 3),
        scanner_poll_s=0.05,
        max_attempts=3,
        injections=injections,
    )
    del provider  # 仅用于上面二选一；实际 provider 由 worker 按 run 自建
    deadline = time.monotonic() + float(os.environ.get("P4_CLAIM_TIMEOUT_S", "180"))
    token: int | None = None
    while time.monotonic() < deadline:
        outcome = await repository.claim_run(
            factory, run_id, worker_instance=worker.instance_id, lease_ttl_s=lease_ttl_s
        )
        if outcome is not None:
            token = outcome[0]
            break
        await asyncio.sleep(0.2)
    if token is None:
        print("CLAIM_TIMEOUT", flush=True)
        return 3
    await worker.execute_run(run_id, token)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
