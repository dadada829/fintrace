"""Real P4/P1 transactions with explicitly isolated synthetic transport and parse results."""

import copy
from typing import cast

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text

from app.acquisition.actions import build_actions
from app.acquisition.contracts import AcquisitionRequest, IssuerRecord
from app.acquisition.http import QualifiedReportDownloader, SourceHTTP
from app.acquisition.runtime import AcquisitionRuntime
from app.acquisition.service import AcquisitionToolService
from app.acquisition.source_store import SourceStore
from app.api.product_access import AccessEntry, allowed_documents
from app.config.models import IngestSection, RunsSection
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.jobs import IngestJob, JobStatus
from app.db.models.runs import RunStatus, StepStatus
from app.ingest.jobs import IngestRuntime
from app.ingest.models import (
    BlockData,
    BlockKind,
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.mcp.client import McpCallResult, McpClientPool
from app.runs import repository as core
from app.runs.worker import RunWorker
from tests.p6_support import seed_principal
from tests.test_acquisition_persistence_integration import claim
from tests.test_acquisition_source import (
    captured_transport,
    search_input,
)
from tests.test_acquisition_source import (
    make_store as make_store,
)
from tests.test_acquisition_source import (
    unpaced as unpaced,
)
from tests.test_ingest_jobs_integration import embedding_client

pytestmark = pytest.mark.integration


class LocalToolClient:
    """Explicit in-process MCP transport stand-in, never a product fallback."""

    def __init__(self, service, result_mode):
        self.service, self.result_mode = service, result_mode

    async def ensure(self):
        return self

    async def close(self):
        pass

    async def call_tool(self, name, arguments, *, request_fingerprint=None, call_id=None):
        output = await self.service.execute(
            name, arguments, call_id=call_id, fingerprint=request_fingerprint
        )
        if name == "search_reports" and output["ok"]:
            output = copy.deepcopy(output)
            if self.result_mode == "incomplete":
                output["result"]["discovery"]["coverage_complete"] = False
            elif self.result_mode == "not_found":
                output["result"]["discovery"]["candidates"] = []
            elif self.result_mode == "artifact":
                output["result"]["isolated_test_padding"] = "x" * 20000
            elif self.result_mode == "ambiguous":
                candidates = output["result"]["discovery"]["candidates"]
                original = next(
                    c
                    for c in candidates
                    if c["report_type"] == "annual_full"
                    and c["fiscal_year"] == arguments["intent"]["fiscal_year"]
                    and c["language"] == "zh"
                )
                candidates.append(
                    {
                        **original,
                        "candidate_id": "synthetic-revision",
                        "revision_kind": "revised",
                        "source_record_sha256": "f" * 64,
                    }
                )
        return McpCallResult(
            structured=output,
            content_text="isolated synthetic transport",
            is_error=not output["ok"],
            raw={},
        )


def synthetic_parse(data, *, filename=None, ocr_enabled=False, on_page=None, year=2024):
    blocks = [
        BlockData(BlockKind.TITLE, 0, text=f"{year}年年度报告", page_no=1),
        BlockData(
            BlockKind.PARA, 1, text="股票代码：600519\n股票上市交易所：上海证券交易所", page_no=2
        ),
    ]
    tables = [
        TableData(
            grid=[["项目", "2024"], ["合计", "1"]],
            ordinal=i,
            statement_kind=kind,
            page_no=3,
            extractor=Extractor.PDF_LINES,
        )
        for i, kind in enumerate(
            (StatementKind.BALANCE_SHEET, StatementKind.INCOME_STATEMENT, StatementKind.CASH_FLOW)
        )
    ]
    return ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        extractor=Extractor.PDF_LINES,
        pages=[
            PageData(1, text=blocks[0].text),
            PageData(2, text=blocks[1].text),
            PageData(3, tables=tables),
        ],
        blocks=blocks,
    )


