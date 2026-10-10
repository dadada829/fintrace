"""统一响应信封契约测试。

这是 P0 的核心验收：不论成功、业务错误、参数错误还是未捕获异常，
响应结构必须一致（code/message/data/trace_id），且响应头带 X-Trace-Id。
"""

from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import build_app, reset_config

REQUIRED_KEYS = {"code", "message", "data", "trace_id"}


def _client_with_echo(tmp_app_dir, echo_router) -> TestClient:
    app: FastAPI = build_app(tmp_app_dir, extra_router=echo_router)
    return TestClient(app)


def test_success_envelope_wraps_pydantic_model(tmp_app_dir, echo_router):
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get("/__test__/model")

    assert response.status_code == 200
    body = response.json()
    assert REQUIRED_KEYS.issubset(body)
    assert body["code"] == "OK"
    assert body["message"] == "success"
    assert body["data"] == {"name": "fintrace", "count": 3}
    assert body["trace_id"]
    reset_config()


def test_success_envelope_wraps_plain_dict(tmp_app_dir, echo_router):
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        body = client.get("/__test__/dict").json()

    assert body["code"] == "OK"
    assert body["data"] == {"alpha": 1, "beta": [2, 3]}
    reset_config()


def test_none_return_still_enveloped(tmp_app_dir, echo_router):
    """返回 None 也必须是一个合法信封，而不是空 body。

    这条容易被忽略：一旦出现空 body，前端统一的 JSON 解析就会崩。
    """
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get("/__test__/none")

    assert response.status_code == 200
    assert response.json()["code"] == "OK"
    reset_config()


def test_app_error_maps_to_code_and_status(tmp_app_dir, echo_router):
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get("/__test__/app-error")

    # RunNotFoundError → RUN_4001 / HTTP 404
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "RUN_4001"
    assert body["data"] is None
    assert body["details"] == {"run_id": "run_123"}
    assert body["trace_id"]
    reset_config()


def test_unhandled_exception_is_500_and_leaks_nothing(tmp_app_dir, echo_router):
    """未捕获异常必须转成 SYS_1000，且**不得**把堆栈/连接串返回给调用方。

    这是安全底线：把内部实现细节回显出去等于免费给攻击者做信息收集。

    测试要点：必须用 raise_server_exceptions=False。Starlette 的
    ServerErrorMiddleware 在把 500 响应发出去之后仍会把异常重新抛出，
    所以默认的 TestClient 会直接看到异常而不是响应。生产环境里客户端
    拿到的就是那个 500 信封（不会看到异常本身）。
    """
    app = build_app(tmp_app_dir, extra_router=echo_router)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/__test__/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "SYS_1000"
    assert body["data"] is None
    assert body["trace_id"]

    raw = json.dumps(body, ensure_ascii=False)
    assert "内部实现细节" not in raw
    assert "postgresql://" not in raw
    assert "RuntimeError" not in raw
    assert "Traceback" not in raw
    reset_config()


def test_404_returns_structured_error_code(client):
    """框架层的 404 也要带上结构化错误码，不能只有 HTTP 状态码。"""
    response = client.get("/api/v1/definitely-not-here")

    assert response.status_code == 404
    body = response.json()
    assert REQUIRED_KEYS.issubset(body)
    assert body["code"] == "SYS_1002"
    assert body["data"] is None


def test_404_and_405_use_unified_chinese_message(client):
    """对外文案必须统一：框架的英文状态短语不能漏到响应体里。

    Starlette 内部抛的 404/405 用 "Not Found" / "Method Not Allowed" 作为
    detail，会把 default_message 的中文覆盖掉 —— 于是同一个 code 在不同
    路径下文案不一致（404 中文、405 英文），前端按 message 展示时就会混着语言。
    """
    not_found = client.get("/api/v1/definitely-not-here").json()
    assert not_found["message"] == "请求的资源不存在"

    method_not_allowed = client.post("/healthz").json()
    assert method_not_allowed["code"] == "SYS_1003"
    assert method_not_allowed["message"] == "请求方法不被允许"


def test_app_error_message_is_redacted_in_response(tmp_app_dir):
    """R-02：AppError.message 进响应体前必须脱敏。

    守的是"日志侧盖住、响应侧原样回显"的缺口：同一个 DSN 字符串，日志里
    密码是 [REDACTED]，响应里却是明文 —— 调用方直接拿到凭据。
    与 /__test__/boom 不重叠：那条守的是未捕获异常路径，这条守 AppError 路径。
    """
    from app.api.envelope import make_router
    from app.errors import AppError, ErrorCode

    router = make_router(prefix="/__leak__")

    @router.get("/app-error")
    async def _app_error() -> dict[str, str]:
        raise AppError(
            "连接 postgresql+asyncpg://fintrace:sup3rs3cret@db.internal:5432/fintrace 失败",
            code=ErrorCode.DB_ERROR,
        )

    @router.get("/http-error")
    async def _http_error() -> dict[str, str]:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="dsn postgresql://u:i7secret@h/db 非法")

    app = build_app(tmp_app_dir, extra_router=router)
    with TestClient(app) as client:
        app_error = client.get("/__leak__/app-error")
        http_error = client.get("/__leak__/http-error")

    assert app_error.status_code == 500
    raw = json.dumps(app_error.json(), ensure_ascii=False)
    assert "sup3rs3cret" not in raw, "AppError.message 的 DSN 密码泄露给了调用方"
    assert "[REDACTED]" in raw
    # 主机与库名要保留：排障时需要知道连的是哪个库
    assert "db.internal" in raw

    assert http_error.status_code == 400
    raw_http = json.dumps(http_error.json(), ensure_ascii=False)
    assert "i7secret" not in raw_http, "HTTPException.detail 的密码泄露给了调用方"
    assert "h/db" in raw_http
    reset_config()


