"""Real application/API/P4/P1 assembly; explicit offline transport and parser.

These are engineering checks, not independent official-source G1/G2 acceptance.
"""

import asyncio
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.acquisition.directory import IssuerDirectory
from app.acquisition.http import SourceHTTP
from app.acquisition.runtime import assemble_acquisition
from app.acquisition.service import AcquisitionToolService
from app.api.product_access import AccessEntry, AccessRegistry
from app.config.manager import ConfigManager
from app.config.models import AcquisitionSection, IngestSection, RunsSection
from app.db.models.acquisition import AcquisitionJob
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.governance import AuditLog
from app.db.models.index_jobs import IndexJob, ProductModelCall
from app.db.models.jobs import IngestJob, ProcessingPolicy
from app.ingest.jobs import IngestRuntime
from app.main import create_app
from tests.conftest import make_config_file, make_env, make_registry
from tests.p6_support import seed_principal
from tests.test_acquisition_actions_integration import LocalToolClient, synthetic_parse
from tests.test_acquisition_source import captured_transport, search_input
from tests.test_acquisition_source import make_store as make_store
from tests.test_acquisition_source import unpaced as unpaced

pytestmark = pytest.mark.integration
TOKEN = "isolated-product-acquisition-token"
OTHER_TOKEN = "isolated-other-product-token"


def freeze(path, model):
    raw = model.model_dump_json().encode()
    path.write_bytes(raw)
    return str(path), hashlib.sha256(raw).hexdigest()


@pytest.fixture
def deployment(tmp_path, make_store):
    source = make_store()
    args = search_input(source)
    directory_file, directory_sha = freeze(
        tmp_path / "directory.json", IssuerDirectory(records=[args["issuer"]])
    )
    entries = [
        AccessEntry(
            principal=creator,
            token_sha256=hashlib.sha256(token.encode()).hexdigest(),
            acquire=True,
            governance_principal_id="local-operator",
        )
        for creator, token in [("product-user", TOKEN), ("other-user", OTHER_TOKEN)]
    ]
    access_file, access_sha = freeze(tmp_path / "access.json", AccessRegistry(entries=entries))
    config = make_config_file(
        tmp_path,
        acquisition=AcquisitionSection(
            enabled=True,
            source_manifest_file=str(source.path),
            source_manifest_sha256=source.expected_sha256,
            issuer_directory_file=directory_file,
            issuer_directory_sha256=directory_sha,
        ),
        ingest=IngestSection(
            product_access_file=access_file,
            product_access_sha256=access_sha,
            indexing_poll_s=0.05,
            ocr_enabled=False,
        ),
        runs=RunsSection(inline_worker=False, scanner_poll_s=0.05),
    )
    return source, args, config


@pytest.fixture
def application(p6_factory, tmp_path, monkeypatch, unpaced):
    calls = []

    def http_client():
        return httpx.AsyncClient(transport=captured_transport(calls))

    def mcp_client(**kwargs):
        # Explicit in-process transport substitute; production still uses stdio.
        source = current_source[0]

        class LocalClient(LocalToolClient):
            async def close(self):
                await self.service.http.client.aclose()

        return LocalClient(
            AcquisitionToolService(source, SourceHTTP(source, http_client())), current_mode[0]
        )

    class OfflineIngest(IngestRuntime):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, parser=synthetic_parse, **kwargs)

    current_source = []
    current_mode = []
    monkeypatch.setattr("app.acquisition.runtime.source_client", http_client)
    monkeypatch.setattr("app.acquisition.runtime.McpClientPool", mcp_client)
    monkeypatch.setattr("app.main.IngestRuntime", OfflineIngest)
    monkeypatch.setattr("app.main._init_database", lambda _: p6_factory.kw["bind"])

    @asynccontextmanager
    async def start(source, config, *, inline=False, result_mode=""):
        current_source[:] = [source]
        current_mode[:] = [result_mode]
        config.runs.inline_worker = inline
        settings = make_env()
        app = create_app(
            settings,
            config=ConfigManager(settings, file_config=config),
            configure_logging=False,
            load_db_overrides=False,
            health_registry=make_registry(),
            ingest_session_factory=p6_factory,
            runs_session_factory=p6_factory,
        )
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
                headers={"Authorization": "Bearer " + TOKEN},
            ) as client,
        ):
            yield app, client, calls

    return start


