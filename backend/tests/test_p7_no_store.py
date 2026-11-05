"""认证 JSON 响应 no-store 中间件回归。"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.testclient import TestClient

from app.api.middleware.no_store import NoStoreAuthenticatedJsonMiddleware


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(NoStoreAuthenticatedJsonMiddleware)

    @app.get("/json")
    async def json_endpoint():
        return JSONResponse({"ok": True})

    @app.get("/sse")
    async def sse_endpoint():
        async def stream():
            yield ": terminal\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app


def test_authenticated_json_gets_no_store_and_vary():
    response = TestClient(_app()).get("/json", headers={"Authorization": "Bearer x"})
    assert response.headers["cache-control"] == "no-store"
    assert "authorization" in response.headers["vary"].lower()


def test_anonymous_json_is_not_changed():
    response = TestClient(_app()).get("/json")
    assert "cache-control" not in response.headers


def test_sse_is_not_rewritten_to_no_store():
    response = TestClient(_app()).get("/sse", headers={"Authorization": "Bearer x"})
    assert response.headers.get("cache-control") != "no-store"