def test_validation_error_envelope_and_no_input_echo(tmp_app_dir, echo_router):
    """参数校验失败：给出定位信息，但**不回显原始输入**。

    FastAPI 默认会把出错字段的原始 input 放进 errors()。财报场景的请求参数
    可能携带 token / 连接串，回显等于开了一条泄露通道，所以这里显式断言
    敏感值不出现在响应里 —— 同时 details 仍需包含 loc/type/msg 以便定位。
    """
    secret = "sk-fixture-super-secret-value-0123456789"
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get(f"/__test__/validate/{secret}")

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "SYS_1001"
    assert body["trace_id"]

    issues = body["details"]["issues"]
    assert issues and {"loc", "type", "msg"} <= set(issues[0])
    assert issues[0]["loc"][-1] == "count"

    raw = json.dumps(body, ensure_ascii=False)
    assert secret not in raw, "响应中不应回显调用方传入的原始值"
    reset_config()


def test_response_header_carries_trace_id(client):
    response = client.get("/healthz")
    assert response.headers.get("X-Trace-Id")
    assert response.headers["X-Trace-Id"] == response.json()["trace_id"]


def _iter_api_routes(routes) -> list:
    """递归收集全部 APIRoute。

    为什么要递归：FastAPI 0.141 起，include_router 不再把子路由拍平进
    app.routes，而是包一层 _IncludedRouter（惰性匹配，为了启动性能）。
    直接遍历 app.routes 会一个业务路由都看不到，让这个契约测试变成空断言 ——
    那比没有测试更危险，因为会给人"已经被守住了"的错觉。
    """
    from fastapi.routing import APIRoute, APIRouter

    found: list = []
    for route in routes:
        if isinstance(route, APIRoute):
            found.append(route)
            continue
        if isinstance(route, APIRouter):
            found.extend(_iter_api_routes(route.routes))
            continue
        original = getattr(route, "original_router", None)
        if isinstance(original, APIRouter):
            found.extend(_iter_api_routes(original.routes))
            continue
        nested = getattr(route, "routes", None)
        if nested:
            found.extend(_iter_api_routes(nested))
    return found


def test_all_business_routes_use_envelope_route(client):
    """契约固化：所有业务路由都必须是 EnvelopeAPIRoute。

    这是让 P0 的"零决策"承诺长期成立的机制 —— 一旦有人图省事直接用
    APIRouter() 绕过信封，这个测试会立刻失败。

    FastAPI 内置的 /docs、/openapi.json 是 starlette 原生 Route，返回
    HTML/Schema 而非业务响应，不在契约范围内。
    """
    from app.api.envelope import EnvelopeAPIRoute

    api_routes = _iter_api_routes(client.app.routes)

    # 先确认确实收齐了路由，否则下面的断言没有意义
    paths = {route.path for route in api_routes}
    assert "/healthz" in paths, f"路由收集失败，只看到 {sorted(paths)}"

    offenders = [
        f"{sorted(route.methods)} {route.path}"
        for route in api_routes
        if not isinstance(route, EnvelopeAPIRoute)
    ]
    assert offenders == [], f"以下路由未使用 EnvelopeAPIRoute：{offenders}"

    # 注意：_IncludedRouter 内层路由的 .path 不含 include_router 的 prefix
    # （前缀记录在 include_context 里），所以这里按后缀断言，并用一次真实
    # 请求来确认带前缀的路径确实可达 —— 后者比字符串匹配更有意义。
    assert any(p.endswith("/meta/ping") for p in paths), sorted(paths)
    assert "/readyz" in paths
    assert client.get("/api/v1/meta/ping").status_code == 200


