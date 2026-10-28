"""真实来源上的篡改拒绝；不重摄取，不写来源库或业务Gold。"""

import hashlib
import json
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.store import register_inputs
from app.runs.isolation import EnvironmentBinding

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


@pytest.mark.parametrize("mutation", ["doc_id", "job_id", "evidence_anchor"])
async def test_actual_source_tamper_fails_before_destination_write(mutation):
    evidence = ROOT / "docs/review/2026-10-28-p5-r10-profile-v3-registration-evidence"
    data = json.loads((evidence / "inputs.json").read_bytes())
    source = data["target_profile"]["evidence_bundle"]["sources"][0]
    source[mutation] = "wrong-original-anchor" if mutation == "evidence_anchor" else str(uuid4())
    value = DiligenceInputs.model_validate(data)
    bundle = value.target_profile.evidence_bundle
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
        raise ValueError("测试连接超出已登记reader")
    engine = create_async_engine(url.set(drivername="postgresql+asyncpg"))
    try:
        runtime = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence"
        raw = [
            (runtime / n).read_bytes()
            for n in ("reader-verification.json", "profile-source-bindings.json")
        ]
        context = ProfileSourceContext(
            {
                binding.fingerprint: ProfileSourceEnvironment(
                    async_sessionmaker(engine),
                    binding,
                    {s.doc_id: s.parser_version for s in bundle.sources},
                )
            },
            # 工程故障注入故意允许变化后的包；真实SQL仍必须拒绝伪身份。
            frozenset((bundle.sha256,)),
            frozenset(),
            {hashlib.sha256(r).hexdigest(): r for r in raw},
        )
        destination = AsyncMock()
        with pytest.raises(ValueError, match=r"文档身份|作业|真实原文"):
            await register_inputs(
                destination,
                value,
                prepared_by="engineering-fault-injection",
                profile_sources=context,
            )
        destination.execute.assert_not_called()
    finally:
        await engine.dispose()