@pytest_asyncio.fixture
async def setup_actions(p6_factory, make_store, unpaced, tmp_path):
    instances = []

    async def setup(*, mode="artifact", year=2024, interrupted=False):
        source = make_store()
        calls = []
        transport = captured_transport(calls)
        if interrupted:
            from tests.test_acquisition_source import InterruptedStream

            original_handler = transport.handler

            async def handler(request):
                if request.method == "GET":
                    calls.append(str(request.url))
                    return httpx.Response(
                        200, headers={"Content-Type": "application/pdf"}, stream=InterruptedStream()
                    )
                return original_handler(request)

            transport = httpx.MockTransport(handler)
        http_client = httpx.AsyncClient(transport=transport)
        http = SourceHTTP(source, http_client)
        tools = LocalToolClient(AcquisitionToolService(source, http), mode)
        embedding, embeds = embedding_client()

        def parser(data, **kwargs):
            return synthetic_parse(data, **kwargs, year=year)

        ingest = IngestRuntime(
            p6_factory,
            IngestSection(auto_facts_enabled=True, auto_embed_enabled=True),
            embedding,
            parser=parser,
        )
        runtime = AcquisitionRuntime(
            p6_factory,
            policy=source.manifest.policy,
            client=cast(McpClientPool, tools),
            actions=build_actions(QualifiedReportDownloader(http)),
            runs_config=RunsSection(),
            source=source,
        )
        await runtime.start()
        args = search_input(source)
        principal = await seed_principal(p6_factory)
        job = await runtime.create_request(
            creator="product-user",
            principal=principal,
            request=AcquisitionRequest.model_validate(args["intent"]),
            issuer=IssuerRecord.model_validate(args["issuer"]),
        )

        def no_fake(*args, **kwargs):
            raise AssertionError("acquisition reached fake provider")

        worker = RunWorker(
            p6_factory,
            acquisition_registry=runtime.registry,
            instance_id="source-actions-worker",
            provider_factory=no_fake,
            provider_root=str(tmp_path / "unused-provider"),
        )
        owner = await claim(p6_factory, job, worker.instance_id)
        instances.append((runtime, ingest, http_client, embedding))
        return job, worker, owner, source, calls, ingest, embeds

    yield setup
    for runtime, ingest, http_client, embedding in instances:
        await ingest.close()
        await runtime.close()
        await http_client.aclose()
        await embedding.close()


async def load_job(factory, job):
    async with factory() as session:
        return await session.get(AcquisitionJob, job.acquisition_id)


async def finish_p1(factory, job, worker, ingest):
    saved = await load_job(factory, job)
    await ingest.run(saved.ingest_job_id)
    owner = await claim(factory, job, worker.instance_id)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    return await load_job(factory, job)


async def test_actual_actions_wait_for_p1_and_publish_only_creator(p6_factory, setup_actions):
    job, worker, owner, source, calls, ingest, embeds = await setup_actions()
    await worker.execute_run(job.run_id, owner["fencing_token"])
    saved = await load_job(p6_factory, job)
    steps = await core.list_steps(p6_factory, job.run_id)
    assert "p6_result_artifact" in steps[0].result
    assert saved.stage == "ingest_wait" and not saved.access_granted, [
        (s.logical_step_id, s.status, s.error) for s in steps
    ]
    assert len(calls) == 3 and source.usage(str(job.acquisition_id))["http_requests"] == 3
    entry = AccessEntry(principal="product-user", token_sha256="0" * 64)
    assert not await allowed_documents(p6_factory, entry)
    done = await finish_p1(p6_factory, job, worker, ingest)
    async with p6_factory() as session:
        binding = await session.get(ReportDocumentBinding, done.binding_id)
        p1 = await session.get(IngestJob, done.ingest_job_id)
        assert p1.status is JobStatus.SUCCEEDED
        assert "facts" not in p1.progress and "indexing" not in p1.progress
        assert binding.status == "content_verified" and binding.verification["qualified"]
        doc_id = binding.doc_id
    assert done.stage == "completed" and done.access_granted
    assert (await core.get_run(p6_factory, job.run_id)).status is RunStatus.SUCCEEDED
    assert await allowed_documents(p6_factory, entry) == {doc_id}
    assert not await allowed_documents(
        p6_factory, AccessEntry(principal="other-user", token_sha256="1" * 64)
    )
    assert len(calls) == 3 and not embeds
    # Readback stays valid after recreating the source journal client.
    assert (
        SourceStore(source.path, source.expected_sha256).usage(str(job.acquisition_id))[
            "http_requests"
        ]
        == 3
    )


