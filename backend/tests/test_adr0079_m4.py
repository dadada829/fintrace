"""Isolated HTTP, persistence, and answer-path verification for MV2-M4."""

import asyncio
from uuid import uuid4

import httpx
import pytest

from app.api.routers.conversation_preferences import router
from app.conversations.preference_turn import PreferredScopeTurn
from app.conversations.preferences import (
    ChangePreferenceSettings,
    ConfirmPreferredScope,
    PreferenceStore,
)
from app.conversations.repository import ConversationRepository
from app.conversations.schemas import SubmitTurn
from app.conversations.service import delete_session
from app.db.models.conversations import ConversationSession
from app.errors import ForbiddenError, RunStateConflictError
from app.facts.models import Scope
from tests import adr0079_preferences_schema
from tests.test_adr0079_episodes import _schema
from tests.test_adr0079_m2_consumption import consumption  # noqa: F401
from tests.test_adr0079_publication import _FIRST_QUESTION, _stored
from tests.test_adr0079_storage import _set_epoch, _statement
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_api_integration import ALICE, BOB, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
_PATH = "/api/v1/memory-preferences"
_UNSCOPED = "Upload Test Inc. 2025年营业收入是多少"


def _settings(enabled, revision=0):
    return {"enabled": enabled, "settings_revision": revision}


def _scope(value="consolidated", *, settings=1, revision=0, active=True, confirmed=True):
    return {
        "value": value,
        "settings_revision": settings,
        "scope_revision": revision,
        "active": active,
        "confirmed": confirmed,
    }


async def _configured(factory, value=Scope.CONSOLIDATED):
    async with factory.begin() as db:
        store = PreferenceStore(db, "alice")
        await store.set_enabled(ChangePreferenceSettings.model_validate(_settings(True)))
        await store.set_scope(ConfirmPreferredScope.model_validate(_scope(value.value)))


async def test_consent_management_and_clearing_stored_value(conversation_factory, monkeypatch):  # noqa: F811
    app, _ = build_app(monkeypatch, factory=conversation_factory)
    app.include_router(router, prefix="/api/v1")
    await _schema(conversation_factory, adr0079_preferences_schema.upgrade)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        assert (await client.get(_PATH, headers=ALICE)).status_code == 403
        app.state.conversation_preferences_enabled = True
        assert (await client.get(_PATH)).status_code == 401
        default = await client.get(_PATH, headers=ALICE)
        assert default.headers["Cache-Control"] == "no-store"
        assert default.json()["data"]["enabled"] is False
        denied = await client.put(f"{_PATH}/scope", headers=ALICE, json=_scope(settings=0))
        assert denied.status_code == 403
        assert (await client.patch(_PATH, headers=ALICE, json=_settings(True))).status_code == 200
        for invalid in (_scope("untrusted text"), _scope(confirmed=False)):
            response = await client.put(f"{_PATH}/scope", headers=ALICE, json=invalid)
            assert response.status_code == 422
        response = await client.put(f"{_PATH}/scope", headers=ALICE, json=_scope())
        assert response.status_code == 200
        assert response.json()["data"]["preferred_scope"] == "consolidated"
        assert (await client.get(_PATH, headers=BOB)).json()["data"]["preferred_scope"] is None
        disabled = await client.patch(_PATH, headers=ALICE, json=_settings(False, 1))
        assert disabled.json()["data"]["enabled"] is False
        assert disabled.json()["data"]["preferred_scope"] == "consolidated"
        async with conversation_factory() as db:
            assert await PreferenceStore(db, "alice").active_scope() is None
        removed = await client.delete(f"{_PATH}/scope?revision=1", headers=ALICE)
        assert removed.status_code == 200 and removed.json()["data"]["scope_revision"] == 2
        assert removed.json()["data"]["preferred_scope"] is None
        assert (
            await client.patch(_PATH, headers=ALICE, json=_settings(True, 2))
        ).status_code == 200
        stale = await client.put(
            f"{_PATH}/scope", headers=ALICE, json=_scope(settings=3, revision=1)
        )
        assert stale.status_code == 409
    async with conversation_factory() as db:
        row = (
            await _statement(
                db, "SELECT preferred_scope, scope_confirmed_at, scope_active FROM user_memories"
            )
        ).one()
        assert tuple(row) == (None, None, False)


async def test_concurrent_management_compares_revision_and_individual_disable(conversation_factory):  # noqa: F811
    await _schema(conversation_factory, adr0079_preferences_schema.upgrade)
    await _configured(conversation_factory)

    async def manage(command):
        async with conversation_factory.begin() as db:
            return await PreferenceStore(db, "alice").set_scope(
                ConfirmPreferredScope.model_validate(command)
            )

    outcomes = await asyncio.gather(
        manage(_scope("parent", revision=1)),
        manage(_scope(revision=1, active=False)),
        return_exceptions=True,
    )
    assert sum(isinstance(outcome, RunStateConflictError) for outcome in outcomes) == 1
    changed = await manage(_scope(revision=2, active=False))
    assert changed.preferred_scope == Scope.CONSOLIDATED
    async with conversation_factory() as db:
        assert await PreferenceStore(db, "alice").active_scope() is None


