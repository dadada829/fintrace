"""从独立公开副本准备开发快照，按实际容量验证离线业务覆盖；不批准 gold 或同业。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import (
    AnalysisPeriod,
    AnalysisScope,
    DecimalPolicy,
    FactsSnapshot,
    GapReason,
    InputGap,
    SnapshotArtifact,
)
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.inventory import inspect_snapshot
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.runs.isolation import EnvironmentBinding, verify_environment
from scripts.p3_public_corpus import inventory, verified_bytes


def write_new(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Existing development artifact differs: {path.name}")
        return
    with path.open("xb") as stream:
        stream.write(payload)


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


async def prepare(
    copy_dir: Path, source_id: str, output: Path, revenue_metric: str | None = None
) -> dict:
    copy_dir = await asyncio.to_thread(copy_dir.resolve, strict=True)
    copy_dir.relative_to(ROOT)
    sources, _ = inventory()
    candidates = [s for s in sources if s.document.document_id == source_id]
    if len(candidates) != 1:
        raise ValueError("Source is not registered public Train/Dev")
    source = candidates[0]
    original = verified_bytes(source)
    copied = json.loads((copy_dir / "copy.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json(
        (copy_dir / "reader-binding.json").read_bytes()
    )
    draft = json.loads((copy_dir / "retrieval-manifest.draft.json").read_bytes())
    if (
        copied["source_document"] != source_id
        or copied["source_sha256"] != source.document.source_sha256
        or draft["reader"] != binding.model_dump(mode="json")
        or draft["allowed_doc_ids"] != [copied["doc_id"]]
        or not copied["copy_matches"]
    ):
        raise ValueError("Copy provenance differs")
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("Reader credential path is outside registered private copies")
    dsn = dotenv_values(private).get("FINTRACE_RUNS_RETRIEVAL_DATABASE_URL")
    if not dsn:
        raise ValueError("Registered reader is missing")
    engine = create_async_engine(
        dsn,
        connect_args={
            "server_settings": {
                "search_path": ",".join(binding.search_path),
                "default_transaction_read_only": "on",
            }
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        await verify_environment(factory, binding)
        async with factory() as session, session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            doc = (
                (
                    await session.execute(
                        text(
                            "SELECT doc_id,file_hash,version,source_kind,byte_size FROM documents "
                            "WHERE doc_id=:doc AND file_hash=:hash"
                        ),
                        {"doc": copied["doc_id"], "hash": source.document.source_sha256},
                    )
                )
                .mappings()
                .one()
            )
            query = (
                " FROM facts f JOIN table_cells c ON c.cell_id=f.source_cell_id "
                "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=:doc "
                "AND f.superseded_by IS NULL AND f.scope='consolidated' AND f.currency IS NOT NULL"
            )
            params = {"doc": copied["doc_id"]}
            groups = (
                (
                    await session.execute(
                        text(
                            "SELECT f.entity_id,f.currency,count(*) AS facts"
                            + query
                            + " GROUP BY f.entity_id,f.currency"
                        ),
                        params,
                    )
                )
                .mappings()
                .all()
            )
            if len(groups) != 1:
                raise ValueError("Development source has missing or ambiguous entity/currency")
            group = groups[0]
            periods = (
                (
                    await session.execute(
                        text(
                            "SELECT f.fact_id,f.period_type AS kind,"
                            "f.period_start AS start_date,f.period_end AS end_date"
                            + query
                            + " ORDER BY end_date,kind,start_date"
                        ),
                        params,
                    )
                )
                .mappings()
                .all()
            )
            text_bytes = (
                await session.execute(
                    text("SELECT coalesce(sum(octet_length(c.raw_text)),0)" + query), params
                )
            ).scalar_one()
        valid_periods = {}
        invalid_periods = []
        for row in periods:
            try:
                period = AnalysisPeriod.model_validate(
                    {
                        "kind": row["kind"],
                        "start": row["start_date"],
                        "end": row["end_date"],
                    }
                )
            except ValueError:
                invalid_periods.append(
                    InputGap(
                        reason=GapReason.PERIOD_INCOMPARABLE,
                        detail="源事实缺少有效期间起点或期间类型不一致；未猜测日期，需上游修复",
                        fact_id=row["fact_id"],
                    )
                )
            else:
                valid_periods[period.sha256] = period
        analysis = AnalysisScope.model_validate(
            {
                "entity_id": group["entity_id"],
                "scope": "consolidated",
                "currency": group["currency"],
                "periods": list(valid_periods.values()),
                "documents": [
                    {
                        "doc_id": doc["doc_id"],
                        "file_sha256": doc["file_hash"],
                        "version": doc["version"],
                        "source_kind": doc["source_kind"],
                        "original_bytes": doc["byte_size"],
                        "parser_version": draft["parser_version"],
                    }
                ],
            }
        )
        resource_data = json.loads(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        )
        resource_data.update(
            {
                "profile": f"{source_id}-measured-public-development-v1",
                "basis": [
                    f"Independent read-only copy: {group['facts']} scoped facts; "
                    f"{len(original)} original bytes; {text_bytes} source-text bytes.",
                    "Snapshot/report remain limited to the existing 1 MiB engineering boundary; "
                    "this single-source profile does not admit peers "
                    "or change business thresholds.",
                ],
                "max_facts": int(group["facts"]),
                "max_original_bytes": len(original),
                "max_text_bytes": max(1, int(text_bytes)),
            }
        )
        resources = ResourcePolicy.model_validate(resource_data)
        decimal_policy = DecimalPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/decimal-policy-v1.json").read_bytes()
        )
        exported = await read_snapshot(
            factory,
            binding=binding,
            analysis=analysis,
            parser_version=draft["parser_version"],
            decimal_policy=decimal_policy,
            resources=resources,
        )
    finally:
        await engine.dispose()
    snapshot = FactsSnapshot.model_validate(
        {
            **exported.artifact.snapshot.model_dump(mode="python"),
            "gaps": (*exported.artifact.snapshot.gaps, *invalid_periods),
        }
    )
    artifact = SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256)
    for digest, raw in exported.originals:
        if digest != hashlib.sha256(original).hexdigest() or raw != original:
            raise ValueError("Retained database original differs from registered public source")
    metrics = {f.metric_code for f in artifact.snapshot.facts}
    revenue = metrics & {"net_sales", "total_revenue", "total_operating_revenue"}
    if revenue_metric is not None and revenue_metric not in revenue:
        raise ValueError("Explicit revenue metric is not present in qualified source facts")
    if revenue_metric is None and len(revenue) != 1:
        raise ValueError("Revenue policy needs an explicit unambiguous source metric")
    policy_data = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
    policy_data["revenue_metric"] = revenue_metric or next(iter(revenue))
    policy_data["threshold_basis"] = (
        "Measured public development source; existing equation tolerance retained. "
        "New business thresholds and review qualifications remain unconfigured "
        "pending independent gold."
    )
    policy = BusinessPolicy.model_validate(policy_data)
    inputs = DiligenceInputs(target=artifact, policy=policy, resources=resources)
    with patch.object(
        socket.socket, "connect", side_effect=AssertionError("Offline TCP forbidden")
    ):
        report = analyze_diligence(inputs)
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
    payloads = {
        "scope.json": json_bytes(analysis.model_dump(mode="json")),
        "resources.json": json_bytes(resources.model_dump(mode="json")),
        "snapshot.json": artifact.model_dump_json().encode(),
        "policy.json": json_bytes(policy.model_dump(mode="json")),
        "inputs.json": inputs.model_dump_json().encode(),
        "report.json": report.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "coverage.json": json_bytes(
            [r.model_dump(mode="json") for r in inspect_snapshot(artifact.snapshot)]
        ),
        "grounding.json": rendered.model_dump_json(exclude={"markdown"}).encode(),
    }
    resources.check("report_bytes", max(len(payloads["report.json"]), len(payloads["report.md"])))
    result = {
        "schema_version": "p5-measured-public-development-v1",
        "source_id": source_id,
        "source_url": source.document.source_url,
        "source_sha256": source.document.source_sha256,
        "upstream_split": source.document.split,
        "p5_split": "dev",
        "content_exposed": True,
        "source_path": source.path.relative_to(ROOT).as_posix(),
        "copy_directory": copy_dir.relative_to(ROOT).as_posix(),
        "snapshot_sha256": artifact.snapshot_sha256,
        "input_sha256": inputs.sha256,
        "qualified_facts": len(artifact.snapshot.facts),
        "rejected_facts": len(artifact.snapshot.gaps),
        "candidate_facts": exported.candidate_count + len(invalid_periods),
        "invalid_period_facts": len(invalid_periods),
        "evaluations": len(report.rules),
        "outcomes": {
            o: sum(str(r.outcome) == o for r in report.rules)
            for o in ("clear", "triggered", "unassessed", "not_applicable")
        },
        "unbound_occurrences": rendered.unbound_occurrences,
        "independently_reviewed_gold": 0,
        "business_peer_admitted": False,
        "model_send_attempts": 0,
        "private_holdout_read": False,
        "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in payloads.items()},
    }
    for name, raw in payloads.items():
        write_new(output / name, raw)
    write_new(output / "manifest.json", json_bytes(result))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copy-dir", type=Path, required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--revenue-metric",
        choices=[
            "net_sales",
            "total_revenue",
            "total_operating_revenue",
        ],
    )
    args = parser.parse_args()
    result = asyncio.run(prepare(args.copy_dir, args.source_id, args.output, args.revenue_metric))
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
