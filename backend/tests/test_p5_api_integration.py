"""Business API and SSE share the terminal immutable report version."""

from uuid import UUID, uuid4

import httpx
import pytest

from app.config.manager import ConfigManager
from app.config.models import RunsSection
from app.config.settings import EnvSettings
from app.main import create_app
from app.runs import repository as core
from app.runs.worker import RunWorker
from tests.conftest import make_config_file
from tests.test_p5_business import inputs
from tests.test_p5_workflow_integration import context as context

pytestmark = pytest.mark.integration


async def test_api_prepared_create_final_reads_and_sse_replay(context, tmp_path):
    config = make_config_file(
        tmp_path,
        runs=RunsSection(
            workflow_enabled=True,
            diligence_enabled=True,
            inline_worker=False,
            fake_provider_dir=str(tmp_path / "provider"),
        ).model_dump(),
    )
    app = create_app(
        EnvSettings(),
        config=ConfigManager(EnvSettings(), file_config=config),
        configure_logging=False,
        load_db_overrides=False,
        runs_session_factory=context.factory,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        body = {
            "kind": "due_diligence",
            "diligence": {"input_sha256": inputs().sha256, "create_request_id": str(uuid4())},
            "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
        }
        first = await client.post("/api/v1/runs", json=body)
        assert first.status_code == 202, first.text
        rid = first.json()["data"]["run_id"]
        second = await client.post("/api/v1/runs", json=body)
        assert second.json()["data"]["run_id"] == rid
        assert (await client.get(f"/api/v1/runs/{rid}/report")).status_code == 404
        worker = RunWorker(
            context.factory,
            registry=app.state.runs.registry,
            provider_root=str(tmp_path / "provider"),
            workflow_enabled=True,
        )
        claimed = await core.claim_run(
            context.factory,
            UUID(rid),
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        await worker.execute_run(UUID(rid), claimed[0])
        published = (await client.get(f"/api/v1/runs/{rid}/report")).json()["data"]
        assert published["report"]["status"] == "degraded"
        assert (await client.get(f"/api/v1/runs/{rid}/findings")).json()["data"][
            "sha256"
        ] == published["sha256"]
        citation = published["report"]["citations"][0]["citation_id"]
        assert (await client.get(f"/api/v1/runs/{rid}/citations/{citation}")).status_code == 200
        assert (await client.get(f"/api/v1/runs/{uuid4()}/citations/{citation}")).status_code == 404
        events = await client.get(f"/api/v1/runs/{rid}/events")
        assert "diligence_report_published" in events.text
        final = await core.get_run(context.factory, UUID(rid))
        replay = await client.get(
            f"/api/v1/runs/{rid}/events", headers={"Last-Event-ID": str(final.event_seq)}
        )
        assert "event:" not in replay.text
