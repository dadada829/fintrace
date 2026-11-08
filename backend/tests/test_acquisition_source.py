"""Durable source accounting and true stdio; captured development metadata only.

HTTP transports and PDF bytes in unit checks are isolated synthetic test data.
They do not count toward official-source or independent G1/G2 acceptance.
"""

import asyncio
import hashlib
import json
import os
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.acquisition.contracts import (
    AcquisitionRequest,
    IssuerRecord,
    SourcePolicy,
    digest,
    select_candidate,
)
from app.acquisition.http import QualifiedReportDownloader, SourceHTTP
from app.acquisition.service import AcquisitionToolService
from app.acquisition.source_store import (
    SourceDeployment,
    SourceLimitError,
    SourceStore,
    SourceUnknownError,
)
from app.acquisition.tools import build_tool_registry
from app.mcp.client import McpClientPool
from app.mcp.report_store import initialize_store
from tests.test_p6_report_stdio import client_for as report_client_for
from tests.test_p6_report_store import manifest as report_manifest
from tests.test_p6_report_store import wire_for

FIXTURES = Path(__file__).parent / "fixtures/acquisition"


@pytest.fixture
def make_store(tmp_path):
    def create(**limits):
        path = tmp_path / (uuid.uuid4().hex + ".json")
        manifest = SourceDeployment(
            deployment_id=uuid.uuid4().hex,
            root=str(tmp_path / uuid.uuid4().hex),
            enabled=True,
            policy=SourcePolicy(qualification_reference="development-capture-v1", **limits),
        )
        raw = manifest.model_dump_json().encode()
        path.write_bytes(raw)
        return SourceStore.initialize(path, hashlib.sha256(raw).hexdigest())

    return create


@pytest.fixture
def unpaced(monkeypatch):
    async def no_wait(self):
        pass

    monkeypatch.setattr(SourceStore, "pace", no_wait)


def search_input(store, *, code="600519", namespace="cn-sse"):
    intent = AcquisitionRequest(
        request_id=uuid.uuid4(), issuer={"namespace": namespace, "value": code}, fiscal_year=2024
    ).freeze(datetime(2026, 11, 8, tzinfo=UTC))
    rows = json.loads((FIXTURES / f"issuer-{code}-v1.json").read_bytes())
    row = next(row for row in rows if row["code"] == code and row["category"] == "A股")
    issuer = IssuerRecord(
        issuer=intent.issuer,
        name=row["zwjc"],
        org_id=row["orgId"],
        observed_at=intent.as_of,
        source_record_sha256=digest(row),
    )
    return {
        "acquisition_id": str(uuid.uuid4()),
        "intent": intent.model_dump(mode="json"),
        "issuer": issuer.model_dump(mode="json"),
        "source_policy_sha256": store.manifest.policy.sha256,
    }


def captured_transport(calls, code="600519"):
    def handler(request):
        calls.append(str(request.url))
        if request.method == "GET":
            # Explicitly synthetic attachment for transport accounting, not P1.
            return httpx.Response(
                200,
                headers={"Content-Type": "application/pdf"},
                stream=httpx.ByteStream(b"%PDF-1.7\nsynthetic\n%%EOF"),
            )
        kind = "issuer" if "topSearch" in str(request.url) else "announcements"
        return httpx.Response(
            200, stream=httpx.ByteStream((FIXTURES / f"{kind}-{code}-v1.json").read_bytes())
        )

    return httpx.MockTransport(handler)


async def seed_discovery(store, arguments=None):
    args = arguments or search_input(store)
    calls = []
    async with httpx.AsyncClient(transport=captured_transport(calls)) as client:
        service = AcquisitionToolService(store, SourceHTTP(store, client))
        call_id = str(uuid.uuid4())
        output = await service.execute(
            "search_reports", args, call_id=call_id, fingerprint="a" * 64
        )
    assert output["ok"], output
    return args, call_id, output, calls


async def test_discovery_and_download_share_budget_after_restart(make_store, unpaced):
    store = make_store(max_http_requests=2)
    args, _, output, calls = await seed_discovery(store)
    restarted = SourceStore(store.path, store.expected_sha256)
    from app.acquisition.contracts import AcquisitionIntent, DiscoveryResult

    intent = AcquisitionIntent.model_validate(args["intent"])
    chosen = select_candidate(intent, DiscoveryResult.model_validate(output["result"]["discovery"]))
    async with httpx.AsyncClient(transport=captured_transport(calls)) as client:
        with pytest.raises(SourceLimitError, match="额度"):
            await QualifiedReportDownloader(SourceHTTP(restarted, client)).download(
                args["acquisition_id"], "b" * 64, intent, chosen.candidate
            )
    assert len(calls) == 2
    assert restarted.usage(args["acquisition_id"])["http_requests"] == 2


