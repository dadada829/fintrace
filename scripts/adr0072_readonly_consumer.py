"""Publish a task-owned read-only snapshot and consume the same acquired original through P5."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
from datetime import date
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models.ingest import Document
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence, render_diligence
from app.diligence.contracts import AnalysisPeriod, AnalysisScope, DocumentRef
from app.diligence.creation import create_diligence
from app.diligence.input_access import set_input_grant
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.diligence.store import published_report, register_inputs
from app.errors import NotFoundError
from app.gating.identity import load_principal, new_token, upsert_principal
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.isolation import (
    EnvironmentBinding,
    snapshot_environment,
    verify_environment,
)
from app.runs.worker import RunWorker
from app.workflow import repository as workflow
from scripts.adr0072_gate_closure import DATABASE, OUT, PRIVATE, save

READ_DATABASE = "fintrace_acq_read_20261117"
ROLE = "adr0072_reader_20261117"


def publish() -> None:
    if (PRIVATE / "readonly-connection.json").exists():
        raise ValueError("Read-only publication already exists; resume consumption instead")
    url = make_url(EnvSettings().database_url).set(drivername="postgresql+psycopg")
    password = secrets.token_urlsafe(36)
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            if conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname=:db"),
                {"db": READ_DATABASE},
            ):
                raise ValueError("Read-only target exists without receipt; inspect before resuming")
            conn.execute(text(f'CREATE DATABASE "{READ_DATABASE}" TEMPLATE "{DATABASE}"'))
            # Generated password is constrained to URL-safe ASCII and never logged.
            conn.execute(
                text(
                    f"CREATE ROLE {ROLE} LOGIN PASSWORD '{password}' "
                    "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                )
            )
            conn.execute(
                text(
                    f"ALTER ROLE {ROLE} IN DATABASE {READ_DATABASE} "
                    "SET default_transaction_read_only=on"
                )
            )
            conn.execute(
                text(f"ALTER ROLE {ROLE} IN DATABASE {READ_DATABASE} SET search_path=public,fts")
            )
    finally:
        admin.dispose()
    target = create_engine(url.set(database=READ_DATABASE))
    try:
        with target.begin() as conn:
            conn.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
            conn.execute(text(f"GRANT CONNECT ON DATABASE {READ_DATABASE} TO {ROLE}"))
            conn.execute(text(f"GRANT USAGE ON SCHEMA public,fts TO {ROLE}"))
            conn.execute(text(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {ROLE}"))
    finally:
        target.dispose()
    reader = url.set(
        drivername="postgresql+asyncpg",
        database=READ_DATABASE,
        username=ROLE,
        password=password,
    )
    save(
        PRIVATE / "readonly-connection.json",
        {"url": reader.render_as_string(hide_password=False)},
    )
    print(
        "Published isolated database copy with a restricted reader; credentials stored privately."
    )


async def consume(args) -> None:
    out = OUT / args.code
    out.mkdir(parents=True, exist_ok=True)
    consumer = json.loads(args.consumer.read_bytes())
    if consumer["model_requests"] != 0:
        raise ValueError("Consumer unexpectedly used models")
    reader_url = json.loads((PRIVATE / "readonly-connection.json").read_bytes())["url"]
    reader_engine = create_async_engine(reader_url)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    destination_engine = create_async_engine(
        make_url(EnvSettings().database_url).set(database=DATABASE)
    )
    destination = async_sessionmaker(destination_engine, expire_on_commit=False, autoflush=False)
    try:
        actual = await snapshot_environment(
            reader,
            schema_name="public",
            forbidden_databases=["postgres"],
            max_rows_per_table=1000000,
        )
        binding = EnvironmentBinding(
            **actual, forbidden_databases=["postgres"], max_rows_per_table=1000000
        )
        path = OUT / "reader-binding-v1.json"
        if path.exists():
            old = EnvironmentBinding.model_validate_json(path.read_bytes())
            if binding != old:
                raise ValueError("Published environment changed; refuse stale binding")
        else:
            save(path, binding.model_dump(mode="json"))
        async with reader() as session:
            doc = await session.get(Document, UUID(consumer["doc_id"]))
            if doc is None or doc.file_hash != consumer["source_sha256"]:
                raise ValueError("Publication does not contain the acquired original")
        fact_job = consumer["fact_job"]
        if fact_job["status"] != "succeeded":
            raise ValueError("No successful fact production")
        policy_raw = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
        policy_raw["revenue_metric"] = "total_revenue"
        policy_raw["information_cutoff"] = "2026-11-17"
        policy_raw["threshold_basis"] = (
            "ADR0072 isolated G2 deterministic degraded report; inherited equation tolerances; "
            "total_revenue matches the official Chinese statement. "
            "No new thresholds/profile/review receipts."
        )
        policy = BusinessPolicy.model_validate(policy_raw)
        resources = ResourcePolicy(
            profile="adr0072-isolated-acquired-report-v1",
            basis=(
                (
                    "One acquired CNINFO annual report, source file cap 32MiB; "
                    "bounded 1000 facts / 1MiB text / 4MiB artifacts; "
                    "deterministic zero-model G2 only"
                ),
            ),
            max_documents=1,
            max_peer_documents=0,
            max_facts=1000,
            max_original_bytes=33554432,
            max_text_bytes=1048576,
            max_snapshot_bytes=4194304,
            max_report_bytes=4194304,
            max_hypotheses=128,
            max_states=32,
            max_actions=128,
            max_repairs=2,
            sql_timeout_ms=60000,
            compute_timeout_ms=60000,
            cancellation_batch=1,
        )
        analysis = AnalysisScope(
            entity_id=UUID(fact_job["entity_id"]),
            scope="consolidated",
            currency="CNY",
            periods=(
                AnalysisPeriod(
                    kind="duration",
                    start=date(args.year, 1, 1),
                    end=date(args.year, 12, 31),
                ),
                AnalysisPeriod(kind="point_in_time", start=None, end=date(args.year, 12, 31)),
            ),
            documents=(
                DocumentRef(
                    doc_id=doc.doc_id,
                    file_sha256=doc.file_hash,
                    version=doc.version,
                    source_kind=str(doc.source_kind),
                    original_bytes=doc.byte_size,
                    parser_version="0.1.0",
                ),
            ),
        )
        snapshot = await read_snapshot(
            reader,
            binding=binding,
            analysis=analysis,
            parser_version="0.1.0",
            decimal_policy=policy.equations.decimal,
            resources=resources,
        )
        inputs = DiligenceInputs(
            schema_version="p5-diligence-inputs-v3",
            target=snapshot.artifact,
            policy=policy,
            resources=resources,
        )
        profile_sources = ProfileSourceContext(
            environments={
                binding.fingerprint: ProfileSourceEnvironment(
                    reader, binding, {doc.doc_id: "0.1.0"}
                )
            },
            approved_bundle_hashes=frozenset(),
            approved_review_hashes=frozenset(),
            evidence={},
        )

        def exact_save(path, payload):
            if path.exists():
                if json.loads(path.read_bytes()) != payload:
                    raise ValueError(f"Immutable evidence changed: {path.name}")
            else:
                save(path, payload)

        exact_save(out / "snapshot-v1.json", snapshot.artifact.model_dump(mode="json"))
        exact_save(out / "inputs-v1.json", inputs.model_dump(mode="json"))
        offline = analyze_diligence(inputs)
        rendered = render_diligence(offline)
        if not (out / "report-v1.md").exists():
            with (out / "report-v1.md").open("x", encoding="utf-8") as stream:
                stream.write(rendered.markdown)
        exact_save(out / "report-v1.json", offline.model_dump(mode="json"))
        async with destination() as session:
            if await session.get(PromptTemplate, (DEFAULT_TEMPLATE_ID, 1)) is None:
                session.add(
                    PromptTemplate(
                        template_id=DEFAULT_TEMPLATE_ID,
                        version=1,
                        content=DEFAULT_TEMPLATE,
                        content_sha256=hashlib.sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
                        variables=["task", "subject", "periods", "documents"],
                        active=True,
                    )
                )
            digest = await register_inputs(
                session,
                inputs,
                prepared_by="adr0072-isolated-operator",
                profile_sources=profile_sources,
            )
            await session.commit()
        registry = ActionRegistry([DiligenceAction()])
        async with destination() as session:
            principal = await load_principal(session, "adr0072-g2-owner")
            if principal is None:
                principal = await upsert_principal(
                    session,
                    principal_id="adr0072-g2-owner",
                    display_name="Isolated G2 operator",
                    token=new_token(),
                    permissions=[
                        "view",
                        "create_run",
                        "view_run",
                        "view_report_content",
                    ],
                )
                await session.commit()
        run_request_id = uuid5(NAMESPACE_URL, "adr0072-g2:" + digest)

        async def create():
            return await create_diligence(
                destination,
                input_sha256=digest,
                request_id=run_request_id,
                namespace="adr0072-g2-" + args.code,
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
                execution_config={"action_registry_version": registry_version(registry)},
                creator=principal,
            )

        # Only this trusted operator CLI issues the isolated grant; neither Web nor worker does.
        async with destination() as session:
            from app.db.models.diligence import DiligenceInputGrant

            existing_grant = await session.get(
                DiligenceInputGrant, (digest, principal.principal_id)
            )
        missing_grant_rejected = False
        if existing_grant is None:
            try:
                await create()
            except NotFoundError:
                missing_grant_rejected = True
            if not missing_grant_rejected:
                raise ValueError("Unapproved input created a run")
            async with destination() as session:
                await set_input_grant(
                    session,
                    input_sha256=digest,
                    principal_id=principal.principal_id,
                    budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
                    granted_by="adr0072-isolated-operator-cli",
                )
                await session.commit()
        run = await create()
        exact_save(
            out / "run-intent-v1.json",
            {"run_id": str(run.run_id), "inputs_sha256": digest},
        )
        worker = RunWorker(
            destination,
            registry=registry,
            workflow_enabled=True,
            provider_root=str(PRIVATE / "p5-provider"),
        )
        claim = await core.claim_run(
            destination,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        if claim is None:
            if (await core.get_run(destination, run.run_id)).status.value != "succeeded":
                raise ValueError("Could not claim real P5 run")
        else:
            await worker.execute_run(run.run_id, claim[0])
        progress = await workflow.load_progress(destination, run.run_id)
        exact_save(out / "progress-v1.json", progress)
        async with destination() as session:
            publication = await published_report(session, run.run_id)
            costs = await session.scalar(
                text("SELECT count(*) FROM budget_ledger WHERE run_id=:id"),
                {"id": run.run_id},
            )
        exact_save(out / "publication-v1.json", publication)
        await verify_environment(reader, binding)
        result = {
            "database": DATABASE,
            "readonly_database": READ_DATABASE,
            "run_id": str(run.run_id),
            "doc_id": str(doc.doc_id),
            "original_sha256": doc.file_hash,
            "binding_fingerprint": binding.fingerprint,
            "source_fact_job": fact_job,
            "snapshot_sha256": snapshot.artifact.snapshot_sha256,
            "input_sha256": digest,
            "read_snapshot_facts": len(snapshot.artifact.snapshot.facts),
            "snapshot_gaps": len(snapshot.artifact.snapshot.gaps),
            "report_status": offline.status,
            "rules": len(offline.rules),
            "unassessed": sum(r.outcome == "unassessed" for r in offline.rules),
            "citations": len(offline.citations),
            "unbound_occurrences": rendered.unbound_occurrences,
            "states_passed": sum(s["status"] == "passed" for s in progress["states"]),
            "published_matches_offline": publication["report"] == offline.model_dump(mode="json"),
            "budget_ledger": costs,
            "model_calls": 0,
            "production_enabled": False,
            "p7_authenticated_create_tested": False,
            "p7_transactional_admission_tested": True,
            "missing_grant_rejected_before_operator_grant": missing_grant_rejected,
            "six_checks_acceptance_claimed": False,
        }
        save(out / "p5-result-v1.json", result)
        print(json.dumps({k: v for k, v in result.items() if k != "source_fact_job"}))
    finally:
        await reader_engine.dispose()
        await destination_engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["publish", "consume"])
    parser.add_argument("--consumer", type=Path)
    parser.add_argument("--code", default="000725")
    parser.add_argument("--year", type=int, default=2024)
    args = parser.parse_args()
    if args.operation == "publish":
        publish()
    else:
        asyncio.run(consume(args))


if __name__ == "__main__":
    main()