@pytest.mark.parametrize("mode", ["incomplete", "not_found"])
async def test_unqualified_discovery_never_downloads_or_grants(p6_factory, setup_actions, mode):
    job, worker, owner, _, calls, _, _ = await setup_actions(mode=mode)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    saved = await load_job(p6_factory, job)
    assert saved.stage == ("awaiting_confirmation" if mode == "incomplete" else "not_found")
    assert len(calls) == 2 and saved.ingest_job_id is None and not saved.access_granted
    if mode == "incomplete":
        assert job.run_id not in await core.list_claimable_run_ids(
            p6_factory, include_acquisitions=True
        )
    else:
        assert (await core.get_run(p6_factory, job.run_id)).status is RunStatus.SUCCEEDED


async def test_wrong_cover_year_cannot_publish(p6_factory, setup_actions):
    job, worker, owner, _, calls, ingest, _ = await setup_actions(year=2023)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    saved = await finish_p1(p6_factory, job, worker, ingest)
    assert saved.stage == "awaiting_confirmation" and not saved.access_granted
    assert "cover_fiscal_year" in saved.reason and len(calls) == 3


async def expire_and_claim(factory, job, worker):
    async with factory() as session:
        await session.execute(
            text(
                "UPDATE runs SET lease_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE run_id=:id"
            ),
            {"id": job.run_id},
        )
        await session.commit()
    return await claim(factory, job, worker.instance_id)


@pytest.mark.parametrize("cancel", [False, True])
async def test_download_receipt_recovers_after_lost_settlement_without_new_http(
    p6_factory, setup_actions, monkeypatch, cancel
):
    job, worker, owner, _, calls, _, _ = await setup_actions()
    original = core.settle_and_succeed

    async def fail_settlement(*args, **kwargs):
        if kwargs.get("detail", {}).get("usage_schema") == "internal-http-v1":
            raise RuntimeError("isolated lost result transaction")
        return await original(*args, **kwargs)

    monkeypatch.setattr(core, "settle_and_succeed", fail_settlement)
    with pytest.raises(RuntimeError, match="lost result"):
        await worker.execute_run(job.run_id, owner["fencing_token"])
    assert len(calls) == 3
    monkeypatch.setattr(core, "settle_and_succeed", original)
    if cancel:
        await core.request_cancel(p6_factory, job.run_id)
    owner = await expire_and_claim(p6_factory, job, worker)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    assert len(calls) == 3
    saved = await load_job(p6_factory, job)
    if cancel:
        assert saved.binding_id is None and not saved.access_granted
        assert (await core.get_run(p6_factory, job.run_id)).status is RunStatus.CANCELED
    else:
        assert saved.binding_id is not None and saved.ingest_job_id is not None


async def test_partial_http_stays_unknown_after_takeover(p6_factory, setup_actions):
    job, worker, owner, source, calls, _, _ = await setup_actions(interrupted=True)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    owner = await expire_and_claim(p6_factory, job, worker)
    await worker.execute_run(job.run_id, owner["fencing_token"])
    steps = await core.list_steps(p6_factory, job.run_id)
    assert steps[2].status is StepStatus.UNKNOWN
    assert len(calls) == 3
    usage = source.usage(str(job.acquisition_id))
    assert usage["unconfirmed_requests"] == 1 and usage["observed_bytes"] >= 7
    assert (await load_job(p6_factory, job)).ingest_job_id is None
