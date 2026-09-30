"""应用生命周期测试。

这一组守的是"启动时到底做了什么、关闭时有没有还回去"。
这类问题的表现都很隐蔽：少建一个连接会变成"某个功能永远不生效"，
少释放一次资源会变成"测试进程挂住不退出"。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cache.redis import RedisClient, get_redis
from app.config.manager import get_config, reset_config
from app.config.store import fetch_active_overrides
from app.errors import ConfigError
from tests.conftest import build_app, make_env, make_registry


def test_database_exists_when_startup_reads_dynamic_configuration(monkeypatch, tmp_path):
    from app.config.manager import ConfigManager
    from app.db.session import get_engine_or_none

    async def fetch(self):
        assert get_engine_or_none() is not None
        return {"llm.model": "loaded-after-database"}

    monkeypatch.setattr(ConfigManager, "load_overrides_from_db", fetch)
    app = build_app(tmp_path, registry=make_registry(), load_db_overrides=True)
    with TestClient(app):
        assert app.state.resources.llm.model == "loaded-after-database"


def test_refresh_updates_all_model_channels_and_removes_hook_on_shutdown(tmp_path):
    app = build_app(tmp_path, registry=make_registry())
    manager = app.state.config
    with TestClient(app) as client:
        manager.apply_overrides(
            {
                "llm.model": "llm-refreshed",
                "embedding.model": "embedding-refreshed",
                "rerank.model": "rerank-refreshed",
                "embedding.timeout_s": 11,
            }
        )
        assert client.portal is not None

        async def refresh():
            await manager.refresh(with_db=False, reload_file=False)

        client.portal.call(refresh)
        resources = app.state.resources
        assert (resources.llm.model, resources.embedding.model, resources.rerank.model) == (
            "llm-refreshed",
            "embedding-refreshed",
            "rerank-refreshed",
        )
        pool = client.portal.call(resources.embedding._http.get)
        assert pool.timeout.read == 11
    assert pool.is_closed
    assert manager._reload_hooks == []


def test_closing_an_app_releases_its_resources_after_another_app_starts(tmp_path):
    first_app = build_app(tmp_path, registry=make_registry())
    second_app = build_app(tmp_path, registry=make_registry())
    first, second = TestClient(first_app), TestClient(second_app)
    first.__enter__()
    second.__enter__()
    try:
        assert first.portal is not None
        own_pool = first.portal.call(first_app.state.resources.llm._http.get)
        first.__exit__(None, None, None)
        assert own_pool.is_closed
        assert second.get("/healthz").status_code == 200
    finally:
        second.__exit__(None, None, None)


def test_redis_connect_is_actually_called_on_startup(monkeypatch, tmp_path: Path):
    """回归测试：启动时必须真的拨号，而不是只构造客户端对象。

    这是个真实踩过的坑 —— init_redis() 只创建 RedisClient，不会建立连接。
    少了 connect() 这一步，所有依赖 Redis 的能力（短期记忆 / 事件总线 /
    步骤级 checkpoint）都会静默失效：请求不报错、日志不报错，功能就是不起作用。
    """
    calls: list[str] = []

    async def fake_connect(self: RedisClient) -> bool:
        calls.append("connect")
        return True

    monkeypatch.setattr(RedisClient, "connect", fake_connect)

    env = make_env(redis_enabled=True, redis_url="redis://127.0.0.1:1/0")
    app = build_app(tmp_path, env=env, registry=make_registry())
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200

    assert calls == ["connect"], "启动流程没有调用 RedisClient.connect()"
    reset_config()


def test_redis_connect_is_skipped_when_disabled(monkeypatch, tmp_path: Path):
    """redis_enabled=False 时不应该去拨号（否则没装 Redis 的环境会白等超时）。"""
    calls: list[str] = []

    async def fake_connect(self: RedisClient) -> bool:
        calls.append("connect")
        return True

    monkeypatch.setattr(RedisClient, "connect", fake_connect)

    env = make_env(redis_enabled=False)
    app = build_app(tmp_path, env=env, registry=make_registry())
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200

    assert calls == []
    reset_config()


def test_shutdown_resets_globals(tmp_path: Path):
    """关闭后必须清掉进程级单例，否则下个实例会复用上一个的连接与配置。

    这在测试里尤其致命：残留的 config 单例会让"第二个用例读到第一个用例的
    配置"，表现为顺序相关的偶发失败。
    """
    app = build_app(tmp_path, registry=make_registry())
    with TestClient(app):
        assert get_config() is not None

    # lifespan 的 finally 已执行：config 单例应被清空。
    # 断言具体异常类型（ConfigError）而不是笼统的 Exception —— 否则即使
    # get_config() 因为完全无关的原因抛错，测试也会"通过"。
    with pytest.raises(ConfigError):
        get_config()

    # get_redis() 在未初始化时返回"禁用"实例而不是抛异常（可选依赖的调用方
    # 不必到处写 None 判断），所以这里断言的是 enabled=False
    assert get_redis().enabled is False


def test_startup_survives_unreachable_dependencies(tmp_path: Path):
    """DB / Redis / LLM 全都连不上时，进程仍必须能启动。

    "配置错"（进程起不来）与"依赖挂"（起来但 /readyz 503）必须是两种不同表现，
    否则排障时无法区分。这条测试就是把这个区分固定下来。
    """
    env = make_env(redis_enabled=True, redis_url="redis://127.0.0.1:1/0")
    app = build_app(tmp_path, env=env, registry=make_registry())

    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
        assert client.get("/readyz").status_code == 200
        assert client.get("/api/v1/meta/ping").status_code == 200
    reset_config()


def test_dynamic_llm_override_is_applied_before_dependency_init(monkeypatch, tmp_path: Path):
    """启动时必须先加载动态覆盖，再构造 LLM 客户端。

    LLM 在构造期固化 model；若生命周期顺序反了，配置快照虽然显示新值，
    实际请求仍会使用旧模型，形成难以发现的配置与运行时分裂。
    """
    import app.main as main_module
    from app.config.manager import ConfigManager
    from app.llm.client import LLMClient

    async def fake_load_overrides(self: ConfigManager) -> dict[str, str]:
        return {"llm.model": "dynamic-startup-model"}

    captured: list[LLMClient] = []
    original_init_llm = main_module.init_llm

    def capture_init_llm(**kwargs):
        client = original_init_llm(**kwargs)
        captured.append(client)
        return client

    monkeypatch.setattr(ConfigManager, "load_overrides_from_db", fake_load_overrides)
    monkeypatch.setattr(main_module, "init_llm", capture_init_llm)

    app = build_app(tmp_path, registry=make_registry(), load_db_overrides=True)
    with TestClient(app):
        assert captured and captured[0].model == "dynamic-startup-model"

    reset_config()


@pytest.mark.asyncio
async def test_dynamic_config_reports_unavailable_without_silent_empty_result():
    """数据库不可用时必须区别于“没有 active 覆盖”，避免刷新清空旧快照。

    asyncpg 在库没启动时抛的是 ConnectionRefusedError（OSError 子类），
    不是 SQLAlchemyError。只捕后者会让"本地没起数据库"这个最常见场景
    冒出完整 ERROR 堆栈，久了就没人认真看 ERROR 日志了。
    """
    from app.db.session import init_engine

    init_engine("postgresql+asyncpg://u:p@127.0.0.1:1/none")

    from app.config.store import DynamicConfigUnavailableError

    with pytest.raises(DynamicConfigUnavailableError):
        await fetch_active_overrides()


def test_meta_config_reports_effective_configuration(tmp_path: Path):
    """配置快照要能回答"这个进程到底按什么配置在跑"，且不泄露密钥。"""
    from app.config.settings import BACKEND_DIR

    app = build_app(tmp_path, registry=make_registry())
    with TestClient(app) as client:
        body = client.get("/api/v1/meta/config").json()

    data = body["data"]
    assert data["env"] == "test"
    # config_file 报绝对路径：相对路径受 cwd 影响，排障时"看到的名字"必须就是
    # 实际被读的那个文件（R-03）
    assert data["config_file"] == str(BACKEND_DIR / "__no_such_config__.yaml")
    assert Path(data["config_file"]).is_absolute()
    assert data["integrations"]["llm"]["key_state"] == "missing"
    assert "overridable_keys" in data
    assert data["sections"]["app"]["api_prefix"] == "/api/v1"
    reset_config()


def test_closing_one_app_does_not_reset_another_apps_globals(tmp_path: Path):
    """R-05：先关闭的 app 不能把另一个 app 正在用的全局资源清掉。

    生产是单进程单 app，所以这类 bug 在真实运行中跑不出来 —— 只有"同进程里
    构造两个 app"的测试、一次性脚本、将来的嵌入/多实例场景才会踩到。正因为它
    不常见，才需要显式断言守住。

    顺序是关键：全局单例指向**最后启动**的那个 app（后启动的覆盖先启动的），
    所以这里关闭的是"先启动、已经不是 owner"的那个。旧实现无条件 reset，
    会把 app_second 的 config / redis / llm / engine 全部清空 —— 表现成
    app_second 报"配置管理器尚未初始化"（与真正的原因完全不像）。
    """
    app_first = build_app(tmp_path, registry=make_registry())
    app_second = build_app(tmp_path, registry=make_registry())

    first = TestClient(app_first)
    second = TestClient(app_second)
    first.__enter__()
    second.__enter__()
    try:
        assert get_config() is app_second.state.config, "全局配置应指向最后启动的 app"

        # 关闭"已经不是 owner"的 app_first：不应影响 app_second
        first.__exit__(None, None, None)

        assert second.get("/api/v1/meta/ping").status_code == 200
        assert second.get("/readyz").status_code == 200
        assert get_config() is app_second.state.config
    finally:
        second.__exit__(None, None, None)

    reset_config()


def test_prod_dangerous_combos_fail_at_app_creation(tmp_path: Path):
    """F-01 回归：validate_for_env 必须在启动链路被真正调用。

    test_settings.py 只能证明"校验器本身是对的"，证明不了"启动时有人调它"
    —— 后者正是当初的缺陷：校验器是死代码，prod+debug 会静默通过启动。
    所以这里必须从 create_app 入口断言，而不是再调一次 validate_for_env。
    """
    env = make_env(env="prod", debug=True)
    with pytest.raises(ConfigError) as excinfo:
        build_app(tmp_path, env=env, registry=make_registry())
    assert "debug" in str(excinfo.value.details["problems"])
    reset_config()


def test_valid_prod_env_still_boots(tmp_path: Path):
    """接入校验不能误伤合法组合：prod + json 日志 + 无 debug 必须能正常启动。"""
    env = make_env(env="prod")
    app = build_app(tmp_path, env=env, registry=make_registry())
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
    reset_config()


def test_config_error_does_not_leak_internal_hint(tmp_path: Path):
    """R-05 附带：全局配置缺失时，对外文案不能暴露内部函数名。

    `get_config()` 原来直接把"请先调用 init_config()"当 message 抛出去，
    而 AppError.message 会进响应体 —— 等于把实现细节交给调用方。
    ADR-0007 的立场是"可以降级，但对外文案不暴露内部状态名"，内部提示只进日志。
    """
    from app.errors import ErrorCode, default_message

    reset_config()
    with pytest.raises(ConfigError) as excinfo:
        get_config()

    assert excinfo.value.message == default_message(ErrorCode.CONFIG_ERROR)
    assert "init_config" not in excinfo.value.message
    # 内部原因仍要可定位（进日志/details），只是不进对外文案
    assert excinfo.value.details["reason"] == "config_not_initialized"
