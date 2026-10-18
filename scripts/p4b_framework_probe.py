"""P4-B 框架比较探针：共用现有 PG 动作协议，比较三种编排方式。

这是隔离的选型试验；注入 Python 异常不替代正式强制终止门，不启用生产 P4-B。
依赖仅从 --packages 指定的隔离目录加载，供应商只使用持久假供应商。
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.metadata as metadata
import json
import operator
import selectors
import sys
import time
import uuid
from pathlib import Path
from typing import Annotated, Any, TypedDict

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))


class ProbeState(TypedDict):
    completed: Annotated[list[str], operator.add]


class InjectedFailureError(RuntimeError):
    """业务结果已提交、节点尚未返回时的明确故障注入。"""


async def run_case(
    factory: Any, schema: str, dsn: str, root: Path, engine: str, scenario: str
) -> dict:
    from sqlalchemy import text

    from app.db.models.runs import RunStatus, StepStatus
    from app.runs import repository as repo
    from app.runs.actions import (
        ActionRegistry,
        NoopAction,
        OutcomeKind,
        registry_version,
        request_fingerprint,
    )
    from app.runs.digest import digest_hex
    from app.runs.fake_provider import FakeProvider

    action = NoopAction()
    amounts = (2, 3, 0 if scenario == "zero_reserve" else 1)
    expected_tokens = str(sum(amounts))
    run = await repo.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repo.PlanStep(
                logical_step_id=name,
                operation=action.operation,
                canonical_args={"name": name, "max_tokens": amount, "actual_tokens": amount},
            )
            for name, amount in zip(("a", "b", "join"), amounts, strict=True)
        ],
        budget_limits={"tokens": "100", "tool_calls": "10", "replans": "0"},
        execution_config={"action_registry_version": registry_version(ActionRegistry())},
    )
    provider = FakeProvider(root, run_id=run.run_id)
    owner = "p4b-framework-probe"
    claim = await repo.claim_run(factory, run.run_id, worker_instance=owner, lease_ttl_s=120)
    if claim is None:
        raise RuntimeError("隔离 run 领取失败")
    token = claim[0]
    ownership = {"worker_instance": owner, "fencing_token": token}
    entries = dict.fromkeys(("a", "b", "join"), 0)
    injected = False
    parallel_arrivals: set[str] = set()
    parallel_ready = asyncio.Event()

    async def execute(name: str) -> None:
        nonlocal injected
        entries[name] += 1
        steps = await repo.list_steps(factory, run.run_id)
        step = next(item for item in steps if item.logical_step_id == name)
        if step.status is StepStatus.SUCCEEDED:
            return  # 完成动作的去重由现有 PG 协议提供，各引擎共用这一防线。
        if name == "join" and not all(s.status is StepStatus.SUCCEEDED for s in steps[:2]):
            raise RuntimeError("join 提前执行")
        await repo.start_step(factory, run.run_id, step.step_id, **ownership)
        ref = repo.make_ref(step.step_id, step.attempt, uuid.uuid4().hex)
        await repo.reserve_budget(
            factory,
            run.run_id,
            ref=ref,
            reservations=action.estimate_worst_case(step.canonical_args),
            **ownership,
        )
        # 探针使用各 run 独立的稳定逻辑动作指纹；不消费真实服务。
        fingerprint = request_fingerprint(
            run_id=str(run.run_id),
            logical_step_id=name,
            operation=step.operation,
            canonical_args=step.canonical_args,
            canonicalization_version=step.canonicalization_version,
            canonical_args_sha256=step.canonical_args_sha256,
        )
        await repo.record_dispatch_intent(
            factory,
            run.run_id,
            step.step_id,
            attempt=step.attempt,
            ref=ref,
            request_fingerprint={"sha256": fingerprint},
            **ownership,
        )
        if scenario == "parallel_join" and name in {"a", "b"}:
            parallel_arrivals.add(name)
            if len(parallel_arrivals) == 2:
                parallel_ready.set()
            await asyncio.wait_for(parallel_ready.wait(), timeout=10)
        outcome = await action.execute(
            canonical_args=step.canonical_args,
            fingerprint=fingerprint,
            provider=provider,
        )
        if outcome.kind is not OutcomeKind.SUCCEEDED:
            raise RuntimeError(f"假动作未成功：{outcome.kind}")
        await repo.settle_and_succeed(
            factory,
            run.run_id,
            step.step_id,
            ref=ref,
            usage=outcome.usage,
            result=outcome.result,
            **ownership,
        )
        if scenario == "commit_then_node_failure" and name == "a" and not injected:
            injected = True
            raise InjectedFailureError("PG 已提交、框架节点尚未返回")

    async def native() -> None:
        steps = await repo.list_steps(factory, run.run_id)
        remaining = [s.logical_step_id for s in steps if s.status is not StepStatus.SUCCEEDED]
        if scenario == "parallel_join":
            async with asyncio.TaskGroup() as group:
                for name in ("a", "b"):
                    if name in remaining:
                        group.create_task(execute(name))
            await execute("join")
        else:
            for name in remaining:
                await execute(name)

    started = time.perf_counter()
    checkpoint_rows = 0
    if engine == "native":
        try:
            await native()
        except InjectedFailureError:
            await native()
    else:
        from langgraph.graph import END, START, StateGraph

        def build(saver: Any = None) -> Any:
            graph = StateGraph(ProbeState)

            def node(name: str) -> Any:
                async def invoke(state: ProbeState) -> dict:
                    await execute(name)
                    return {"completed": [name]}

                return invoke

            for name in entries:
                graph.add_node(name, node(name))
            if scenario == "parallel_join":
                graph.add_edge(START, "a")
                graph.add_edge(START, "b")
                graph.add_edge(["a", "b"], "join")
            else:
                graph.add_edge(START, "a")
                graph.add_edge("a", "b")
                graph.add_edge("b", "join")
            graph.add_edge("join", END)
            return graph.compile(checkpointer=saver)

        async def invoke(graph: Any, persisted: bool) -> None:
            config = {"configurable": {"thread_id": str(run.run_id)}}
            durability = {"durability": "sync"} if persisted else {}
            try:
                await graph.ainvoke({"completed": []}, config, **durability)
            except InjectedFailureError:
                await graph.ainvoke(None if persisted else {"completed": []}, config, **durability)

        if engine == "langgraph_pg":
            import psycopg
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            from psycopg.rows import dict_row

            async with await psycopg.AsyncConnection.connect(
                dsn,
                autocommit=True,
                row_factory=dict_row,
                options=f"-csearch_path={schema},public",
            ) as connection:
                saver = AsyncPostgresSaver(connection)
                await saver.setup()
                await invoke(build(saver), True)
            async with factory() as session:
                checkpoint_rows = await session.scalar(
                    text("SELECT count(*) FROM checkpoints WHERE thread_id=:id"),
                    {"id": str(run.run_id)},
                )
        else:
            await invoke(build(), False)
    elapsed = (time.perf_counter() - started) * 1000
    final = await repo.get_run(factory, run.run_id)
    steps = await repo.list_steps(factory, run.run_id)
    events = await repo.list_events(factory, run.run_id, after=0)
    passed = (
        final.status is RunStatus.SUCCEEDED
        and provider.count() == 3
        and final.budget_snapshot["tokens"]["spent"] == expected_tokens
        and final.budget_snapshot["tool_calls"]["spent"] == "3"
        and [e.event_id for e in events] == list(range(1, final.event_seq + 1))
    )
    if not passed:
        raise RuntimeError(f"结果/预算/事件不一致：{engine}/{scenario}")
    return {
        "engine": engine,
        "scenario": scenario,
        "passed": passed,
        "digest": digest_hex(final, steps),
        "provider_sends": provider.count(),
        "spent_tokens": expected_tokens,
        "spent_tool_calls": "3",
        "node_entries": entries,
        "checkpoint_rows": checkpoint_rows,
        "parallel_barrier_members": sorted(parallel_arrivals),
        "elapsed_ms": round(elapsed, 3),
    }


async def compare(args: argparse.Namespace, original_packages: dict[str, str]) -> dict:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.config.settings import EnvSettings
    from app.db.base import Base
    from app.errors import RunStateConflictError

    url = EnvSettings(_env_file=BACKEND / ".env").database_url
    schema = "p4b_framework_" + uuid.uuid4().hex
    admin = create_engine(url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    results = []
    zero_diagnostic: dict[str, Any] = {}
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda c: Base.metadata.create_all(c, checkfirst=False))
        for scenario in ("serial", "parallel_join", "commit_then_node_failure"):
            for mode in ("native", "langgraph_only", "langgraph_pg"):
                results.append(await run_case(factory, schema, dsn, args.workdir, mode, scenario))
            digests = {r["digest"] for r in results if r["scenario"] == scenario}
            if len(digests) != 1:
                raise RuntimeError(f"引擎之间结果 digest 不一致：{scenario}")
        try:
            await run_case(factory, schema, dsn, args.workdir, "native", "zero_reserve")
        except RunStateConflictError as exc:
            zero_diagnostic = {"reproduced": True, "error": str(exc)}
        else:
            zero_diagnostic = {"reproduced": False}
    finally:
        await engine.dispose()

        def drop() -> None:
            with admin.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout='5s'"))
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))

        try:
            await asyncio.to_thread(drop)
        finally:
            admin.dispose()
    isolated = {
        d.metadata["Name"].lower().replace("_", "-"): d.version
        for d in metadata.distributions(path=[str(args.packages)])
    }
    return {
        "kind": "isolated_framework_probe",
        "production_p4b_enabled": False,
        "real_model_calls": 0,
        "python": sys.version,
        "event_loop": type(asyncio.get_running_loop()).__name__,
        "schema_cleaned": schema,
        "results": results,
        "zero_reserve_diagnostic": zero_diagnostic,
        "isolated_packages": isolated,
        "not_in_project_environment": sorted(set(isolated) - set(original_packages)),
        "different_versions": {
            name: {"project": original_packages[name], "isolated": version}
            for name, version in isolated.items()
            if name in original_packages and original_packages[name] != version
        },
        "limits": [
            "每种引擎每种场景仅一次，不据此排名性能",
            "异常注入不替代真实进程终止",
            "未实现完整 P4-B、审批或计量适配",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--workdir", type=Path, default=BACKEND / "var/p4b-framework-probe/provider"
    )
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("证据路径已存在，请指定新的 --output")
    original = {
        d.metadata["Name"].lower().replace("_", "-"): d.version for d in metadata.distributions()
    }
    sys.path.insert(0, str(args.packages.resolve()))
    # psycopg 的异步接口在 Windows 下要求 SelectorEventLoop；仅调整探针进程。
    loop_factory = (
        (lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
        if sys.platform == "win32"
        else None
    )
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        result = runner.run(compare(args, original))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"passed": len(result["results"]), "real_model_calls": 0, "output": str(args.output)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
