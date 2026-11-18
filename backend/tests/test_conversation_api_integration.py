"""Exercise the product access boundary and session REST API."""

from contextlib import asynccontextmanager
from hashlib import sha256
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api import product_access
from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessEntry, AccessRegistry, ProductAccessMiddleware
from app.api.routers.conversations import router
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, ConversationsSection
from tests.conftest import make_env
from tests.test_conversation_repository import conversation_factory  # noqa: F401

PREFIX = "/api/v1"
COLLECTION = f"{PREFIX}/conversations"
ALICE = {"Authorization": "Bearer alice-token"}
BOB = {"Authorization": "Bearer bob-token"}


def build_app(monkeypatch, *, factory=None, enabled=True):
    visible = {"alice": set(), "bob": set()}

    async def allowed_documents(_factory, entry, *, db=None):
        return set(visible[entry.principal])

    monkeypatch.setattr(product_access, "allowed_documents", allowed_documents)
    app = FastAPI()
    app.state.ingest = SimpleNamespace(factory=factory)
    app.state.conversations_enabled = enabled
    app.state.config = ConfigManager(
        make_env(),
        file_config=ConfigFile(
            conversations=ConversationsSection(enabled=enabled, retention_days=30)
        ),
    )
    app.include_router(router, prefix=PREFIX)
    register_exception_handlers(app)
    app.add_middleware(
        ProductAccessMiddleware,
        prefix=PREFIX,
        registry=AccessRegistry(
            entries=[
                AccessEntry(
                    principal=name, token_sha256=sha256(f"{name}-token".encode()).hexdigest()
                )
                for name in visible
            ]
        ),
    )
    return app, visible


async def test_conversation_routes_reject_unauthenticated_and_cookie_cross_site_writes(monkeypatch):
    @asynccontextmanager
    async def unused_session():
        yield None

    app, _ = build_app(monkeypatch, factory=unused_session, enabled=False)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        assert (await client.get(COLLECTION)).status_code == 401
        assert (await client.post(COLLECTION, headers=ALICE, json={})).status_code == 403
        path = f"{COLLECTION}/{uuid4()}/turns"
        assert (await client.post(path, headers=ALICE, json={})).status_code == 403
        login = await client.post(
            f"{PREFIX}/product-session",
            headers={"X-Fintrace-Request": "1"},
            json={"token": "alice-token"},
        )
        assert login.status_code == 200
        app.state.conversations_enabled = True
        response = await client.post(
            COLLECTION, headers={"Authorization": "Basic unrelated"}, json={}
        )
        assert response.status_code == 403
        response = await client.post(COLLECTION, headers={"X-Fintrace-Request": "1"}, json={})
        # Correctly authorized writes reach request validation.
        assert response.status_code == 422


@pytest.mark.integration
async def test_session_lifecycle(conversation_factory, monkeypatch):  # noqa: F811
    app, visible = build_app(monkeypatch, factory=conversation_factory)
    first, second = map(str, (uuid4(), uuid4()))
    visible["alice"].update((UUID(first), UUID(second)))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        body = {"selected_doc_ids": [first]}
        assert (await client.post(COLLECTION, headers=BOB, json=body)).status_code == 403
        result = await client.post(COLLECTION, headers=ALICE, json=body)
        assert result.status_code == 201
        assert result.headers["cache-control"] == "no-store"
        session = result.json()["data"]
        assert session["expires_at"] is not None
        assert session["last_turn_seq"] == 0
        path = f"{COLLECTION}/{session['session_id']}"
        assert (await client.get(path, headers=BOB)).status_code == 404
        assert (await client.get(COLLECTION, headers=BOB)).json()["data"]["items"] == []
        visible["alice"].remove(UUID(first))
        recovered = (await client.get(path, headers=ALICE)).json()["data"]
        assert recovered["selected_doc_ids"] == [] and not recovered["scope_valid"]
        change = {"selected_doc_ids": [second], "expected_context_version": 0}
        updated = await client.patch(path, headers=ALICE, json=change)
        assert updated.status_code == 200
        assert updated.json()["data"]["context_version"] == 1
        assert updated.json()["data"]["scope_revision"] == 1
        assert (await client.patch(path, headers=ALICE, json=change)).status_code == 409
        assert (await client.delete(path, headers=ALICE)).status_code == 204
        assert (await client.get(path, headers=ALICE)).status_code == 404