async def test_app_api_freezes_retries_cancel_and_owner_scope(p6_factory, deployment, application):
    source, args, config = deployment
    await seed_principal(p6_factory)
    body = {k: v for k, v in args["intent"].items() if k != "as_of"}
    async with application(source, config) as (app, client, calls):
        response = await client.post("/api/v1/report-acquisitions", json=body)
        assert response.status_code == 202, response.text
        created = response.json()["data"]
        identifier = created["acquisition_id"]
        assert created["stage"] == "accepted" and created["doc_id"] is None
        assert created["processing_policy"] == "parse_only"
        assert app.state.runs.acquisition_registry is app.state.acquisition.registry
        repeated = await client.post("/api/v1/report-acquisitions", json=body)
        assert repeated.json()["data"] == created
        # Directory replacement must not rewrite a request's frozen identity/cutoff.
        app.state.acquisition.directory = IssuerDirectory(records=[])
        assert (await client.post("/api/v1/report-acquisitions", json=body)).json()[
            "data"
        ] == created
        conflict = await client.post(
            "/api/v1/report-acquisitions", json={**body, "fiscal_year": 2023}
        )
        assert conflict.status_code == 409
        other = await client.get(
            f"/api/v1/report-acquisitions/{identifier}",
            headers={"Authorization": "Bearer " + OTHER_TOKEN},
        )
        assert other.status_code == 404
        canceled = await client.post(f"/api/v1/report-acquisitions/{identifier}/cancel")
        assert canceled.status_code == 202 and canceled.json()["data"]["cancel_requested"]
        assert not calls


async def test_inline_app_publishes_parse_only_and_survives_reconstruction(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config, inline=True) as (_, client, calls):
        created = await client.post("/api/v1/report-acquisitions", json=args["intent"])
        assert created.status_code == 202, created.text
        identifier = created.json()["data"]["acquisition_id"]
        async with asyncio.timeout(20):
            while True:
                status = (await client.get(f"/api/v1/report-acquisitions/{identifier}")).json()[
                    "data"
                ]
                assert status["run_status"] != "failed", status
                if status["run_status"] == "succeeded":
                    break
                await asyncio.sleep(0.03)
        assert status["stage"] == "completed" and status["access_granted"]
        assert status["binding_status"] == "content_verified"
        assert status["doc_id"] is not None
        recent = (await client.get("/api/v1/report-acquisitions")).json()["data"]
        assert recent["acquisitions"] == [status]
        assert recent["limit"] == 50
        docs = (await client.get("/api/v1/product-documents")).json()["data"]["documents"]
        assert [d["doc_id"] for d in docs] == [status["doc_id"]]
        assert len(calls) == 3
    async with application(source, config) as (_, client, calls):
        restored = (await client.get(f"/api/v1/report-acquisitions/{identifier}")).json()["data"]
        assert restored == status
        assert len(calls) == 3
    async with p6_factory() as session:
        p1 = (await session.scalars(select(IngestJob))).one()
        assert p1.processing_policy is ProcessingPolicy.PARSE_ONLY
        for model in (FactProductionJob, IndexJob, ProductModelCall):
            assert await session.scalar(select(func.count()).select_from(model)) == 0


