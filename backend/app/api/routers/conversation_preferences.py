"""Opt-in authenticated management surface for cross-conversation preferences."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Query, Request

from app.api.envelope import make_router
from app.conversations.preferences import (
    ChangePreferenceSettings,
    ConfirmPreferredScope,
    PreferenceStore,
    PreferenceView,
)
from app.errors import NotFoundError

router = make_router(prefix="/memory-preferences", tags=["conversation-memory"])


async def _owner_store(request: Request) -> AsyncIterator[PreferenceStore]:
    principal = getattr(request.state, "product_principal", None)
    if not principal or not getattr(request.app.state, "conversation_preferences_enabled", False):
        raise NotFoundError("长期偏好管理未开启")
    async with request.app.state.ingest.factory() as db, db.begin():
        yield PreferenceStore(db, principal)


OwnerPreferences = Annotated[PreferenceStore, Depends(_owner_store, scope="function")]


@router.get("")
async def read_preferences(store: OwnerPreferences) -> PreferenceView:
    return await store.view()


@router.patch("")
async def update_settings(
    body: ChangePreferenceSettings, store: OwnerPreferences
) -> PreferenceView:
    return await store.set_enabled(body)


@router.put("/scope")
async def confirm_scope(body: ConfirmPreferredScope, store: OwnerPreferences) -> PreferenceView:
    return await store.set_scope(body)


@router.delete("/scope")
async def delete_scope(
    store: OwnerPreferences, revision: Annotated[int, Query(ge=0)]
) -> PreferenceView:
    return await store.delete_scope(revision)
