"""TraceID 中间件测试。

覆盖三件事：
1. 无传入时自动生成，并在响应头回写
2. 有合法传入时沿用（跨服务串联的前提）
3. 非法传入被拒绝（防日志注入 / 防超长值撑爆日志）

第 3 条是安全项而不是功能项：trace_id 会被原样写进日志，如果不校验，
攻击者可以用 CRLF 伪造日志行，把真实攻击痕迹埋掉。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.api.envelope import make_router
from app.observability.context import get_trace_id
from tests.conftest import build_app, reset_config

TRACE_HEADER = "X-Trace-Id"


@pytest.fixture
def trace_router() -> object:
    """暴露端点内部 trace_id 与上下文可见性的路由。"""
    router = make_router(prefix="/__trace__")

    @router.get("/whoami")
    async def _whoami() -> dict[str, str | None]:
        return {"trace_id_in_context": get_trace_id()}

    @router.get("/sse")
    async def _sse() -> object:
        """模拟 SSE 端点（async generator）：验证中间件不会破坏流式响应。"""
        from starlette.responses import StreamingResponse

        from app.observability.sse import format_sse

        async def _gen():
            yield format_sse("node_started", {"node": "plan_generation"})
            yield format_sse("node_finished", {"node": "plan_generation"})

        return StreamingResponse(_gen(), media_type="text/event-stream")

    return router


def _app(tmp_app_dir, trace_router) -> FastAPI:
    return build_app(tmp_app_dir, extra_router=trace_router)


def test_generates_trace_id_when_absent(tmp_app_dir, trace_router):
    with TestClient(_app(tmp_app_dir, trace_router)) as client:
        response = client.get("/__trace__/whoami")

    trace_id = response.headers.get(TRACE_HEADER)
    assert trace_id, "缺少 X-Trace-Id 响应头"
    assert len(trace_id) == 32  # secrets.token_hex(16)
    assert response.json()["data"]["trace_id_in_context"] == trace_id
    reset_config()


def test_propagates_valid_incoming_trace_id(tmp_app_dir, trace_router):
    supplied = "client-supplied-abc123"
    with TestClient(_app(tmp_app_dir, trace_router)) as client:
        response = client.get("/__trace__/whoami", headers={TRACE_HEADER: supplied})

    assert response.headers[TRACE_HEADER] == supplied
    assert response.json()["data"]["trace_id_in_context"] == supplied
    assert response.json()["trace_id"] == supplied
    reset_config()


@pytest.mark.parametrize(
    "malicious",
    [
        "evil\r\ninjected-header: 1",  # CRLF 注入：伪造日志行 / 响应头
        "a" * 200,  # 超长值：撑爆日志存储
        "has space",  # 非法字符
        "semi;colon",  # 非法字符
        "",  # 空值
        "   ",  # 仅空白
    ],
)
def test_rejects_malicious_incoming_trace_id(tmp_app_dir, trace_router, malicious: str) -> None:
    with TestClient(_app(tmp_app_dir, trace_router)) as client:
        response = client.get("/__trace__/whoami", headers={TRACE_HEADER: malicious})

    got = response.headers[TRACE_HEADER]
    assert got != malicious
    assert "\r" not in got and "\n" not in got
    assert len(got) <= 64
    # 被拒绝后应该是自动生成一个合法的 trace_id，而不是留空
    assert len(got) == 32
    reset_config()


def test_contextvar_reset_after_request(tmp_app_dir, trace_router):
    """请求结束后必须重置上下文，否则下一个请求可能继承上一个的 trace_id。"""
    with TestClient(_app(tmp_app_dir, trace_router)) as client:
        first = client.get("/__trace__/whoami").headers[TRACE_HEADER]
        second = client.get("/__trace__/whoami").headers[TRACE_HEADER]

    assert first != second, "两次请求得到了相同的自动生成 trace_id，上下文未隔离"
    reset_config()


def test_sse_response_passes_through_with_trace(tmp_app_dir, trace_router):
    """SSE（async generator）端点不被信封包装破坏，且事件里带 trace_id。

    这一条守的是一个具体的历史坑：如果把 async generator 端点用普通
    coroutine 包一层，FastAPI 会把它当普通返回值去序列化并报错。
    """
    with TestClient(_app(tmp_app_dir, trace_router)) as client:
        response = client.get("/__trace__/sse")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    text = response.text
    assert "event: node_started" in text
    assert "event: node_finished" in text
    # SSE 事件需要带 trace_id —— 前端才能把事件与后端日志对上
    assert response.headers[TRACE_HEADER] in text
    reset_config()


def test_trace_header_name_is_configurable(tmp_app_dir):
    """trace 头名可配置，且响应头按配置的名字回写。"""
    from app.config.models import ConfigFile, HttpSection, StorageSection

    config_file = ConfigFile(
        http=HttpSection(trace_header="X-Request-Id"),
        storage=StorageSection(data_dir=str(tmp_app_dir), min_free_mb=0),
    )
    app = build_app(tmp_app_dir, config_file=config_file)
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert "X-Request-Id" in response.headers
    assert TRACE_HEADER not in response.headers
    reset_config()


def test_non_http_scope_passes_through(tmp_app_dir):
    """lifespan 等非 http scope 必须直接放行，否则服务起不来。"""
    app = _app(tmp_app_dir, make_router())
    # TestClient 的上下文管理器会跑完整 lifespan；能正常进出即证明未被拦截
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
    reset_config()


def test_json_error_response_also_has_trace_header(tmp_app_dir, trace_router):
    """异常路径也必须回写 trace 头，否则报障时拿不到 trace_id。"""
    router = make_router(prefix="/__trace_err__")

    @router.get("/boom")
    async def _boom() -> JSONResponse:
        raise RuntimeError("boom")

    app = build_app(tmp_app_dir, extra_router=router)
    # raise_server_exceptions=False：Starlette 在发出 500 后仍会重抛异常，
    # 默认的 TestClient 会把它暴露成测试失败；这里要验的是响应本身。
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/__trace_err__/boom")

    assert response.status_code == 500
    assert response.headers.get(TRACE_HEADER) == response.json()["trace_id"]
    reset_config()


def test_http_scope_state_exposes_trace_id(tmp_app_dir):
    """scope["state"] 里也要有 trace_id，作为 contextvar 的兜底来源。"""
    router = make_router(prefix="/__state__")

    @router.get("/state")
    async def _state(request: Request) -> dict[str, str | None]:
        return {"from_state": getattr(request.state, "trace_id", None)}

    app = build_app(tmp_app_dir, extra_router=router)
    with TestClient(app) as client:
        body = client.get("/__state__/state").json()

    assert body["data"]["from_state"] == body["trace_id"]
    reset_config()


def test_skip_paths_use_prefix_matching(tmp_app_dir, caplog):
    """跳过清单是前缀匹配：/healthz 必须覆盖 /healthz/error-codes。

    精确匹配时，探针的子路径会悄悄进访问日志；等访问日志被探针刷屏时，
    很难联想到"某个子路径没被跳过"。前缀匹配把这一类漏改从根上去掉。
    """
    import logging

    app = build_app(tmp_app_dir)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="fintrace.access"), TestClient(app) as client:
        client.get("/healthz/error-codes")  # 探针子路径 → 不记
        client.get("/api/v1/meta/ping")  # 业务路径 → 记一条

    access_records = [r for r in caplog.records if r.name == "fintrace.access"]
    assert len(access_records) == 1, [r.getMessage() for r in access_records]
    assert access_records[0].http_path == "/api/v1/meta/ping"
    reset_config()


def test_access_log_dynamic_override_takes_effect_without_restart(tmp_app_dir, caplog):
    """http.access_log 在动态白名单中，运行中的中间件必须逐请求读取生效值。"""
    import logging

    app = build_app(tmp_app_dir)
    manager = app.state.config
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="fintrace.access"), TestClient(app) as client:
        client.get("/api/v1/meta/ping")
        before = len([record for record in caplog.records if record.name == "fintrace.access"])
        manager.apply_overrides({"http.access_log": False})
        client.get("/api/v1/meta/ping")
        after = len([record for record in caplog.records if record.name == "fintrace.access"])

    assert before == 1
    assert after == before
    reset_config()


def test_matches_path_prefix_helper():
    from app.utils.paths import matches_path_prefix

    assert matches_path_prefix("/healthz/error-codes", ["/healthz", "/readyz"])
    assert matches_path_prefix("/readyz", ["/healthz", "/readyz"])
    assert not matches_path_prefix("/api/v1/meta/ping", ["/healthz", "/readyz"])
    # 空前缀会匹配一切，属于配置写错 —— 显式忽略而不是静默全跳过
    assert not matches_path_prefix("/anything", ["", "/readyz"])
    assert not matches_path_prefix("/anything", [])