@pytest.mark.parametrize(
    "scenario",
    [
        "used",
        "explicit",
        "no_material",
        "disable_before_execute",
        "disable_before_publish",
        "delete_before_publish",
        "edit_before_publish",
    ],
)
async def test_scope_applies_to_one_turn_with_current_evidence(
    consumption,  # noqa: F811
    scenario,
    monkeypatch,
):
    flow, writes, execute, _, _, _ = consumption
    await _schema(flow.factory, adr0079_preferences_schema.upgrade)
    preference = Scope.PARENT if scenario in {"explicit", "no_material"} else Scope.CONSOLIDATED
    await _configured(flow.factory, preference)
    question = _FIRST_QUESTION if scenario == "explicit" else _UNSCOPED
    body = SubmitTurn.model_validate(intent(question, version=1))
    scopes = []
    interrupted = "before_" in scenario
    if scenario == "disable_before_execute":
        previous_guard = flow._guard

        def disable_after_lookup(session, admitted):
            guard = previous_guard(session, admitted)

            async def check(db, step):
                if step == "temporary_preference":
                    async with flow.factory.begin() as settings_db:
                        await PreferenceStore(settings_db, "alice").set_enabled(
                            ChangePreferenceSettings.model_validate(_settings(False, 1))
                        )
                return await guard(db, step)

            return check

        monkeypatch.setattr(flow, "_guard", disable_after_lookup)

    async def counted(resolution, *args):
        scopes.append((resolution.parsed.constraints.scope, resolution.transient_preference))
        result = await execute(resolution, *args)
        if scenario.endswith("before_publish"):
            async with flow.factory.begin() as db:
                store = PreferenceStore(db, "alice")
                if scenario == "delete_before_publish":
                    await store.delete_scope(1)
                elif scenario == "edit_before_publish":
                    await store.set_scope(
                        ConfirmPreferredScope.model_validate(_scope("parent", revision=1))
                    )
                else:
                    await store.set_enabled(
                        ChangePreferenceSettings.model_validate(_settings(False, 1))
                    )
        return result

    turn = PreferredScopeTurn(flow, writes.session_id, body)
    if interrupted:
        with pytest.raises(ForbiddenError):
            await turn.submit(execute=counted, budget_seconds=15)
        failed = await turn.submit(execute=counted, budget_seconds=15)
        assert failed.execution_status == "failed" and failed.answer is None
    else:
        answer = await turn.submit(execute=counted, budget_seconds=15)
        assert await turn.submit(execute=counted, budget_seconds=15) == answer
        assert answer.sufficiency == "sufficient"
        assert answer.answer["evidence"]["answer_slots"][0]["value"] == "100"

    expected = {
        "used": (Scope.CONSOLIDATED, True),
        "explicit": (Scope.CONSOLIDATED, False),
        "no_material": (None, False),
        "disable_before_publish": (Scope.CONSOLIDATED, True),
        "delete_before_publish": (Scope.CONSOLIDATED, True),
        "edit_before_publish": (Scope.CONSOLIDATED, True),
    }
    assert scopes == ([] if scenario == "disable_before_execute" else [expected[scenario]])
    session, row, _, _, model_calls = await _stored(flow, writes, seq=2)
    assert model_calls == 0
    async with flow.factory() as db:
        parsed, snapshot = (
            await _statement(
                db,
                "SELECT parsed_question, evidence_snapshot FROM conversation_turns "
                "WHERE turn_id=:id",
                id=row.turn_id,
            )
        ).one()
        seqs = (
            (await _statement(db, "SELECT source_seq FROM memory_episodes ORDER BY source_seq"))
            .scalars()
            .all()
        )
        if scenario == "used":
            assert session.context["blocked_reason"] == "temporary_preference_used"
            assert all(value is None for value in session.context["focus"].values())
            assert row.memory_focus is None and seqs == [1]
            assert parsed["temporary_preference_used"]
            assert parsed["query"]["constraints"]["scope"] is None
        elif interrupted:
            assert row.answer_snapshot is None and row.memory_focus is None and snapshot is None
            assert seqs == [1] and session.last_turn_seq == 1
        else:
            assert seqs == [1, 2]


async def test_explicit_preference_survives_session_deletion(consumption):  # noqa: F811
    flow, writes, execute, _, doc_id, _ = consumption
    await _schema(flow.factory, adr0079_preferences_schema.upgrade)
    await _configured(flow.factory)
    other = uuid4()
    async with flow.factory() as db:
        await delete_session(ConversationRepository(db, "alice"), writes.session_id)
    async with flow.factory.begin() as db:
        db.add(
            ConversationSession(session_id=other, principal_id="alice", selected_doc_ids=[doc_id])
        )
        await db.flush()
        await _set_epoch(db, other)
    turn = PreferredScopeTurn(flow, other, SubmitTurn.model_validate(intent(_UNSCOPED)))

    async def pinned(resolution, *args):
        assert resolution.transient_preference
        return await execute(resolution, *args)

    assert (await turn.submit(execute=pinned, budget_seconds=15)).sufficiency == "sufficient"