async def test_recent_acquisitions_names_order_limit_and_creator(
    p6_factory, deployment, application
):
    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (_, client, calls):
        assert (await client.get("/api/v1/report-acquisitions")).json()["data"][
            "acquisitions"
        ] == []
        jobs = []
        for year in (2023, 2024):
            body = {**args["intent"], "request_id": str(uuid.uuid4()), "fiscal_year": year}
            result = await client.post("/api/v1/report-acquisitions", json=body)
            assert result.status_code == 202, result.text
            jobs.append(result.json()["data"])
        recent = (await client.get("/api/v1/report-acquisitions?limit=1")).json()["data"]
        assert recent == {"acquisitions": [jobs[-1]], "limit": 1}
        assert recent["acquisitions"][0]["issuer_name"] == args["issuer"]["name"]
        all_recent = (await client.get("/api/v1/report-acquisitions")).json()["data"]
        assert all_recent["acquisitions"] == list(reversed(jobs))
        other = await client.get(
            "/api/v1/report-acquisitions", headers={"Authorization": "Bearer " + OTHER_TOKEN}
        )
        assert other.status_code == 200
        assert other.json()["data"]["acquisitions"] == []
        for limit in (0, 101):
            assert (
                await client.get(f"/api/v1/report-acquisitions?limit={limit}")
            ).status_code == 422
        assert not calls


async def test_concurrent_runtime_start_has_one_genesis(p6_factory, deployment):
    _, _, config = deployment
    runtimes = await asyncio.gather(*(assemble_acquisition(p6_factory, config) for _ in range(4)))
    try:
        async with p6_factory() as session:
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(
                        AuditLog.chain_id == "report-acquisition", AuditLog.event_type == "genesis"
                    )
                )
                == 1
            )
    finally:
        await asyncio.gather(*(runtime.close() for runtime in runtimes))


async def test_disabled_source_allows_readback_and_same_request_only(
    p6_factory, deployment, application, monkeypatch
):
    from app.acquisition.source_store import SourceLimitError

    source, args, config = deployment
    await seed_principal(p6_factory)
    async with application(source, config) as (app, client, calls):
        created = (await client.post("/api/v1/report-acquisitions", json=args["intent"])).json()[
            "data"
        ]

        def disabled():
            raise SourceLimitError("该来源当前停用")

        monkeypatch.setattr(app.state.acquisition.source, "require_enabled", disabled)
        assert (await client.post("/api/v1/report-acquisitions", json=args["intent"])).json()[
            "data"
        ] == created
        new = await client.post(
            "/api/v1/report-acquisitions", json={**args["intent"], "request_id": str(uuid.uuid4())}
        )
        assert new.status_code == 422
        assert (
            await client.get(f"/api/v1/report-acquisitions/{created['acquisition_id']}")
        ).status_code == 200
        async with p6_factory() as session:
            assert await session.scalar(select(func.count()).select_from(AcquisitionJob)) == 1
        assert not calls


async def test_standalone_worker_boots_and_stops_from_deployment(deployment, tmp_path):
    url = os.environ.get("FINTRACE_ACQUISITION_STARTUP_DATABASE")
    if not url:
        pytest.skip("需要显式新建的获取启动测试库，不能扫描默认业务库")
    assert re.fullmatch(r"fintrace_acq_assembly_[0-9a-f]{12}", make_url(url).database)
    source, _, config = deployment
    config_file = tmp_path / "worker-config.json"
    config_file.write_text(config.model_dump_json(), encoding="utf-8")
    env = {
        **os.environ,
        "FINTRACE_DATABASE_URL": url,
        "FINTRACE_ENV": "test",
        "FINTRACE_CONFIG_FILE": str(config_file),
        "FINTRACE_LOG_LEVEL": "INFO",
        "FINTRACE_LOG_FORMAT": "json",
        "PYTHONUTF8": "1",
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.runs.worker",
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        **({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}),
    )
    messages = []
    try:
        async with asyncio.timeout(20):
            while True:
                line = await process.stdout.readline()
                assert line, (process.returncode, messages)
                message = json.loads(line)
                messages.append(message)
                if message.get("message") == "p4 worker 已启动":
                    break
        process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
        output = await asyncio.wait_for(process.communicate(), timeout=20)
        assert process.returncode == 0, (messages, output)
        assert "p4 worker 已停止" in output[0].decode("utf-8")
        with source.connect() as conn:
            assert conn.execute("SELECT count(*) FROM requests").fetchone()[0] == 0
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