async def test_completed_transfer_replays_without_network_and_keeps_receipt(make_store, unpaced):
    store = make_store()
    args, _, output, calls = await seed_discovery(store)
    from app.acquisition.contracts import AcquisitionIntent, DiscoveryResult

    intent = AcquisitionIntent.model_validate(args["intent"])
    candidate = select_candidate(
        intent, DiscoveryResult.model_validate(output["result"]["discovery"])
    ).candidate
    async with httpx.AsyncClient(transport=captured_transport(calls)) as client:
        downloader = QualifiedReportDownloader(SourceHTTP(store, client))
        receipt = await downloader.download(args["acquisition_id"], "b" * 64, intent, candidate)
        again = await downloader.download(args["acquisition_id"], "b" * 64, intent, candidate)
        assert receipt == again
        assert downloader.path(receipt).read_bytes().startswith(b"%PDF-")
    usage = store.usage(args["acquisition_id"])
    assert len(calls) == usage["http_requests"] == 3
    assert usage["unconfirmed_requests"] == 0
    assert usage["observed_bytes"] == usage["confirmed_bytes"]


class InterruptedStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"partial"
        raise httpx.ReadError("isolated transport interruption")


async def test_interrupted_request_keeps_consumption_and_never_blindly_resends(make_store, unpaced):
    store = make_store()
    store.register_task("task", {"scope": "synthetic"})
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, stream=InterruptedStream())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        http = SourceHTTP(store, client)
        with pytest.raises(httpx.ReadError):
            await http.post("task", http.policy.issuer_url, {"keyWord": "600519"})
        restarted = SourceHTTP(SourceStore(store.path, store.expected_sha256), client)
        with pytest.raises(SourceUnknownError):
            await restarted.post("task", http.policy.issuer_url, {"keyWord": "600519"})
    assert len(calls) == 1
    assert store.usage("task") == {
        "http_requests": 1,
        "confirmed_bytes": 0,
        "unconfirmed_requests": 1,
        "observed_bytes": 7,
    }
    assert store.staging_bytes() == 7


@pytest.mark.parametrize("limits", [{"max_metadata_bytes": 5}, {"max_staging_bytes": 5}])
async def test_actual_received_bytes_obey_frozen_capacity(make_store, unpaced, limits):
    store = make_store(**limits)
    store.register_task("task", {"scope": "synthetic"})
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=httpx.ByteStream(b"123456"))
        )
    ) as client:
        with pytest.raises(SourceLimitError, match="容量"):
            await SourceHTTP(store, client).post("task", store.manifest.policy.issuer_url, {})
    assert store.usage("task")["observed_bytes"] == 6
    assert store.usage("task")["unconfirmed_requests"] == 1
    assert store.staging_bytes() <= 5


