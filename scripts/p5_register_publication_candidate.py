"""登记发行人页面补日期后的工程候选，保留所有未合格业务状态。"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.analysis import analyze_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.store import load_inputs, register_inputs
from app.runs.isolation import EnvironmentBinding
from scripts.p5_local_probe import local_probe

BASE = ROOT / "docs/review/2026-10-29-p5-r10-primary-publication-evidence"


async def run(*, base=BASE, approved_review_hashes=frozenset(), after_reload=None):
    if (base / "registration-result.json").exists():
        raise ValueError("已有登记收据，不重复写入")
    value = DiligenceInputs.model_validate_json((base / "inputs.json").read_bytes())
    if value.sha256 != json.loads((base / "summary.json").read_bytes())["input_sha256"]:
        raise ValueError("准备输入摘要不符")
    profiles = [value.target_profile, *[p.profile for p in value.peers]]
    bundles = [p.evidence_bundle for p in profiles]
    evidence = {
        k: v.encode() for k, v in json.loads((base / "evidence-content.json").read_bytes()).items()
    }
    environments = {}
    engines = []
    try:
        for family, binding_file in (
            (
                "profile",
                ROOT
                / "docs/review/2026-10-28-p5-r10-profile-model-evidence/source-environment.json",
            ),
            (
                "p5-r10-peer-admission-20261025",
                ROOT
                / "docs/review/2026-10-25-p5-r10-peer-admission-evidence"
                / "artifacts/reader-binding.json",
            ),
            (
                "p5-r10-admission-20261025",
                ROOT
                / "docs/review/2026-10-25-p5-r10-admission-evidence/artifacts/reader-binding.json",
            ),
        ):
            binding = EnvironmentBinding.model_validate_json(binding_file.read_bytes())
            if family == "profile":
                settings = json.loads(
                    (
                        ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json"
                    ).read_bytes()
                )
                url = make_url(settings["reader_url"])
            else:
                url = make_url(
                    dotenv_values(ROOT / f"backend/var/{family}/reader.env")["DATABASE_URL"]
                )
            if (url.host, url.port, url.database, url.username) != (
                binding.host,
                binding.port,
                binding.database,
                binding.role,
            ):
                raise ValueError("连接不属于该冻结来源环境")
            engine = create_async_engine(
                url.set(drivername="postgresql+asyncpg"),
                connect_args={"server_settings": {"search_path": ",".join(binding.search_path)}},
            )
            engines.append(engine)
            versions = {
                s.doc_id: s.parser_version
                for b in bundles
                for s in b.sources
                if s.environment.binding_sha256 == binding.fingerprint
            }
            environments[binding.fingerprint] = ProfileSourceEnvironment(
                async_sessionmaker(engine), binding, versions
            )
        context = ProfileSourceContext(
            environments, frozenset(b.sha256 for b in bundles), approved_review_hashes, evidence
        )
        async with local_probe() as destination:
            async with destination.factory() as session:
                digest = await register_inputs(
                    session,
                    value,
                    prepared_by="engineering-publication-followup-not-business-review",
                    profile_sources=context,
                )
                await session.commit()
            async with destination.factory() as session:
                restored = await load_inputs(session, digest)
            if restored != value:
                raise ValueError("实际登记后回读不一致")
            for engine in engines:
                await engine.dispose()
            if after_reload is not None:
                # 下游只接收目标库及已登记输入，不取得任何来源连接。
                await after_reload(destination, restored)
            report = analyze_diligence(restored)
            result = {
                "input_sha256": digest,
                "committed_then_reloaded": True,
                "source_environments": len(environments),
                "source_references": sum(len(b.sources) for b in bundles),
                "runtime_profile_gaps": len(value.profile_gaps()),
                "report_schema": report.schema_version,
                "source_validation": len(report.source_validation),
                "report_status": report.status,
                "financial_approvals": 0,
                "complete_profile_approvals": sum(
                    p.receipt is not None
                    and p.receipt.mode == "human_verified"
                    and p.receipt.sha256 in approved_review_hashes
                    for p in profiles
                ),
                "new_gold": 0,
                "model_calls": 0,
                "owned_schema": destination.schema,
            }
            for name, content in (
                ("registration-result.json", result),
                ("report.json", report.model_dump(mode="json")),
            ):
                (base / name).write_text(
                    json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            print(json.dumps(result))
    finally:
        for engine in engines:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
