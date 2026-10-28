"""真实OKTA来源核验及随机自有schema的v3登记回读；画像为未合格工程夹具。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.analysis import analyze_diligence
from app.diligence.contracts import SnapshotArtifact, SourceEnvironment
from app.diligence.inputs import BusinessPolicy, DiligenceInputs, ReportingProfile
from app.diligence.profile_evidence import (
    ProfileEvidenceBundle,
    ProfileSource,
    ProfileSourceRequirement,
)
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.protocol import ResourcePolicy
from app.diligence.store import load_inputs, register_inputs
from app.runs.isolation import EnvironmentBinding
from scripts.p5_local_probe import local_probe

BASE = ROOT / "docs/review/2026-10-28-p5-r10-profile-v3-registration-evidence"
RUNTIME = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence"


async def probe(*, all_sources=False):
    output = (
        BASE
        if not all_sources
        else BASE.with_name("2026-10-28-p5-r10-profile-v3-all-sources-evidence")
    )
    output.mkdir(exist_ok=True)
    if (output / "result.json").exists() or (output / "inputs.json").exists():
        raise ValueError("已有冻结收据；禁止重复运行写入探针")
    binding = EnvironmentBinding.model_validate_json(
        (
            ROOT / "docs/review/2026-10-28-p5-r10-profile-model-evidence/source-environment.json"
        ).read_bytes()
    )
    private = json.loads(
        (ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json").read_bytes()
    )
    url = make_url(private["reader_url"])
    if (url.host, url.port, url.database, url.username) != (
        binding.host,
        binding.port,
        binding.database,
        binding.role,
    ):
        raise ValueError("实际连接不属于已冻结reader")
    engine = create_async_engine(url.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    artifact = SnapshotArtifact.model_validate_json(
        (
            ROOT
            / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/OKTA/snapshot.json"
        ).read_bytes()
    )
    reader_raw = (RUNTIME / "reader-verification.json").read_bytes()
    identity_raw = (RUNTIME / "profile-source-bindings.json").read_bytes()
    reader_sha, identity_sha = (hashlib.sha256(x).hexdigest() for x in (reader_raw, identity_raw))
    rows = [r for r in json.loads(reader_raw)["sources"] if all_sources or r["ticker"] == "OKTA"]
    manifest = json.loads(
        (
            ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence/package-manifest.json"
        ).read_bytes()
    )
    parser_path = "backend/app/ingest/parser.py"
    if hashlib.sha256((ROOT / parser_path).read_bytes()).hexdigest() != manifest[parser_path]:
        raise ValueError("实际HTML解析模块与部署包不符")
    sources = []
    parsers = {}
    try:
        async with factory() as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            for r in rows:
                block = (
                    await session.execute(
                        text(
                            "SELECT text,source_anchor FROM blocks WHERE doc_id=CAST(:doc AS uuid) "
                            "AND text IS NOT NULL AND length(trim(text))>0 "
                            "AND source_anchor IS NOT NULL "
                            "ORDER BY order_index LIMIT 1"
                        ),
                        {"doc": r["doc_id"]},
                    )
                ).one()
                version = (
                    "p5-ownership-xml-fields-v1"
                    if r["original_format"] == "xml"
                    else "module-sha256:" + manifest[parser_path]
                )
                source = ProfileSource(
                    requirement=ProfileSourceRequirement(
                        key=r["key"], file_sha256=r["sha256"], roles=("control",)
                    ),
                    environment=SourceEnvironment(
                        binding_sha256=binding.fingerprint,
                        schema_sha256=binding.schema_sha256,
                        migration_revisions=tuple(binding.migration_revisions),
                        validation_version="p5-profile-source-v1",
                    ),
                    doc_id=r["doc_id"],
                    job_id=r["job_id"],
                    original_bytes=r["original_bytes"],
                    source_kind=r["source_kind"],
                    parser_version=version,
                    reader_receipt_sha256=reader_sha,
                    evidence_text=block[0][:200],
                    evidence_anchor=block[1],
                )
                sources.append(source)
                parsers[source.doc_id] = version
        primary_doc = artifact.snapshot.analysis.documents[0]
        required = (
            *[s.requirement for s in sources],
            ProfileSourceRequirement(
                key="financial:OKTA",
                file_sha256=primary_doc.file_sha256,
                roles=("financial_primary",),
            ),
        )
        bundle = ProfileEvidenceBundle(
            business_policy_version="adr0063-a-v1",
            entity_id=artifact.snapshot.analysis.entity_id,
            issuer_key="1660134",
            identity_evidence_sha256=identity_sha,
            applicable_on="2026-10-18",
            required_sources=required,
            primary_source_key="financial:OKTA",
            sources=tuple(sources),
        )
        profile = ReportingProfile(
            economic_group="engineering-fixture-not-approved",
            industry="engineering-fixture",
            industry_version="engineering-only",
            accounting_standard="engineering-only",
            business_model="engineering-only",
            available_on="2026-10-18",
            evidence_bundle=bundle,
        )
        artifacts = {"OKTA": artifact}
        profiles = {"OKTA": profile}
        if all_sources:
            ciks = {"S": "1583708", "CRWD": "1535527", "OKTA": "1660134", "RBRK": "1943896"}
            for ticker in ciks:
                path = (
                    (
                        ROOT
                        / "docs/review/2026-10-25-p5-r10-admission-evidence/artifacts/snapshot.json"
                    )
                    if ticker == "RBRK"
                    else (
                        ROOT
                        / "docs/review/2026-10-25-p5-r10-peer-admission-evidence"
                        / f"artifacts/{ticker}/snapshot.json"
                    )
                )
                item = SnapshotArtifact.model_validate_json(path.read_bytes())
                selected = tuple(
                    s
                    for s in sources
                    if any(r["ticker"] == ticker and r["key"] == s.requirement.key for r in rows)
                )
                doc = item.snapshot.analysis.documents[0]
                evidence_bundle = ProfileEvidenceBundle(
                    business_policy_version="adr0063-a-v1",
                    entity_id=item.snapshot.analysis.entity_id,
                    issuer_key=ciks[ticker],
                    identity_evidence_sha256=identity_sha,
                    applicable_on="2026-10-18",
                    required_sources=(
                        *[s.requirement for s in selected],
                        ProfileSourceRequirement(
                            key="financial:" + ticker,
                            file_sha256=doc.file_sha256,
                            roles=("financial_primary",),
                        ),
                    ),
                    primary_source_key="financial:" + ticker,
                    sources=selected,
                )
                artifacts[ticker] = item
                profiles[ticker] = profile.model_copy(update={"evidence_bundle": evidence_bundle})
            bundle = profiles["OKTA"].evidence_bundle
            profile = profiles["OKTA"]
        resources = json.loads((ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes())
        resources.update(
            max_documents=len(artifacts) + len(sources),
            max_peer_documents=len(artifacts) - 1,
            max_original_bytes=sum(
                d.original_bytes for a in artifacts.values() for d in a.snapshot.analysis.documents
            )
            + sum(s.original_bytes for s in sources),
            max_text_bytes=100000,
            max_snapshot_bytes=1048576,
            sql_timeout_ms=60000,
        )
        inputs = DiligenceInputs(
            schema_version="p5-diligence-inputs-v3",
            target=artifact,
            target_profile=profile,
            peers=tuple(
                {"snapshot": a, "profile": profiles[t]} for t, a in artifacts.items() if t != "OKTA"
            ),
            policy=BusinessPolicy.model_validate_json(
                (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
            ),
            resources=ResourcePolicy.model_validate(resources),
        )
        context = ProfileSourceContext(
            {binding.fingerprint: ProfileSourceEnvironment(factory, binding, parsers)},
            frozenset(p.evidence_bundle.sha256 for p in profiles.values()),
            frozenset(),
            {reader_sha: reader_raw, identity_sha: identity_raw},
        )
        async with local_probe() as destination:
            async with destination.factory() as session:
                digest = await register_inputs(
                    session,
                    inputs,
                    prepared_by="engineering-probe-not-human-review",
                    profile_sources=context,
                )
                await session.commit()
            async with destination.factory() as session:
                loaded = await load_inputs(session, digest)
            if loaded != inputs:
                raise ValueError("真实提交后回读不一致")
            # 来源连接主动关闭后，确定性消费者只使用冻结输入。
            await engine.dispose()
            report = analyze_diligence(loaded)
            result = {
                "scope": "real_source_and_pg_registration_engineering_only",
                "sources": len(sources),
                "xml_sources": sum(s.source_kind == "unknown" for s in sources),
                "input_sha256": digest,
                "report_schema": report.schema_version,
                "source_validation": len(report.source_validation),
                "profile_gaps": inputs.profile_gaps(),
                "committed_then_reloaded": True,
                "owned_schema": destination.schema,
                "financial_approvals": 0,
                "new_gold": 0,
                "model_calls": 0,
            }
            for name, value in (
                ("inputs.json", inputs.model_dump(mode="json")),
                ("result.json", result),
            ):
                path = output / name
                if path.exists():
                    raise ValueError("不能覆盖原探针收据")
                path.write_text(
                    json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            print(json.dumps(result, ensure_ascii=False))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(probe(all_sources="--all-sources" in sys.argv))
