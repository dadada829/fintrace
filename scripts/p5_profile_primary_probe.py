"""三来源环境的主财务原件绑定与真实登记；不签收业务画像。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.analysis import analyze_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_evidence import ProfileSource
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.store import load_inputs, register_inputs
from app.runs.isolation import EnvironmentBinding, verify_environment
from scripts.p5_local_probe import local_probe

BASE = ROOT / "docs/review/2026-10-28-p5-r10-profile-v3-primary-evidence"


async def probe():
    BASE.mkdir(exist_ok=True)
    if (BASE / "result.json").exists():
        raise ValueError("已有冻结结果，不重复写入")
    prior = ROOT / "docs/review/2026-10-28-p5-r10-profile-v3-all-sources-evidence/inputs.json"
    data = json.loads(prior.read_bytes())
    runtime = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence"
    raw = [
        (runtime / n).read_bytes()
        for n in ("reader-verification.json", "profile-source-bindings.json")
    ]
    evidence = {hashlib.sha256(r).hexdigest(): r for r in raw}
    binding = EnvironmentBinding.model_validate_json(
        (
            ROOT / "docs/review/2026-10-28-p5-r10-profile-model-evidence/source-environment.json"
        ).read_bytes()
    )
    private = json.loads(
        (ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json").read_bytes()
    )
    environments = {}
    engines = []

    async def connect(expected, url, parsers):
        if (url.host, url.port, url.database, url.username) != (
            expected.host,
            expected.port,
            expected.database,
            expected.role,
        ):
            raise ValueError("原件连接不匹配冻结只读身份")
        engine = create_async_engine(
            url.set(drivername="postgresql+asyncpg"),
            connect_args={"server_settings": {"search_path": ",".join(expected.search_path)}},
        )
        engines.append(engine)
        item = ProfileSourceEnvironment(async_sessionmaker(engine), expected, parsers)
        environments[expected.fingerprint] = item
        await verify_environment(item.factory, expected)
        return item

    pairs = [
        (data["target"], data["target_profile"]),
        *[(p["snapshot"], p["profile"]) for p in data["peers"]],
    ]
    parsers = {
        s["doc_id"]: s["parser_version"] for _, p in pairs for s in p["evidence_bundle"]["sources"]
    }
    from uuid import UUID

    parsers = {UUID(k): v for k, v in parsers.items()}
    try:
        await connect(binding, make_url(private["reader_url"]), parsers)
        for snapshot, profile in pairs:
            bundle = profile["evidence_bundle"]
            rubrik = bundle["issuer_key"] == "1943896"
            family = "p5-r10-admission-20261025" if rubrik else "p5-r10-peer-admission-20261025"
            folder = ROOT / (
                "docs/review/2026-10-25-p5-r10-admission-evidence"
                if rubrik
                else "docs/review/2026-10-25-p5-r10-peer-admission-evidence"
            )
            expected = EnvironmentBinding.model_validate_json(
                (folder / "artifacts/reader-binding.json").read_bytes()
            )
            url = make_url(dotenv_values(ROOT / f"backend/var/{family}/reader.env")["DATABASE_URL"])
            doc = snapshot["snapshot"]["analysis"]["documents"][0]
            doc_id = UUID(doc["doc_id"])
            if expected.fingerprint not in environments:
                await connect(expected, url, {})
            environment = environments[expected.fingerprint]
            # 绑定原财务快照已经核验的解析政策，不猜测不存在的数据库版本列。
            environment.parser_versions[doc_id] = doc["parser_version"]
            async with environment.factory() as session:
                await session.execute(text("SET TRANSACTION READ ONLY"))
                jobs = (
                    await session.execute(
                        text(
                            "SELECT job_id,source_data FROM ingest_jobs "
                            "WHERE doc_id=CAST(:doc AS uuid) AND status='succeeded'"
                        ),
                        {"doc": doc["doc_id"]},
                    )
                ).all()
                if (
                    len(jobs) != 1
                    or hashlib.sha256(jobs[0][1]).hexdigest() != doc["file_sha256"]
                    or len(jobs[0][1]) != doc["original_bytes"]
                ):
                    raise ValueError("财务原件作业或原始字节不匹配")
                block = (
                    await session.execute(
                        text(
                            "SELECT block_id,text FROM blocks WHERE doc_id=CAST(:doc AS uuid) "
                            "AND text IS NOT NULL AND length(trim(text))>0 "
                            "ORDER BY order_index LIMIT 1"
                        ),
                        {"doc": doc["doc_id"]},
                    )
                ).one()
            receipt = json.dumps(
                {
                    "binding_sha256": expected.fingerprint,
                    "doc_id": doc["doc_id"],
                    "job_id": str(jobs[0][0]),
                    "original_sha256": doc["file_sha256"],
                    "original_bytes": len(jobs[0][1]),
                    "block_id": str(block[0]),
                    "scope": "actual_readonly_source_check_not_business_review",
                },
                sort_keys=True,
            ).encode()
            receipt_sha = hashlib.sha256(receipt).hexdigest()
            evidence[receipt_sha] = receipt
            dates = {}
            if bundle["issuer_key"] == "1535527":
                date_raw = (
                    ROOT
                    / "docs/review/2026-10-28-p5-r10-profile-source-contract-evidence"
                    / "crwd-ars-receipt.json"
                ).read_bytes()
                record = json.loads(date_raw)
                if (
                    record["sha256"] != doc["file_sha256"]
                    or not record["primary_binary_publication_bound"]
                ):
                    raise ValueError("CRWD日期凭据不属于本主原件")
                digest = hashlib.sha256(date_raw).hexdigest()
                evidence[digest] = date_raw
                dates = {
                    "published_on": record["primary_available_on"],
                    "publication_evidence_sha256": digest,
                }
            source = ProfileSource(
                requirement=next(
                    r
                    for r in bundle["required_sources"]
                    if r["key"] == bundle["primary_source_key"]
                ),
                environment=snapshot["snapshot"]["environment"],
                doc_id=doc["doc_id"],
                job_id=jobs[0][0],
                original_bytes=doc["original_bytes"],
                source_kind=doc["source_kind"],
                parser_version=doc["parser_version"],
                reader_receipt_sha256=receipt_sha,
                evidence_text=block[1][:200],
                evidence_anchor="block:" + str(block[0]),
                **dates,
            )
            bundle["sources"].append(source.model_dump(mode="json"))
        value = DiligenceInputs.model_validate(data)
        bundles = [p[1]["evidence_bundle"] for p in pairs]
        from app.diligence.profile_evidence import ProfileEvidenceBundle

        context = ProfileSourceContext(
            environments,
            frozenset(ProfileEvidenceBundle.model_validate(b).sha256 for b in bundles),
            frozenset(),
            evidence,
        )
        async with local_probe() as destination:
            async with destination.factory() as session:
                sha = await register_inputs(
                    session,
                    value,
                    prepared_by="engineering-only-primary-binding",
                    profile_sources=context,
                )
                await session.commit()
            async with destination.factory() as session:
                restored = await load_inputs(session, sha)
            if restored != value:
                raise ValueError("提交后回读不一致")
            report = analyze_diligence(restored)
            result = {
                "source_references": sum(len(b["sources"]) for b in bundles),
                "primary_sources": 4,
                "source_environments": len(environments),
                "input_sha256": sha,
                "source_validation": len(report.source_validation),
                "committed_then_reloaded": True,
                "report_schema": report.schema_version,
                "profile_gap_count": len(value.profile_gaps()),
                "financial_approvals": 0,
                "new_gold": 0,
                "model_calls": 0,
                "owned_schema": destination.schema,
            }
            for name, content in (
                ("inputs.json", value.model_dump(mode="json")),
                ("result.json", result),
                ("evidence-content.json", {k: v.decode() for k, v in evidence.items()}),
            ):
                (BASE / name).write_text(
                    json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            print(json.dumps(result))
    finally:
        for engine in engines:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(probe())
