"""Create an actual isolated preparation and verify its signed operator publication."""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import PreparationSection, RunsSection
from app.config.settings import EnvSettings
from app.diligence.inputs import DiligenceInputs
from app.gating.identity import new_token, upsert_principal
from app.preparation import repository
from app.preparation.catalog import (
    Candidate,
    FileRef,
    MaterialCatalog,
    ProductionRef,
    SourceEnvironmentSpec,
    SourceRegistration,
)
from app.preparation.contracts import PreparationRequest
from app.preparation.handoff import (
    HandoffPayload,
    append_signed_entry,
    public_key_fingerprint,
    read_manifest,
    sign_payload,
)
from app.preparation.mode import coverage
from app.preparation.runtime import PreparationRuntime
from app.runs.isolation import EnvironmentBinding
from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import DATABASE, OUT, PRIVATE, save

CASE = "handoff000725-2023"
OWNER = "adr0074-handoff-owner"
PRODUCT = "adr0074-handoff-product"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def setup():
    out = OUT / CASE
    out.mkdir(parents=True, exist_ok=True)
    catalog = out / "empty-catalog-v1.json"
    save(
        catalog,
        {
            "version": "preparation-catalog-v1",
            "mode": "financial-six-checks-v1",
            "candidates": [],
        },
    )
    key = Ed25519PrivateKey.generate()
    seed = base64.b64encode(
        key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    ).decode()
    public = base64.b64encode(
        key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode()
    (PRIVATE / "handoff-seed.b64").write_text(seed, encoding="ascii")
    save(
        out / "public-key-v1.json",
        {
            "public_key_b64": public,
            "scope": "task-owned isolated operator only; not production trust",
        },
    )
    save(
        out / "access-v1.json",
        {
            "version": "upload-access-v1",
            "entries": [
                {
                    "principal": PRODUCT,
                    "governance_principal_id": OWNER,
                    "token_sha256": hashlib.sha256(new_token().encode()).hexdigest(),
                    "acquire": True,
                }
            ],
        },
    )
    engine = create_async_engine(make_url(EnvSettings().database_url).set(database=DATABASE))
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        async with factory() as session:
            await upsert_principal(
                session,
                principal_id=OWNER,
                display_name="Isolated readonly handoff operator",
                token=new_token(),
                permissions=["create_run", "submit_intent", "view"],
            )
            await session.commit()
        task, created = await repository.create(
            factory,
            owner=OWNER,
            product=PRODUCT,
            request=PreparationRequest(
                request_id=uuid4(), issuer="cn-szse:000725", fiscal_year=2023
            ),
            frozen={
                "catalog_sha256": digest(catalog),
                "access_sha256": digest(out / "access-v1.json"),
                "handoff_public_key_sha256": public_key_fingerprint(public),
            },
            timeout_s=86400,
        )
        if not created:
            raise ValueError("Unexpected preparation replay")
        save(
            out / "preparation-v1.json",
            {
                "preparation_id": str(task.preparation_id),
                "owner": OWNER,
                "product_principal": PRODUCT,
                "frozen": task.frozen,
                "intent": task.intent,
            },
        )
        work = PRIVATE / CASE
        work.mkdir()
        source = ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json"
        state = {
            "version": "acquisition-user-workflow-v1",
            "question": "获取京东方A FY2023年度报告，用于隔离只读交接",
            "mapping": "server preparation identity to stable child request; operator CLI",
            "request": {
                "request_id": str(PreparationRuntime.acquisition_request_id(task.preparation_id)),
                "issuer": {"namespace": "cn-szse", "value": "000725"},
                "fiscal_year": 2023,
                "as_of": task.frozen["as_of"],
            },
            "directory_task_id": str(uuid4()),
            "creator": PRODUCT,
            "principal_id": OWNER,
            "database": DATABASE,
            "source_manifest_sha256": digest(source),
            "candidate": candidate(),
            "expectations": [
                "real preparation-bound child request",
                "new original",
                "parse_only",
                "signed read-only handoff",
            ],
            "sample_role": "additional development handoff case; not independent G1 sample",
        }
        save(work / "frozen-request.json", state)
        save(
            out / "registration-v1.json",
            {
                "registered_at": datetime.now(UTC).isoformat(),
                "issuer": "cn-szse:000725",
                "fiscal_year": 2023,
                "role": state["sample_role"],
                "preparation_id": str(task.preparation_id),
                "acquisition_request_id": state["request"]["request_id"],
                "candidate": candidate(),
                "production_enabled": False,
            },
        )
    finally:
        await engine.dispose()
    command = [
        sys.executable,
        str(ROOT / "scripts/acquisition_workflow_probe.py"),
        "--manifest",
        str(source),
        "--sha256",
        digest(source),
        "--database-record",
        str(OUT / "database-record-v1.json"),
        "--issuer-record",
        str(ROOT / "backend/var/acquisition-20261108/workflow-000725-g1-v1/issuer.json"),
        "--output",
        str(work),
        "--namespace",
        "cn-szse",
        "--code",
        "000725",
        "--year",
        "2023",
    ]
    with (
        (PRIVATE / f"{CASE}-acquire-v1.log").open("x", encoding="utf-8") as stdout,
        (PRIVATE / f"{CASE}-acquire-v1.err").open("x", encoding="utf-8") as stderr,
    ):
        result = await asyncio.to_thread(
            subprocess.run, command, cwd=ROOT, stdout=stdout, stderr=stderr, check=False
        )
    save(out / "acquisition-process-v1.json", {"exit_code": result.returncode})
    print(f"Actual preparation-bound acquisition exited {result.returncode}", flush=True)


async def verify():
    out = OUT / CASE
    state = json.loads((out / "preparation-v1.json").read_bytes())
    consumer = json.loads((PRIVATE / CASE / "consumer-v1.json").read_bytes())
    inputs_path = out / "inputs-v1.json"
    inputs = DiligenceInputs.model_validate_json(inputs_path.read_bytes())
    binding = EnvironmentBinding.model_validate_json((OUT / "reader-binding-v1.json").read_bytes())
    reader_url = json.loads((PRIVATE / "readonly-connection.json").read_bytes())["url"]
    os.environ["ADR0072_HANDOFF_READONLY_DSN"] = reader_url
    public = json.loads((out / "public-key-v1.json").read_bytes())["public_key_b64"]
    prep_id = UUID(state["preparation_id"])
    doc = inputs.target.snapshot.analysis.documents[0]
    job = consumer["fact_job"]
    acquired = [json.loads(p.read_bytes()) for p in (PRIVATE / CASE).glob("result-*.json")]
    if len(acquired) != 1 or acquired[0]["stage"] != "completed":
        raise ValueError("No unique successful preparation-bound acquisition")
    source = SourceRegistration(
        environments=(
            SourceEnvironmentSpec(
                binding=binding,
                dsn_env="ADR0072_HANDOFF_READONLY_DSN",
                parser_versions={doc.doc_id: doc.parser_version},
            ),
        ),
        snapshot_binding=binding.fingerprint,
    )
    material = Candidate(
        candidate_id=f"handoff-{prep_id}",
        issuer="cn-szse:000725",
        subject_name="京东方A",
        fiscal_year=2023,
        target_end=date(2023, 12, 31),
        available_at=datetime.fromisoformat(state["frozen"]["as_of"]),
        inputs=FileRef(path="inputs-v1.json", sha256=digest(inputs_path)),
        sources=source,
        production_jobs={
            doc.doc_id: ProductionRef(
                job_id=UUID(job["job_id"]),
                producer_version=job["producer_version"],
                producer_sha256=job["producer_sha256"],
            )
        },
    )
    payload = HandoffPayload(
        batch_id="adr0072-readonly-20261117",
        preparation_id=prep_id,
        acquisition_id=UUID(acquired[0]["acquisition_id"]),
        acquisition_request_id=PreparationRuntime.acquisition_request_id(prep_id),
        doc_id=doc.doc_id,
        file_sha256=doc.file_sha256,
        fact_job_id=UUID(job["job_id"]),
        producer_version=job["producer_version"],
        producer_sha256=job["producer_sha256"],
        source_snapshot_sha256=job["source_snapshot_sha256"],
        readonly_binding_fingerprint=binding.fingerprint,
        candidate=material,
        issued_at=datetime.now(UTC),
    )
    manifest = out / "readonly-handoffs-v1.jsonl"
    append_signed_entry(
        manifest,
        sign_payload(payload, (PRIVATE / "handoff-seed.b64").read_text()),
        public,
    )
    read_manifest(manifest, public)
    engine = create_async_engine(make_url(EnvSettings().database_url).set(database=DATABASE))
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    catalog = MaterialCatalog(out / "empty-catalog-v1.json", digest(out / "empty-catalog-v1.json"))
    catalog.load()
    runtime = PreparationRuntime(
        factory,
        factory,
        catalog=catalog,
        access_file=out / "access-v1.json",
        access_sha256=digest(out / "access-v1.json"),
        runs_config=RunsSection(),
        config=PreparationSection(),
        handoff_path=manifest,
        handoff_public_key_b64=public,
    )
    try:
        async with factory() as session:
            task = await repository.current(session, prep_id, OWNER)
        value = {
            "acquisition": {"acquisition_id": acquired[0]["acquisition_id"]},
            "fact_job_id": job["job_id"],
        }
        accepted = await runtime._validate_handoff(task, value)
        if accepted is None:
            raise ValueError("Product handoff verifier did not accept the signed publication")
        reason, sources = await runtime._production(accepted)
        if reason is not None:
            raise ValueError(f"Published fact production is not readable: {reason}")
        from app.diligence.snapshot import read_snapshot

        read = await read_snapshot(
            accepted.snapshot_source.factory,
            binding=binding,
            analysis=accepted.analysis,
            parser_version=doc.parser_version,
            decimal_policy=inputs.policy.equations.decimal,
            resources=inputs.resources,
        )
        if read.artifact != inputs.target:
            raise ValueError("Product readback differs from the signed candidate inputs")
        save(
            out / "handoff-result-v1.json",
            {
                "preparation_id": str(prep_id),
                "acquisition_id": acquired[0]["acquisition_id"],
                "doc_id": str(doc.doc_id),
                "file_sha256": doc.file_sha256,
                "fact_job_id": job["job_id"],
                "readonly_binding_fingerprint": binding.fingerprint,
                "signature_verified": True,
                "product_handoff_verifier_accepted": True,
                "production_identity_readback": sources,
                "snapshot_exact_readback": True,
                "coverage": coverage(inputs, date(2023, 12, 31)),
                "six_checks_acceptance_claimed": False,
                "production_enabled": False,
            },
        )
        print(
            "Signed isolated handoff accepted by actual preparation "
            "verifier; snapshot matches exactly."
        )
    finally:
        await catalog.close()
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["setup", "verify"])
    args = parser.parse_args()
    asyncio.run(setup() if args.operation == "setup" else verify())


if __name__ == "__main__":
    main()
