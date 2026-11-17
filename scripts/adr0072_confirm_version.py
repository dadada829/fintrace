"""Explicit isolated operator choice using the product's existing acquisition control."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.acquisition import control
from app.acquisition.contracts import (
    AcquisitionIntent,
    ConfirmRequest,
    DiscoveryResult,
    eligible_candidates,
)
from app.acquisition.repository import get_acquisition
from app.acquisition.runtime import AcquisitionRuntime
from app.acquisition.source_store import SourceStore
from app.config.models import RunsSection
from app.config.settings import EnvSettings
from app.gating.identity import load_principal
from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import DATABASE, save


async def main(args) -> None:
    state = json.loads((args.output / "frozen-request.json").read_bytes())
    if state["database"] != DATABASE or state["candidate"] != candidate():
        raise ValueError("Only this isolated frozen candidate may be confirmed")
    engine = create_async_engine(make_url(EnvSettings().database_url).set(database=DATABASE))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    source = SourceStore(
        ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json",
        state["source_manifest_sha256"],
    )
    runtime = AcquisitionRuntime.from_source(factory, source, runs_config=RunsSection())
    try:
        from sqlalchemy import select

        from app.db.models.acquisition import AcquisitionJob

        async with factory() as session:
            job_id = await session.scalar(
                select(AcquisitionJob.acquisition_id).where(
                    AcquisitionJob.creator == state["creator"],
                    AcquisitionJob.request_id == UUID(state["request"]["request_id"]),
                )
            )
            principal = await load_principal(session, state["principal_id"])
        job = await get_acquisition(factory, job_id, creator=state["creator"])
        discovery = DiscoveryResult.model_validate(job.discovery)
        intent = AcquisitionIntent.model_validate(job.intent)
        choices = eligible_candidates(intent, discovery)
        receipt = args.output / ("confirmation-" + args.candidate_id + "-v1.json")
        if receipt.exists():
            raise ValueError("Confirmation receipt exists; resume the acquisition instead")
        matches = [c for c in choices if c.candidate_id == args.candidate_id]
        if len(matches) != 1:
            raise ValueError("Requested version is not a unique eligible frozen candidate")
        chosen = matches[0]
        result = await control.confirm(
            runtime,
            job.acquisition_id,
            creator=state["creator"],
            principal=principal,
            body=ConfirmRequest(
                request_id=uuid5(NAMESPACE_URL, str(job.acquisition_id) + args.candidate_id),
                expected_version=job.version,
                candidate_id=chosen.candidate_id,
                source_record_sha256=chosen.source_record_sha256,
                reason=args.reason,
            ),
        )
        save(receipt, {"result": result, "candidate": chosen.model_dump(mode="json")})
        print(json.dumps(result))
    finally:
        await runtime.close()
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--reason", required=True)
    asyncio.run(main(parser.parse_args()))
