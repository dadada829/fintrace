"""Read real B3 sources through P5 snapshots and report projections, without publishing."""

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.diligence.contracts import AnalysisScope, DecimalPolicy, SnapshotArtifact
from app.diligence.protocol import ResourcePolicy
from app.diligence.report_reader import _bounded, _claim_view, _fact_view
from app.diligence.snapshot import read_snapshot
from app.facts.production import producer_digest
from app.runs.isolation import EnvironmentBinding, snapshot_environment

BASE = Path(__file__).resolve().parent


async def main(args):
    output = BASE / args.output
    assert not output.exists()
    code = producer_digest()
    plan = json.loads((BASE / args.case / "documents.json").read_bytes())
    uploads = {
        r["document_id"]: r
        for r in json.loads((BASE / args.case / "uploads.json").read_bytes())
    }
    resources = json.loads(
        (ROOT / "backend/var/other-b3-20261104" / args.database / "resources.json").read_bytes()
    )
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    factory = async_sessionmaker(engine)
    rows = []
    try:
        frozen = await snapshot_environment(
            factory, schema_name="public", forbidden_databases=["fintrace", "fintrace_eval"],
            max_rows_per_table=1000000,
        )
        assert (frozen["database"], frozen["role"]) == (
            resources["database"], resources["reader_role"]
        )
        binding = EnvironmentBinding(
            **frozen, forbidden_databases=["fintrace", "fintrace_eval"],
            max_rows_per_table=1000000,
        )
        for spec in plan["documents"]:
            if args.document and spec["document_id"] != args.document:
                continue
            receipt = uploads[spec["document_id"]]
            async with factory() as session:
                job = await session.get(
                    FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"])
                )
                doc = await session.get(Document, job.doc_id)
                if args.same_producer:
                    assert job.producer_sha256 == code
                refs = [r for r in spec["references"] if r["expected_qualified"]]
                periods = {
                    (r["period_start"], r["period_end"]) for r in refs
                }
                analysis = AnalysisScope.model_validate({
                    "entity_id": job.entity_id,
                    "scope": "consolidated",
                    "currency": refs[0]["currency"],
                    "periods": [{"kind": "duration", "start": s, "end": e} for s, e in periods],
                    "documents": [{
                        "doc_id": doc.doc_id, "file_sha256": doc.file_hash,
                        "version": doc.version, "source_kind": str(doc.source_kind),
                        "original_bytes": doc.byte_size, "parser_version": "registered-qa-original",
                    }],
                })
            policy = ResourcePolicy(
                profile="bounded-b3-source-consumer-qa-v1",
                basis=("One registered original per snapshot; 4096 facts, 32 MiB snapshot, 1 MiB text and 300s compute QA ceilings; full QA database fingerprint exceeded prior 60s compute ceiling; not production capacity.",),
                max_documents=1, max_peer_documents=0, max_facts=4096,
                max_original_bytes=doc.byte_size, max_text_bytes=1024*1024,
                max_snapshot_bytes=32*1024*1024, max_report_bytes=1024*1024,
                max_hypotheses=128, max_states=32, max_actions=128, max_repairs=2,
                sql_timeout_ms=60000, compute_timeout_ms=300000, cancellation_batch=1,
            )
            result = await read_snapshot(
                factory, binding=binding, analysis=analysis,
                parser_version="registered-qa-original",
                decimal_policy=DecimalPolicy(precision=34, rounding="ROUND_HALF_EVEN", version="1"),
                resources=policy,
            )
            encoded = result.artifact.model_dump_json()
            replay = SnapshotArtifact.model_validate_json(encoded)
            assert replay == result.artifact
            facts = {f.fact_id: f for f in replay.snapshot.facts}
            checks = []
            for ref in refs:
                matches = [f for f in facts.values() if (
                    f.metric_code, str(f.value), f.period.start.isoformat(), f.period.end.isoformat(),
                    f.unit, f.scale, f.currency,
                ) == (
                    ref["metric_code"], ref["value"], ref["period_start"], ref["period_end"],
                    ref["unit"], ref["scale"], ref["currency"],
                )]
                check = {"reference": ref, "correct": len(matches) == 1}
                if len(matches) == 1:
                    fact = matches[0]
                    claim = _bounded(_claim_view({
                        "claim_id": str(uuid.uuid4()), "value": str(fact.value),
                        "unit": fact.unit, "scale": fact.scale, "currency": fact.currency,
                        "period": fact.period.model_dump(mode="json"),
                        "source_kind": "fact", "source_id": str(fact.fact_id),
                    }, facts, {}))
                    dependency, found = _fact_view("actual", fact.fact_id, facts)
                    assert found and not claim.incomplete
                    assert claim.source == dependency.source
                    assert claim.source["raw_text"] == fact.source.raw_text
                    assert "payload_json" not in json.dumps(claim.source)
                    check.update(
                        fact_id=str(fact.fact_id), source=claim.source,
                        direct_and_dependency_source_consistent=True,
                    )
                checks.append(check)
            row = {
                "document_id": spec["document_id"], "snapshot_sha256": replay.snapshot_sha256,
                "snapshot_bytes": len(encoded.encode()), "candidate_count": result.candidate_count,
                "qualified_facts": len(facts), "gaps": [g.model_dump(mode="json") for g in replay.snapshot.gaps],
                "references": len(checks), "correct": sum(c["correct"] for c in checks), "checks": checks,
            }
            rows.append(row)
            print({k:v for k,v in row.items() if k not in ("checks", "gaps")}, flush=True)
        assert producer_digest() == code
        result = {
            "app_sha256": code, "reader_identity": [frozen["database"], frozen["role"], "on"],
            "binding_sha256": binding.fingerprint, "database_unchanged": True,
            "same_producer_required": args.same_producer, "documents": len(rows),
            "references": sum(r["references"] for r in rows),
            "correct": sum(r["correct"] for r in rows),
            "consumer": "read_snapshot -> SnapshotArtifact JSON replay -> report direct/dependency projection",
            "published_report_api_and_browser": False, "rows": rows,
        }
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        print({k:v for k,v in result.items() if k != "rows"}, flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("database")
    parser.add_argument("output")
    parser.add_argument("--document")
    parser.add_argument("--same-producer", action="store_true")
    asyncio.run(main(parser.parse_args()))