def test_explicit_response_model_is_wrapped_not_double_wrapped(tmp_app_dir):
    """回归测试：显式声明 response_model 时不能被破坏。

    这里守的是两个真实踩过的坑：
    - 若把 response_model=X 原样透传，FastAPI 会拿 X 去校验我们包好的
      ApiResponse，运行时抛 ResponseValidationError（表现为"一写
      response_model 就 500"）。
    - 若把 ApiResponse[X] 误判为业务 payload，会被再套一层成
      ApiResponse[ApiResponse[X]]，同样校验失败。判定难点在于 pydantic v2 的
      ApiResponse[X] 是新的具体类，typing.get_origin 对它返回 None，
      必须读 __pydantic_generic_metadata__。
    """
    from pydantic import BaseModel

    from app.api.envelope import make_router
    from app.api.schemas.response import ApiResponse

    router = make_router(prefix="/__models__")

    class Payload(BaseModel):
        label: str

    @router.get("/declared", response_model=Payload)
    async def _declared() -> Payload:
        return Payload(label="ok")

    @router.get("/declared-envelope", response_model=ApiResponse[Payload])
    async def _declared_envelope() -> Payload:
        return Payload(label="ok")

    app = build_app(tmp_app_dir, extra_router=router)
    with TestClient(app) as client:
        responses = [
            client.get("/__models__/declared"),
            client.get("/__models__/declared-envelope"),
        ]

    for response in responses:
        assert response.status_code == 200
        body = response.json()
        # 两种写法都必须是"单层信封"
        assert body["code"] == "OK"
        assert body["data"] == {"label": "ok"}
        assert body["trace_id"]
    reset_config()


def test_uptime_is_reported_and_non_negative(client):
    uptime = client.get("/readyz").json()["data"]["uptime_s"]
    assert isinstance(uptime, (int, float))
    assert uptime >= 0


def test_error_codes_endpoint_lists_registry(client):
    """错误码清单可被前端/文档直接消费，避免人工抄枚举造成的不一致。"""
    response = client.get("/healthz/error-codes")
    assert response.status_code == 200

    codes = response.json()["data"]
    assert codes["SYS_1001"]["http_status"] == 422
    assert codes["SYS_1001"]["category"] == "SYS"
    assert codes["INF_2001"]["http_status"] == 503
    assert codes["RUN_4001"]["http_status"] == 404


def test_app_error_details_are_redacted_exactly_once(tmp_app_dir, echo_router, monkeypatch):
    """脱敏只算一次（2026-09-21 优化审查 O-19）。

    日志 extra 与响应信封要的是同一份 `details`，此前各调一次 `redact_mapping`
    —— 实测 50 条 details 单次 388.5 us，等于每次错误响应白付一次全递归。
    这里用计数器钉住"两次调用合成一次"，同时确认响应里的 details 仍在（没被顺手删掉）。
    """
    from app.api.middleware import errors as errors_module

    calls: list[object] = []
    real = errors_module.redact_mapping

    def counting(value: object) -> object:
        calls.append(value)
        return real(value)

    monkeypatch.setattr(errors_module, "redact_mapping", counting)

    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get("/__test__/app-error")

    assert response.status_code == 404
    assert response.json()["details"] == {"run_id": "run_123"}
    assert len(calls) == 1, "details 只应脱敏一次（日志与响应共用）"
    reset_config()


def test_validation_issues_are_capped_with_visible_truncation(tmp_app_dir, echo_router):
    """校验错误条数封顶，且被截断的数量必须显式报告（O-20）。

    issue 条数由请求体决定，每条都要过日志出口的脱敏再进响应 ——
    不封顶的话，一个畸形 body 就能把单次请求的 CPU 放大成 O(错误数)，
    而且这条路径无需认证。截断可以，但"以为就这些错误"不行。
    """
    from app.api.middleware.errors import MAX_VALIDATION_ISSUES

    with _client_with_echo(tmp_app_dir, echo_router) as client:
        # 路由参数是 `list[ManyErrorsItem]`（非 embedded）→ body 直接是数组
        response = client.post("/__test__/many-errors", json=[{}] * 30)

    assert response.status_code == 422
    details = response.json()["details"]
    assert len(details["issues"]) == MAX_VALIDATION_ISSUES
    assert details["issues_truncated"] == 60 - MAX_VALIDATION_ISSUES
    reset_config()


def test_validation_issues_are_not_truncated_when_few(tmp_app_dir, echo_router):
    """条数没超上限时不能出现 issues_truncated 字段（否则前端无法区分"被截断"）。"""
    with _client_with_echo(tmp_app_dir, echo_router) as client:
        response = client.get("/__test__/validate/not-a-number")

    details = response.json()["details"]
    assert len(details["issues"]) == 1
    assert "issues_truncated" not in details
    reset_config()


def test_unrenderable_return_annotation_does_not_break_app_creation(tmp_app_dir):
    """注解推不出信封 schema 时必须退化为"无 schema"，不能让 create_app 崩。

    `ApiResponse[Response | dict]` 抛的是 `PydanticSchemaGenerationError`，它
    **不是** TypeError 的子类（实测确认）。只捕 TypeError 会让它逃出
    `envelope_model_for` → `EnvelopeAPIRoute.__init__` → `create_app()`，
    进程起不来——而注释承诺的是"推断不出就传 None"。
    """
    from fastapi import Response

    from app.api.envelope import make_router

    router = make_router(prefix="/__unrenderable__")

    @router.get("/mix")
    async def mix() -> Response | dict:
        return {"ok": True}

    # 构造期不抛 = 修复生效（以前 create_app 在这里就崩）
    app = build_app(tmp_app_dir, extra_router=router)
    with TestClient(app) as client:
        response = client.get("/__unrenderable__/mix")
    assert response.status_code == 200
    assert response.json()["data"] == {"ok": True}
    reset_config()