async def test_two_instances_serialize_and_share_source_interval(make_store):
    store = make_store()
    store.register_task("task", {"scope": "synthetic"})
    starts = []

    def handler(request):
        starts.append(time.monotonic())
        return httpx.Response(200, stream=httpx.ByteStream(b"{}"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        a = SourceHTTP(store, client)
        b = SourceHTTP(SourceStore(store.path, store.expected_sha256), client)
        await asyncio.gather(
            a.post("task", a.policy.issuer_url, {"page": "1"}),
            b.post("task", b.policy.issuer_url, {"page": "2"}),
        )
    assert len(starts) == 2 and starts[1] - starts[0] >= 0.99
    assert store.usage("task")["http_requests"] == 2


async def test_expired_staging_is_removed_without_resetting_quota(make_store, unpaced):
    store = make_store()
    args, _, output, calls = await seed_discovery(store)
    refs = output["result"]["evidence_refs"]
    for ref in refs:
        os.utime(store.root / "metadata" / ref, (0, 0))
    async with store.transfer_lock():
        assert store.cleanup_expired() == len(refs)
    assert store.usage(args["acquisition_id"])["http_requests"] == 2
    async with httpx.AsyncClient(transport=captured_transport(calls)) as client:
        with pytest.raises(FileNotFoundError):
            await SourceHTTP(store, client).post(
                args["acquisition_id"],
                store.manifest.policy.issuer_url,
                {"keyWord": "600519", "maxNum": "10"},
            )
    assert len(calls) == 2


async def test_known_http_failure_is_receipted_without_retry(make_store, unpaced):
    store = make_store()
    store.register_task("task", {"scope": "synthetic"})
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503, stream=httpx.ByteStream(b"temporarily unavailable"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        http = SourceHTTP(store, client)
        for _ in range(2):
            with pytest.raises(ValueError, match="503"):
                await http.post("task", http.policy.issuer_url, {})
    assert len(calls) == 1 and store.usage("task")["unconfirmed_requests"] == 0


def source_pool(store):
    return McpClientPool(
        registry=build_tool_registry(store.manifest.policy),
        command=[
            sys.executable,
            "-m",
            "app.mcp.acquisition_server",
            "--manifest",
            str(store.path),
            "--sha256",
            store.expected_sha256,
        ],
    )


async def test_true_stdio_metadata_and_receipt_survive_restart_alongside_export(
    make_store, unpaced, tmp_path
):
    store = make_store()
    args, original_id, original, calls = await seed_discovery(store)
    from app.acquisition.contracts import AcquisitionIntent, DiscoveryResult

    intent = AcquisitionIntent.model_validate(args["intent"])
    candidate = select_candidate(
        intent, DiscoveryResult.model_validate(original["result"]["discovery"])
    ).candidate
    config = report_manifest(tmp_path)
    initialize_store(config)
    report = report_client_for(config)
    source = source_pool(store)
    metadata_id = str(uuid.uuid4())
    try:
        metadata, exported = await asyncio.gather(
            source.call_tool(
                "get_report_metadata",
                {
                    "discovery_fingerprint": "a" * 64,
                    "candidate_id": candidate.candidate_id,
                    "source_record_sha256": candidate.source_record_sha256,
                },
                call_id=metadata_id,
                request_fingerprint="b" * 64,
            ),
            report.call_tool(
                "export_report",
                wire_for(config).model_dump(mode="json"),
                call_id=str(uuid.uuid4()),
                request_fingerprint="c" * 64,
            ),
        )
        assert metadata.structured["result"]["additional_http_requests"] == 0
        assert (
            metadata.structured["result"]["source_record"]["announcementId"]
            == candidate.candidate_id
        )
        assert exported.structured["result"]["outcome"] == "created"
    finally:
        await asyncio.gather(source.close(), report.close())
    restarted = source_pool(store)
    try:
        receipt = await restarted.call_tool(
            "get_tool_receipt",
            {
                "request_fingerprint": "a" * 64,
                "call_id": original_id,
            },
            call_id=str(uuid.uuid4()),
            request_fingerprint="d" * 64,
        )
        assert receipt.structured["result"]["original_result"] == original["result"]
        replay = await restarted.call_tool(
            "get_report_metadata",
            {
                "discovery_fingerprint": "a" * 64,
                "candidate_id": candidate.candidate_id,
                "source_record_sha256": candidate.source_record_sha256,
            },
            call_id=metadata_id,
            request_fingerprint="b" * 64,
        )
        assert replay.structured == metadata.structured
    finally:
        await restarted.close()
    assert len(calls) == store.usage(args["acquisition_id"])["http_requests"] == 2


async def test_started_mcp_call_remains_unknown_and_is_not_reexecuted(make_store, unpaced):
    store = make_store()
    args = search_input(store)
    call_id = str(uuid.uuid4())
    store.begin_call("a" * 64, call_id, "search_reports", args)
    calls = []
    async with httpx.AsyncClient(transport=captured_transport(calls)) as client:
        service = AcquisitionToolService(store, SourceHTTP(store, client))
        with pytest.raises(SourceUnknownError):
            await service.execute("search_reports", args, call_id=call_id, fingerprint="a" * 64)
        receipt = await service.execute(
            "get_tool_receipt",
            {"call_id": call_id, "request_fingerprint": "a" * 64},
            call_id=str(uuid.uuid4()),
            fingerprint="b" * 64,
        )
    assert not receipt["result"]["found"] and receipt["result"]["pending_unknown"]
    assert not calls
