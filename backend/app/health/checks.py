"""具体健康检查实现。

约定：返回 CheckOutcome，不向外抛异常。注册表虽然会兜住异常，但检查自己捕获
能给出更精确的原因（是"未初始化"还是"连不上"）。

粒度取舍：只做"依赖是否可用"的粗粒度判定，不做"性能是否达标"的细粒度判定。
后者的阈值会随规模变化，塞进 readiness 会变成长期误报源。延迟数据通过
details 暴露给监控消费即可。
"""

from __future__ import annotations

import asyncio
import shutil

from sqlalchemy.ext.asyncio import AsyncEngine

from app.cache.redis import RedisClient, get_redis
from app.config.manager import ConfigManager
from app.config.settings import resolve_backend_path
from app.db import session as db_session
from app.embed.client import EmbeddingClient, get_embedding
from app.health.registry import CheckFn, CheckOutcome, CheckRegistry, CheckStatus
from app.llm.client import LLMClient, get_llm
from app.rerank.client import RerankClient, get_rerank


def make_database_check(
    *, using_placeholder_config: bool, engine: AsyncEngine | None = None
) -> CheckFn:
    """数据库检查工厂。

    using_placeholder_config=True 表示当前 DSN 仍是 settings.py 里的本地占位值，
    即 `backend/.env` 没配或没被读到。此时把这条信息拼进失败原因 ——
    否则"配置没生效"和"数据库真的挂了"在日志里长得完全一样（都是连接失败），
    而两者的处理方式截然不同：前者改配置，后者查服务。
    """

    async def _check() -> CheckOutcome:
        try:
            if engine is None:
                await db_session.ping()
            else:
                async with engine.connect():
                    pass
        except RuntimeError as exc:
            # 引擎未初始化：不是"数据库挂了"，而是"还没启动到那一步"
            return CheckOutcome.failed(f"未初始化：{exc}")
        except Exception as exc:  # noqa: BLE001 -- 驱动可抛多种连接异常，健康检查统一转为失败状态
            detail = {"error": str(exc)[:200]}
            if using_placeholder_config:
                return CheckOutcome.failed(
                    f"连接失败：{type(exc).__name__}；"
                    "且当前仍在用本地占位配置（backend/.env 未生效或未配置）",
                    detail,
                )
            return CheckOutcome.failed(f"连接失败：{type(exc).__name__}", detail)
        return CheckOutcome.ok()

    return _check


def make_redis_check(
    *, using_placeholder_config: bool, resource: RedisClient | None = None
) -> CheckFn:
    """Redis 检查工厂。理由同 make_database_check。"""

    async def _check() -> CheckOutcome:
        client = resource or get_redis()
        if not client.enabled:
            # "被禁用"与"通过"必须区分，否则会给出虚假的安全感
            return CheckOutcome.skipped("已禁用，不参与就绪判定", {"enabled": False})
        try:
            await client.ping()
        except Exception as exc:  # noqa: BLE001 -- Redis 驱动异常在健康检查边界统一归类
            detail = {"error": str(exc)[:200]}
            if using_placeholder_config:
                return CheckOutcome.failed(
                    f"连接失败：{type(exc).__name__}；"
                    "且当前仍在用本地占位配置（backend/.env 未生效或未配置）",
                    detail,
                )
            return CheckOutcome.failed(f"连接失败：{type(exc).__name__}", detail)
        return CheckOutcome.ok()

    return _check


def make_llm_check(*, probe: bool, resource: LLMClient | None = None) -> CheckFn:
    """LLM 检查工厂。probe=False 时只校验配置齐备，不发起网络请求。"""

    async def _check() -> CheckOutcome:
        try:
            client = resource or get_llm()
        except RuntimeError as exc:
            return CheckOutcome.failed(f"未初始化：{exc}")

        ok, message = await client.health(probe=probe)
        if not ok:
            # 未配置属于"配置缺失"，本地开发常见，标 degraded 而非 failed，
            # 因为它不应该阻止服务接流量（P0 阶段还没有真正的模型调用）。
            return CheckOutcome.degraded(message, {"model": client.model, "probe": probe})
        return CheckOutcome.ok(message, {"model": client.model, "probe": probe})

    return _check


def make_embedding_check(*, probe: bool, resource: EmbeddingClient | None = None) -> CheckFn:
    """向量化检查工厂。probe=False 时只校验配置齐备，不发起网络请求。

    与 llm 检查同构：**故意不使用** embedding.dim 之类的值做"能力校验"，
    只回答"配置齐不齐"（探针不该去打外部 API 并把外部抖动引进来）。
    """

    async def _check() -> CheckOutcome:
        try:
            client = resource or get_embedding()
        except RuntimeError as exc:
            return CheckOutcome.failed(f"未初始化：{exc}")

        ok, message = await client.health(probe=probe)
        details = {"model": client.model, "dim": client.dim, "probe": probe}
        if not ok:
            # 未配置 embedding 很常见（本机没填 .env、或只做摄取不做检索），
            # 标 degraded 而非 failed：它不该摘掉整个服务的流量。
            return CheckOutcome.degraded(message, details)
        return CheckOutcome.ok(message, details)

    return _check


