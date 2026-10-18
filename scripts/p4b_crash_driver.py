"""P4-B 独立 worker 驱动，仅消费已创建的协议夹具运行。"""

from __future__ import annotations

import asyncio
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.runs import repository
from app.runs.worker import RunWorker


async def main() -> None:
    engine = create_async_engine(
        os.environ["FINTRACE_DATABASE_URL"],
        connect_args={
            "server_settings": {"search_path": os.environ["P4B_WRITE_SCHEMA"] + ",public"}
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    run_id = uuid.UUID(os.environ["P4B_RUN_ID"])
    worker = RunWorker(
        factory, provider_root=os.environ["P4B_PROVIDER_ROOT"], workflow_enabled=True
    )
    try:
        run = await repository.get_run(factory, run_id)
        if run.execution_config.get("workflow_business_mode") != "fixture":
            raise ValueError("驱动只允许假业务运行")
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            run = await repository.get_run(factory, run_id)
            if run.status in repository.TERMINAL_RUN:
                return
            claim = await repository.claim_run(
                factory,
                run_id,
                worker_instance=worker.instance_id,
                lease_ttl_s=60,
                include_workflows=True,
            )
            if claim is not None:
                await worker.execute_run(run_id, claim[0])
                return
            await asyncio.sleep(0.2)
        raise RuntimeError("等待自然 lease 到期超时")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    Path(os.environ["P4B_PID_FILE"]).write_text(str(os.getpid()), encoding="ascii")
    asyncio.run(main())
