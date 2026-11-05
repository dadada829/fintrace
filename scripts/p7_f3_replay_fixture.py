"""P7 F3 回放工程夹具：冻结水位 >2000 事件与失败后成功的多次尝试。

**这是合成历史，不是真实 P5 业务运行。** 事件写入真实 `run_events` 表，回放页面与
API 读取的是真实持久记录；但 run、步骤与事件由本夹具构造，仅用于验证分页边界、
尝试重建和只读浏览；不得计入真实业务/holdout 成绩。

用法：
    python scripts/p7_f3_replay_fixture.py create --manifest M
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models.runs import Run, RunStatus, RunStep, StepStatus
from app.runs import repository


def _manifest(path: str) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = manifest.get("schema", "")
    if not isinstance(schema, str) or not schema.startswith("p7_fe_dev_"):
        raise SystemExit(f"拒绝操作非本工具自有的 schema：{schema!r}")
    return manifest


async def _create(manifest_path: str) -> None:
    manifest = _manifest(manifest_path)
    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{manifest['schema']},public"}},
    )
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

        async def set_owner(session, run: Run) -> None:
            run.principal_id = "fe-owner"

        run = await repository.create_run(
            factory,
            kind="governed_tools",
            plan=[
                repository.PlanStep(
                    logical_step_id="fixture/attempts",
                    operation="fake.noop@1",
                    canonical_args={"x": 1},
                )
            ],
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": "p7-f3-replay-fixture-v1"},
            on_create=set_owner,
        )
        async with factory() as session:
            current = await session.get(Run, run.run_id, with_for_update=True)
            if current is None:
                raise SystemExit("夹具 run 创建失败")
            step = await session.scalar(
                select(RunStep).where(RunStep.run_id == run.run_id).order_by(RunStep.step_seq)
            )
            if step is None:
                raise SystemExit("夹具步骤创建失败")
            payload = {
                "step_id": str(step.step_id),
                "step_seq": step.step_seq,
                "logical_step_id": step.logical_step_id,
            }
            repository.append_event(session, current, "step_started", {**payload, "attempt": 1})
            repository.append_event(
                session,
                current,
                "dispatch_intent",
                {"step_id": str(step.step_id), "attempt": 1, "ref": "fixture-ref-1"},
            )
            repository.append_event(
                session,
                current,
                "step_retry_scheduled",
                {**payload, "attempt": 2, "error": "fixture transient failure"},
            )
            repository.append_event(session, current, "step_started", {**payload, "attempt": 2})
            repository.append_event(
                session,
                current,
                "step_succeeded",
                {**payload, "attempt": 2},
            )
            for index in range(2100):
                repository.append_event(
                    session,
                    current,
                    "workflow_progress",
                    {"fixture": "bulk", "index": index, "phase": "state_executor"},
                )
            repository.append_event(session, current, "run_succeeded", {"fixture": "bulk"})
            current.status = RunStatus.SUCCEEDED
            current.finished_at = datetime.now(UTC)
            step.status = StepStatus.SUCCEEDED
            step.attempt = 2
            step.finished_at = datetime.now(UTC)
            await session.commit()
            watermark = current.event_seq
        manifest.setdefault("fixture_runs", {})["synthetic_replay"] = {
            "run_id": str(run.run_id),
            "event_watermark": watermark,
            "note": "合成历史：仅用于冻结水位分页与多次尝试工程验证",
        }
        Path(manifest_path).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "run_id": str(run.run_id),
                    "event_watermark": watermark,
                    "synthetic": True,
                },
                ensure_ascii=False,
            )
        )
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--manifest", required=True)
    args = parser.parse_args()
    if args.command == "create":
        asyncio.run(_create(args.manifest))
    else:  # pragma: no cover
        raise SystemExit("未知命令")


if __name__ == "__main__":
    main()