def make_rerank_check(*, probe: bool, resource: RerankClient | None = None) -> CheckFn:
    """重排检查工厂。probe=False 时只校验配置齐备，不发起网络请求。"""

    async def _check() -> CheckOutcome:
        try:
            client = resource or get_rerank()
        except RuntimeError as exc:
            return CheckOutcome.failed(f"未初始化：{exc}")

        ok, message = await client.health(probe=probe)
        details = {"model": client.model, "probe": probe}
        if not ok:
            return CheckOutcome.degraded(message, details)
        return CheckOutcome.ok(message, details)

    return _check


def make_disk_check(data_dir: str, min_free_mb: int) -> CheckFn:
    """磁盘空间检查。

    项目会持续落原始 PDF、页面图与中间产物。磁盘打满的表现往往不是"写入失败"
    而是"数据库自身异常"，排查成本很高。提前用 readiness 拦一道比事后救火便宜。

    **探针只读**（R-03）。这里曾经有 `path.mkdir(parents=True, exist_ok=True)`，
    后果是"一次 GET /readyz 会在磁盘上建目录" —— 与 ADR-0005"检查必须只读"
    直接冲突，而且会盖住一个真实故障：生产环境 data_dir 往往是挂载点，
    目录不存在意味着**卷没挂上**，此时自动建一个本地目录会让服务"看起来正常"
    并往错误的磁盘写数据。所以现在只报 degraded + 提示，让运维去建。
    """

    async def _check() -> CheckOutcome:
        # 防御性锚定：正常路径下 ConfigManager 已经把相对路径锚到 backend/，
        # 这里再兜一次，保证直接调用本工厂的代码也不会受 cwd 影响
        path = resolve_backend_path(data_dir)

        # 磁盘操作是阻塞的，必须丢到线程池执行（ASYNC240）。
        # 在本地 SSD 上它只有几十微秒，看起来"无所谓"；但如果 data_dir 落在
        # 网络盘/NFS 且对方卡住，直接调用会把**整个事件循环**挂死 ——
        # 那不是"健康检查变慢"，而是所有请求全部停摆。
        # resolve() / is_dir() 也算阻塞调用，所以一并放进线程函数里。
        def _probe() -> tuple[CheckStatus | None, str, str, dict[str, int]]:
            """返回 (异常状态, 说明, 解析后路径, 磁盘尺寸)；状态为 None 表示正常。"""
            resolved = str(path.resolve())
            if not path.is_dir():
                # 目录缺失 ≠ 磁盘要满了：它是"部署没准备好"。生产环境 data_dir
                # 通常是挂载点，这里报 degraded 就是在提"卷可能没挂上"。
                return (
                    CheckStatus.DEGRADED,
                    f"数据目录不存在：{resolved}（请先创建；本探针不会代为创建）",
                    resolved,
                    {},
                )
            try:
                usage = shutil.disk_usage(path)
            except OSError as exc:
                # 存在但访问不了（权限/IO 错误）：这是硬故障，按 failed 处理
                return CheckStatus.FAILED, f"数据目录不可用：{exc}", resolved, {}
            return (
                None,
                "",
                resolved,
                {
                    "free_mb": usage.free // (1024 * 1024),
                    "total_mb": usage.total // (1024 * 1024),
                },
            )

        status, error, resolved_path, sizes = await asyncio.to_thread(_probe)
        details: dict[str, int | str] = {
            "path": resolved_path,
            "min_free_mb": min_free_mb,
            **sizes,
        }

        if status is CheckStatus.DEGRADED:
            return CheckOutcome.degraded(error, {"path": resolved_path})
        if status is CheckStatus.FAILED:
            return CheckOutcome.failed(error, {"path": resolved_path})

        free_mb = sizes["free_mb"]
        if free_mb < min_free_mb:
            return CheckOutcome.failed(f"可用空间不足：{free_mb}MB < {min_free_mb}MB", details)
        return CheckOutcome.ok(details=details)

    return _check


def build_default_registry(
    config: ConfigManager,
    *,
    engine: AsyncEngine | None = None,
    redis: RedisClient | None = None,
    llm: LLMClient | None = None,
    embedding: EmbeddingClient | None = None,
    rerank: RerankClient | None = None,
) -> CheckRegistry:
    """按 config.yaml 的 health.checks 装配注册表。

    配置里声明但代码未实现的检查注册为 failed；静默忽略会让 readiness 少跑防线。
    """
    registry = CheckRegistry()
    health_cfg = config.file.health
    default_timeout = health_cfg.timeout_s
    storage = config.file.storage
    probe_llm = config.file.llm.probe_on_ready
    probe_embedding = config.file.embedding.probe_on_ready
    probe_rerank = config.file.rerank.probe_on_ready

    env = config.env
    factories = {
        "database": make_database_check(
            using_placeholder_config=env.is_using_default_database(), engine=engine
        ),
        "redis": make_redis_check(
            using_placeholder_config=env.is_using_default_redis(), resource=redis
        ),
        "llm": make_llm_check(probe=probe_llm, resource=llm),
        "embedding": make_embedding_check(probe=probe_embedding, resource=embedding),
        "rerank": make_rerank_check(probe=probe_rerank, resource=rerank),
        "disk": make_disk_check(storage.data_dir, storage.min_free_mb),
    }

    for name, check_cfg in health_cfg.checks.items():
        fn = factories.get(name)
        if fn is None:
            fn = _unimplemented_check
        registry.register(
            name,
            fn,
            critical=check_cfg.critical,
            timeout_s=check_cfg.timeout_s or default_timeout,
            enabled=check_cfg.enabled,
        )
    return registry


async def _unimplemented_check() -> CheckOutcome:
    return CheckOutcome.failed("已配置的检查尚未实现")
