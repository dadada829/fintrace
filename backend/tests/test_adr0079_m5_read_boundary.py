"""Check the existing Run read boundary before any L4 product integration."""

from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models.runs import BudgetDimension, BudgetLedger, Run, RunEvent, RunStep
from app.runs import repository
from tests.p6_support import seed_principal
from tests.test_p7_read_model_integration import LIMITS, TOKEN_B, _headers, p7  # noqa: F401

pytestmark = pytest.mark.integration


async def _state(factory, run_id):
    """Comparing entire rows also detects changes to leases, receipts and timestamps."""
    async with factory() as db:
        snapshots = {"run_count": await db.scalar(select(func.count()).select_from(Run))}
        for model, order in (
            (Run, Run.run_id),
            (RunStep, RunStep.step_seq),
            (RunEvent, RunEvent.event_id),
            (BudgetLedger, BudgetLedger.entry_id),
        ):
            table = model.__table__
            rows = await db.scalars(
                select(func.to_jsonb(table.table_valued()))
                .where(model.run_id == run_id)
                .order_by(order)
            )
            snapshots[table.name] = rows.all()
        return snapshots


async def test_run_reads_and_revoked_replay_do_not_resume_or_charge(p7):  # noqa: F811
    factory, client = p7.factory, p7.client
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id=f"fact-{index}",
                operation="fake.noop@1",
                canonical_args={"index": index},
            )
            for index in range(2)
        ],
        budget_limits=LIMITS,
        execution_config={
            "action_registry_version": "m5-read-probe",
            "run_creator_id": "principal-b",
        },
    )
    run_id = run.run_id
    worker = "m5-read-probe"
    lease = await repository.claim_run(factory, run_id, worker_instance=worker, lease_ttl_s=120)
    assert lease is not None
    owner = {"worker_instance": worker, "fencing_token": lease[0]}
    step = await repository.get_next_step(factory, run_id, **owner)
    assert step is not None
    started = await repository.start_step(factory, run_id, step.step_id, **owner)
    ref = repository.make_ref(step.step_id, started.attempt, "unknown-response")
    await repository.reserve_budget(
        factory, run_id, ref=ref, reservations={BudgetDimension.TOKENS: Decimal(50)}, **owner
    )
    await repository.record_dispatch_intent(
        factory,
        run_id,
        step.step_id,
        attempt=started.attempt,
        ref=ref,
        request_fingerprint={"operation": started.operation},
        **owner,
    )
    await repository.mark_step_unknown(
        factory, run_id, step.step_id, reason="fixture response lost", **owner
    )

    before = await _state(factory, run_id)
    assert len(before["runs"]) == 1 and len(before["budget_ledger"]) == 1
    path = f"/api/v1/p7/runs/{run_id}"
    headers = _headers(TOKEN_B)
    snapshot = await client.get(path, headers=headers)
    assert snapshot.status_code == 200
    data = snapshot.json()["data"]
    assert data["status"] == "running"
    assert data["steps"][0]["status"] == "unknown"
    frozen = data["event_watermark"]
    first = await client.get(f"{path}/replay/page", params={"limit": 1}, headers=headers)
    assert first.status_code == 200
    cursor = first.json()["data"]["next_cursor"]
    assert cursor
    for _ in range(2):
        replay = await client.get(f"{path}/replay", params={"watermark": frozen}, headers=headers)
        assert replay.status_code == 200
        assert replay.json()["data"]["current_state"]["status"] == "running"
        cost = await client.get(f"{path}/cost", headers=headers)
        assert cost.status_code == 200
        assert cost.json()["data"]["budget"]["reserved"]["tokens"] == "50"
        assert cost.json()["data"]["budget"]["spent"]["tokens"] == "0"
    assert await repository.get_next_step(factory, run_id, **owner) is None
    assert await _state(factory, run_id) == before

    outsider_token = "p7-m5-fixture-other-owner-token-0123456789"
    await seed_principal(
        factory, token=outsider_token, permissions=["view", "view_run"], principal_id="principal-d"
    )
    access_paths = ((path, {}), (f"{path}/cost", {}), (f"{path}/replay/page", {"cursor": cursor}))
    for url, params in access_paths:
        denied = await client.get(url, params=params, headers=_headers(outsider_token))
        assert denied.status_code == 404
        assert denied.json().get("data") is None

    await seed_principal(factory, token=TOKEN_B, permissions=["view"], principal_id="principal-b")
    for url, params in access_paths:
        denied = await client.get(url, params=params, headers=headers)
        assert denied.status_code == 403
        assert denied.json().get("data") is None
    assert await _state(factory, run_id) == before
