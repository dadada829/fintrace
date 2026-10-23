"""受限真实来源登记与自有 PG schema 八阶段发布；不改原生来源库。"""

import copy
import hashlib
from uuid import uuid4

import pytest
import pytest_asyncio
from dotenv import dotenv_values
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.diligence import DiligenceInput
from app.diligence.action import DiligenceAction
from app.diligence.analysis import DiligenceAnalysis, verify_diligence
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.receivables_source import ReceivableSourceContext
from app.diligence.store import published_report, register_inputs
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.isolation import EnvironmentBinding
from app.runs.worker import RunWorker
from app.workflow import repository
from tests import test_p5_workflow_integration as workflow
from tests.p5_receivables_support import ROOT, rehash
from tests.test_p5_customer_receivables import EVIDENCE, inputs

pytestmark = pytest.mark.integration
context = workflow.context


@pytest_asyncio.fixture
async def sources():
    private = ROOT / "backend/var/p5-r07-admission-20261023/reader.env"
    if not private.exists():
        pytest.skip("需要本机登记的客户应收受限来源；不会连接替代库")
    binding = EnvironmentBinding.model_validate_json(
        (EVIDENCE / "reader-binding.json").read_bytes()
    )
    url = make_url(dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
    if (url.database, url.username, url.host, url.port) != (
        binding.database,
        binding.role,
        binding.host,
        binding.port,
    ):
        raise ValueError("私有连接与冻结来源不符")
    engine = create_async_engine(
        url,
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    try:
        yield ReceivableSourceContext(
            async_sessionmaker(engine, expire_on_commit=False),
            binding,
            frozenset(s.comparison_review_sha256 for s in inputs().receivable_statements),
            {
                hashlib.sha256(
                    (
                        ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence/review.json"
                    ).read_bytes()
                ).hexdigest(): (
                    ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence/review.json"
                ).read_bytes()
            },
        )
    finally:
        await engine.dispose()


async def test_actual_customer_input_eight_states_publication_and_readback(
    context, sources, tmp_path
):
    bundle = inputs()
    async with context.factory() as session:
        await register_inputs(
            session,
            bundle,
            prepared_by="p5-r07-owned-development-verification",
            receivable_sources=sources,
        )
        await session.commit()
    registry = ActionRegistry([DiligenceAction()])
    run = await create_diligence(
        context.factory,
        input_sha256=bundle.sha256,
        request_id=uuid4(),
        namespace="p5-r07-owned-verification",
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
        execution_config={"action_registry_version": registry_version(registry)},
    )
    worker = RunWorker(
        context.factory, registry=registry, provider_root=str(tmp_path), workflow_enabled=True
    )
    claimed = await core.claim_run(
        context.factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded"
    progress = await repository.load_progress(context.factory, run.run_id)
    assert len(progress["states"]) == 8 and all(s["status"] == "passed" for s in progress["states"])
    async with context.factory() as session:
        result = await published_report(session, run.run_id)
        report = DiligenceAnalysis.model_validate(result["report"])
        verify_diligence(report, bundle)
        assert len(report.rules) == 52 and len(report.claims) == 45
        assert sum(bool(r.measures) for r in report.rules if r.code == "R07") == 3
        assert result["markdown"].encode() == (EVIDENCE / "report.md").read_bytes()
    events = await core.list_events(context.factory, run.run_id, after=0)
    assert sum(e.type == "diligence_report_published" for e in events) == 1


@pytest.mark.parametrize(
    "change",
    [
        "block",
        "anchor",
        "availability",
        "review",
        "human",
        "snapshot",
        "environment",
        "review_note",
        "review_actor",
        "review_blob",
    ],
)
async def test_forged_or_unverified_native_sources_cannot_be_registered(context, sources, change):
    data = inputs().model_dump(mode="json")
    statement = data["receivable_statements"][0]
    if change in ("block", "anchor"):
        old = statement["source"]
        new = copy.deepcopy(old)
        if change == "block":
            new["block_ids"][0] = str(uuid4())
        else:
            new["source_anchor"] += ":tampered"
        statement["source"] = new
        for amount in data["narrative_amounts"]:
            if amount["source"] == old:
                amount["source"] = copy.deepcopy(new)
    elif change == "availability":
        statement["available_by"] = "2026-10-22"
    elif change == "review":
        statement["comparison_review_sha256"] = "0" * 64
    elif change == "human":
        statement["receipt"].update(
            mode="human_verified", actor="user", version="unregistered-human"
        )
    elif change == "snapshot":
        from app.diligence.contracts import FactsSnapshot

        data["target"]["snapshot"]["environment"]["validation_version"] = "unverified-copy"
        data["target"]["snapshot_sha256"] = FactsSnapshot.model_validate(
            data["target"]["snapshot"]
        ).sha256
    elif change == "environment":
        sources = ReceivableSourceContext(
            sources.factory,
            sources.binding.model_copy(update={"database": "unregistered_source"}),
            sources.comparison_review_hashes,
            sources.review_evidence,
        )
    elif change == "review_note":
        data["customer_review_notes"][-1]["rule_gold_label"] = True
    elif change == "review_actor":
        data["customer_review_notes"][-1]["review_actor"] = "codex"
    else:
        sources = ReceivableSourceContext(
            sources.factory,
            sources.binding,
            sources.comparison_review_hashes,
            dict.fromkeys(sources.review_evidence, b"{}"),
        )
    bundle = DiligenceInputs.model_validate(rehash(data))
    async with context.factory() as session:
        messages = {
            "block": "没有真实文档",
            "anchor": "完整原块",
            "availability": "可得性早于",
            "review": "实际服务端登记内容",
            "human": "仅接入内置技术校验器",
            "snapshot": "不能从真实来源逐字重建",
            "environment": "连接未绑定",
            "review_note": "本人既有意见",
            "review_actor": "本人既有意见",
            "review_blob": "实际服务端登记内容",
        }
        with pytest.raises(ValueError, match=messages[change]):
            await register_inputs(
                session, bundle, prepared_by="engineering-mutation-only", receivable_sources=sources
            )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(DiligenceInput)
                .where(DiligenceInput.sha256 == bundle.sha256)
            )
            == 0
        )
