"""测试公共夹具。

三条原则：
1. **不依赖外部服务**。单测里没有 PostgreSQL / Redis，也不需要网络。
   所有检查用桩函数注入，保证在 CI 与本地行为完全一致。
2. **不用真实的 config.yaml**。配置在内存里构造，避免"改一下配置文件
   就有一堆测试挂掉"这种脆弱耦合。
3. **显式清理全局单例**。config / redis / llm / engine 都是进程级单例，
   测试之间必须重置，否则会出现顺序相关的偶发失败。
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.envelope import make_router
from app.config.manager import ConfigManager, reset_config
from app.config.models import ConfigFile, HealthCheckSection, StorageSection
from app.config.settings import EnvSettings
from app.health.registry import CheckFn, CheckOutcome, CheckRegistry
from app.main import create_app

# P6 的隔离 schema 夹具集中定义在 p6_support，显式注册为插件，
# 否则集成测试会因找不到 p6_factory 而只在真实库运行时失败。
pytest_plugins = ["tests.p6_support"]

# 全部指向必然连不上的端口：任何"忘了用桩"的测试都会立刻失败，
# 而不是碰巧连上了本机在跑的服务而表现不一致。
UNREACHABLE_PG = "postgresql+asyncpg://tester:secret@127.0.0.1:1/none"
UNREACHABLE_REDIS = "redis://127.0.0.1:1/0"


def make_env(**overrides: object) -> EnvSettings:
    """构造测试用环境配置。

    显式传 _env_file=None：否则 pydantic-settings 会读取仓库里的 .env，
    导致"开发机上有 .env 测试就挂"这类不可复现问题。
    """
    defaults: dict[str, object] = {
        "env": "test",
        "config_file": "__no_such_config__.yaml",
        "database_url": UNREACHABLE_PG,
        "redis_url": UNREACHABLE_REDIS,
        "redis_enabled": False,
        "log_level": "WARNING",
        "log_format": "json",
        "_env_file": None,
    }
    defaults.update(overrides)
    return EnvSettings(**defaults)  # type: ignore[arg-type]


def make_health_checks(**enabled_overrides: bool) -> dict[str, HealthCheckSection]:
    """健康检查清单 —— 与**代码里实现**的检查项一一对应（`checks.py` 的 factories）。

    embedding 与 rerank 必须在里面（2026-09-21/29 优化审查）：夹具此前只有 4 项，
    而生产 `config.yaml` 与 `scripts/smoke.py` 当时都是 5 项，于是端点测试全程跑在
    "少一项"的注册表上，`test_health` 里那条 `names() == [...]` 断言的是夹具
    而不是生产配置 —— 把 embedding 从 factories 删掉，单测全绿、只有 smoke 才会红。

    rerank 已在客户端实现时就应纳入健康检查；不能等 app/rag/ 再接线，否则配置已声明
    却没有真实检查，readiness 会给出错误的依赖状态。
    """
    checks = {
        "database": HealthCheckSection(critical=True),
        "redis": HealthCheckSection(critical=False),
        "llm": HealthCheckSection(critical=False),
        "embedding": HealthCheckSection(critical=False),
        "rerank": HealthCheckSection(critical=False),
        "disk": HealthCheckSection(critical=True),
    }
    for name, enabled in enabled_overrides.items():
        if name not in checks:
            raise KeyError(f"未知检查项：{name}（可选：{sorted(checks)}）")
        checks[name] = checks[name].model_copy(update={"enabled": enabled})
    return checks


def make_config_file(tmp_dir: Path, **overrides: object) -> ConfigFile:
    """构造测试用静态配置。data_dir 指向临时目录，避免污染仓库。"""
    payload: dict[str, object] = {
        "storage": StorageSection(data_dir=str(tmp_dir), min_free_mb=0),
        "health": {"timeout_s": 1.0, "checks": make_health_checks()},
    }
    payload.update(overrides)
    return ConfigFile.model_validate(payload)


def make_registry(
    *,
    database: CheckOutcome | None = None,
    redis: CheckOutcome | None = None,
    llm: CheckOutcome | None = None,
    embedding: CheckOutcome | None = None,
    disk: CheckOutcome | None = None,
) -> CheckRegistry:
    """构造全部通过的桩注册表，可对个别检查指定特定结果。

    项数与关键性与 `make_health_checks()` 保持一致（含 embedding，见那里的理由）。
    """
    registry = CheckRegistry()
    outcomes: dict[str, tuple[CheckOutcome, bool]] = {
        "database": (database or CheckOutcome.ok(), True),
        "redis": (redis or CheckOutcome.skipped("已禁用"), False),
        "llm": (llm or CheckOutcome.ok("配置就绪"), False),
        "embedding": (embedding or CheckOutcome.ok("配置就绪"), False),
        "disk": (disk or CheckOutcome.ok(details={"free_mb": 10240}), True),
    }
    for name, (outcome, critical) in outcomes.items():
        registry.register(name, _const_check(outcome), critical=critical, timeout_s=1.0)
    return registry


def _const_check(outcome: CheckOutcome) -> CheckFn:
    async def _check() -> CheckOutcome:
        return outcome

    return _check


class ManyErrorsItem(BaseModel):
    """O-20 封顶测试用的模型：两个必填字段 → 一个空 dict 产出两条 issue。

    定义在模块级的原因见 echo_router 里 `/many-errors` 的注释。
    """

    name: str
    count: int


def build_app(
    tmp_dir: Path,
    *,
    registry: CheckRegistry | None = None,
    env: EnvSettings | None = None,
    config_file: ConfigFile | None = None,
    extra_router: object | None = None,
    load_db_overrides: bool = False,
) -> FastAPI:
    """构造一个不依赖外部服务、可直接跑测试的 app。"""
    settings = env or make_env()
    manager = ConfigManager(settings, file_config=config_file or make_config_file(tmp_dir))
    app = create_app(
        settings,
        config=manager,
        health_registry=registry or make_registry(),
        configure_logging=False,
        load_db_overrides=load_db_overrides,
    )
    if extra_router is not None:
        app.include_router(extra_router)  # type: ignore[arg-type]
    return app


@pytest.fixture
def tmp_app_dir(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def client(tmp_app_dir: Path) -> Iterator[TestClient]:
    """默认客户端：所有健康检查通过。"""
    app = build_app(tmp_app_dir)
    with TestClient(app) as test_client:
        yield test_client
    reset_config()


@pytest.fixture
def unready_client(tmp_app_dir: Path) -> Iterator[TestClient]:
    """关键依赖失败（database 为 critical）→ /readyz 应返回 503。"""
    registry = make_registry(database=CheckOutcome.failed("连接失败：ConnectionRefusedError"))
    app = build_app(tmp_app_dir, registry=registry)
    with TestClient(app) as test_client:
        yield test_client
    reset_config()


@pytest.fixture
def degraded_client(tmp_app_dir: Path) -> Iterator[TestClient]:
    """仅非关键依赖失败（llm 为非 critical）→ 仍可接流量，status=degraded。"""
    registry = make_registry(llm=CheckOutcome.degraded("未配置：缺少 api_key"))
    app = build_app(tmp_app_dir, registry=registry)
    with TestClient(app) as test_client:
        yield test_client
    reset_config()


@pytest.fixture
def echo_router() -> object:
    """一个用于验证契约的测试路由。

    刻意覆盖各种返回形态：pydantic 模型 / dict / 抛业务异常 /
    抛未预期异常 / 返回 Response。这些都必须在信封契约下有一致行为。
    """
    from pydantic import BaseModel

    from app.errors import RunNotFoundError

    router = make_router(prefix="/__test__", tags=["test"])

    class Item(BaseModel):
        name: str
        count: int

    @router.get("/model")
    async def _model() -> Item:
        return Item(name="fintrace", count=3)

    @router.get("/dict")
    async def _dict() -> dict[str, object]:
        return {"alpha": 1, "beta": [2, 3]}

    @router.get("/app-error")
    async def _app_error() -> Item:
        raise RunNotFoundError("任务不存在", details={"run_id": "run_123"})

    @router.get("/boom")
    async def _boom() -> Item:
        raise RuntimeError("内部实现细节：连接串 postgresql://u:p@h/db 失败")

    @router.get("/none")
    async def _none() -> None:
        return None

    @router.get("/validate/{count}")
    async def _validate(count: int) -> dict[str, int]:
        """用于触发 RequestValidationError（传非整数即失败）。"""
        return {"count": count}

    @router.post("/many-errors")
    async def _many_errors(items: list[ManyErrorsItem]) -> dict[str, int]:
        """触发大量校验错误（一次请求几十条）—— O-20 封顶测试用。

        `ManyErrorsItem` 有两个必填字段，所以 30 个 `{}` 会产出 60 条 issue。
        模型必须定义在**模块级**：conftest 开了 `from __future__ import annotations`，
        注解是字符串，FastAPI 要在模块命名空间里解析它 —— 局部类解析不到，
        参数会被静默当成查询参数（loc=['query', ...]），测试就白测了。
        """
        return {"count": len(items)}

    return router


def count_async_client_constructions(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """把 `httpx.AsyncClient` 换成计数版，返回"已经被构造出来的实例"列表。

    用于钉住连接池复用（2026-09-21 优化审查 O-11 第 2 步）：调用几次就该只建几个。
    放在 conftest 是因为 embed / rerank 两个测试文件都要用同一条断言 ——
    两份各写一遍正是它们会分叉的开始。
    """
    import httpx

    built: list[object] = []
    real: Callable[..., httpx.AsyncClient] = httpx.AsyncClient

    def counting(*args: object, **kwargs: object) -> httpx.AsyncClient:
        client = real(*args, **kwargs)
        built.append(client)
        return client

    monkeypatch.setattr(httpx, "AsyncClient", counting)
    return built


# --- P2 事实层：真实样本（只读，供不变量测试用） ---
@pytest.fixture(scope="session")
def samples_html() -> list[Path]:
    """`var/samples/html*/` 下的真实 SEC 申报（HTML 形态）。

    文件不存在（未抓样本）时返回空列表，测试自行跳过 ——
    不让 CI 因为一份可选资源而红。
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "var" / "samples"
    files = sorted(root.glob("html/*.htm")) + sorted(root.glob("html-new/*.htm"))
    return files
