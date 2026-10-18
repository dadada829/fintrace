"""Independent zero-model worker for an existing run in an owned test schema only."""

import argparse
import asyncio
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.diligence.action import DiligenceAction
from app.diligence.store import load_inputs
from app.runs import repository
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from scripts.p5_local_probe import _require_owned


async def execute(args):
    _require_owned(args.schema)
    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": args.schema + ",public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    registry = ActionRegistry([DiligenceAction()])
    worker = RunWorker(
        factory, registry=registry, provider_root=str(args.provider_root), workflow_enabled=True
    )
    try:
        run = await repository.get_run(factory, args.run_id)
        if run.execution_config.get("workflow_business_mode") != "diligence-v2":
            raise ValueError("Probe only accepts P5 business runs")
        async with factory() as session:
            inputs = await load_inputs(session, run.execution_config["diligence_input_sha256"])
            if inputs.attribution is not None:
                raise ValueError("Probe refuses all online model capabilities")
        claimed = await repository.claim_run(
            factory,
            args.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=6,
            include_workflows=True,
        )
        if claimed is None:
            raise ValueError("Probe could not acquire a natural lease")
        await worker.execute_run(args.run_id, claimed[0])
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--run-id", required=True, type=UUID)
    parser.add_argument("--provider-root", required=True, type=Path)
    asyncio.run(execute(parser.parse_args()))


if __name__ == "__main__":
    main()
