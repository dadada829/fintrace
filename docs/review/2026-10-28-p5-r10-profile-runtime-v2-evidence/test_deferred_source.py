"""用首份真实成功作业验证异步deferred字段失败及显式加载修复；只读。"""

# ruff: noqa: S101
import asyncio
import hashlib
import importlib.util
import json
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import MissingGreenlet
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("runtime_v2", BASE / "runtime_v2.py")
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def registered_inputs():
    resources = json.loads((runtime.PRIVATE / "runtime-resources.json").read_bytes())
    plan = json.loads((runtime.BASE / "environment-plan.json").read_bytes())
    checkpoint = (
        json.loads((runtime.PRIVATE / "job-000.json").read_bytes())
        if (runtime.PRIVATE / "job-000.json").exists()
        else json.loads(
            Path(
                "D:/fintrace-engineering/p5-r10-profile-runtime-20261028/execution/backend/var/"
                "p5-r10-profile-runtime-20261028/job-000.json"
            ).read_bytes()
        )
    )
    return resources, plan, checkpoint


async def read_source(fixed, registered):
    resources, plan, checkpoint = registered
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessions() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            assert tuple(identity) == (plan["database"], plan["reader"], "on")
            job_id = UUID(checkpoint["job_id"])
            if fixed:
                job = await runtime.load_source_job(session, job_id)
                assert "source_data" not in inspect(job).unloaded
                assert hashlib.sha256(bytes(job.source_data)).hexdigest() == checkpoint["sha256"]
                assert str(job.status) == "succeeded"
            else:
                job = await session.get(runtime.IngestJob, job_id)
                assert "source_data" in inspect(job).unloaded
                with pytest.raises(MissingGreenlet):
                    bytes(job.source_data)
    finally:
        await engine.dispose()


def test_actual_successful_job_reproduces_legacy_implicit_io_failure():
    asyncio.run(read_source(False, registered_inputs()))


def test_explicit_deferred_load_reads_actual_original_bytes():
    asyncio.run(read_source(True, registered_inputs()))
