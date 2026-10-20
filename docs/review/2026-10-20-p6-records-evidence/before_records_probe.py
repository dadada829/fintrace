import json
import pytest
from sqlalchemy import text
from tests.p6_acceptance_support import acceptance as acceptance
from tests.p6_acceptance_support import create_workflow, execute

pytestmark = pytest.mark.integration

async def test_raw_persistence_does_not_contain_fixture_secret(acceptance, tmp_path, monkeypatch):
    ctx = acceptance
    secret = "fixture-before-result-password"
    path = tmp_path / "output.json"
    path.write_text(json.dumps({"result": {"password": secret}}), encoding="utf-8")
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(path))
    await ctx.runtime.client.close()
    run = await create_workflow(ctx, "query_facts")
    await execute(ctx, run)
    async with ctx.factory() as session:
        stored = (await session.scalars(text("SELECT row_to_json(t)::text FROM run_steps t WHERE run_id=:run"), {"run":run.run_id})).all()
    assert secret not in "\n".join(stored), "原始 run_steps 行含明文夹具密码"
