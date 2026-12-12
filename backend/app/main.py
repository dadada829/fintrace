"""应用装配入口。

一个关键的顺序约束（踩过坑，记在这里）：**配置必须在 create_app() 阶段加载，
不能拖到 lifespan 里**。原因是 Starlette 在第一次 ASGI 调用时（也就是 uvicorn
发 lifespan.startup 的那一刻）就构建完中间件栈，而中间件需要读配置（trace 头名、
跳过的路径、CORS 白名单）。如果配置在 lifespan 里才初始化，中间件就只能用默认值，
表现为"改了 config.yaml 但中间件行为不变"这种很难查的问题。
（例外：超时中间件**每条请求现读**配置，目的是跟上 dynamic_config 的运行期覆盖 ——
它读的是"已存在的管理器"，不是把值缓存进中间件，见 api/middleware/timeout.py。）

启动序列：
  1. setup_logging     —— 最先，之后每一步都可能需要日志
  2. validate_for_env  —— 环境跨字段校验（prod 危险组合直接拒启，见 F-01）
  3. init_config       —— fail-fast，配置错误直接让进程起不来
  4. 装配中间件/路由    —— 依赖配置，必须在 lifespan 之前
  5. lifespan 内初始化依赖（DB / Redis / LLM）
     · Redis、LLM 失败不阻断启动（可选增强层）
     · DB 引擎构造失败通常不阻断启动，由 /readyz 报 503 摘流量
     · 显式启用会话记忆 V2 时，必须在启动前核验实际使用的数据库 schema
     · 这样"配置错"（进程起不来）与"依赖挂"（起来但不可接流量）能被明确区分
  5. 构建健康检查注册表

为什么不用模块级 `app = FastAPI()`：模块级实例会让 import 产生副作用
（重新配置日志），测试也无法为每个用例构造独立配置。工厂函数把控制权交还调用方。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from uuid import UUID

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app import __version__
from app.acquisition.runtime import assemble_acquisition
from app.answer.question_runs import AnnualQuestionRuns
from app.api.middleware.errors import register_exception_handlers
from app.api.middleware.no_store import NoStoreAuthenticatedJsonMiddleware
from app.api.middleware.timeout import RequestTimeoutMiddleware
from app.api.middleware.trace import TraceIdMiddleware
from app.api.product_access import (
    AccessRegistry,
    ProductAccessMiddleware,
    allowed_documents,
    lock_allowed_documents,
)
from app.api.routers import (
    acquisition,
    conversations,
    documents,
    fact_production,
    governance,
    health,
    meta,
    preparations,
    product_sources,
    question_runs,
    retrieve,
    run_views,
    runs,
    upload_product,
)
from app.cache.redis import RedisClient, get_redis_or_none, init_redis, reset_redis
from app.config.manager import (
    ConfigManager,
    get_config,
    get_config_or_none,
    init_config,
    reset_config,
    set_config,
)
from app.config.settings import EnvSettings, resolve_backend_path
from app.conversations.memory_writes import require_memory_schema
from app.db.session import dispose_engine, init_engine
from app.embed.client import (
    EmbeddingClient,
    get_embedding_or_none,
    init_embedding,
    reset_embedding,
)
from app.embed.jobs import IndexRuntime
from app.errors import ConfigError
from app.facts.issuer import IssuerCatalog
from app.facts.official_reference import OfficialReferenceManifest
from app.facts.production import FactProductionRuntime
from app.gating.runtime import GovernanceRuntime
from app.health.checks import build_default_registry
from app.health.registry import CheckRegistry
from app.health.service import HealthService
from app.ingest.jobs import IngestRuntime
from app.llm.client import LLMClient, get_llm_or_none, init_llm, reset_llm
from app.observability.logging import get_logger, setup_logging
from app.preparation.assembly import assemble as assemble_preparation
from app.rag.calibration import load_calibrations
from app.rag.native_statement_probe import prepare_native_statement_worker
from app.rerank.client import RerankClient, get_rerank_or_none, init_rerank, reset_rerank
from app.runs.runtime import RunsRuntime
from app.runs.wiring import build_action_registry

_logger = get_logger("fintrace.app")

DESCRIPTION = """
**FinTrace** —— 面向财报尽调的高可靠 Agent 系统（后端控制面）。

本服务是系统的唯一权威（SSOT）：状态流转、工具执行、事实落盘都由它决定，
模型只产出意图与参数。

**响应约定**：所有接口（含错误）返回统一信封 `{code, message, data, trace_id}`；
响应头回写 `X-Trace-Id`，可用于在后端日志中定位完整链路。
"""


def create_app(
    env: EnvSettings | None = None,
    *,
    config: ConfigManager | None = None,
    health_registry: CheckRegistry | None = None,
    configure_logging: bool = True,
    load_db_overrides: bool = True,
    ingest_session_factory: async_sessionmaker[AsyncSession] | None = None,
    runs_session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> FastAPI:
    """构造 FastAPI 应用。

    参数暴露出来是为了可测试性：测试可以注入临时配置与桩检查，
    完全不需要真实数据库 / Redis。load_db_overrides=False 用于避免
    单测/迁移容器在启动时去连库读动态配置。
    """
    settings = env or EnvSettings()

    # 环境跨字段校验（F-01 回归修复）：prod + debug / prod + console 日志这类
    # 危险组合必须让进程起不来。放在最前面 —— 晚一步就可能留下半初始化的
    # 全局单例。校验只依赖 EnvSettings 自身，与注入的 config 无关，测试的
    # env="test" 默认组合可全部通过。
    settings.validate_for_env()

    # ---- 1. 配置（必须早于中间件装配） ----
    if config is None:
        manager = init_config(settings)
    else:
        manager = config
        set_config(manager)
    manager.lock_static_settings()
    if settings.env == "prod" and manager.file.answer_synthesis.a_share_profile is not None:
        raise ConfigError("A_SHARE_V1 仍处于隔离验证阶段，生产环境不可启用")

    conversation_config = manager.file.conversations
    history_runtime = None
    if conversation_config.memory_v2_enabled:
        if settings.env == "prod":
            raise ConfigError("会话记忆 V2 尚未通过正式验收，生产环境不可启用")
        history_runtime = conversations.ConversationHistoryRuntime(
            model_parsing=conversation_config.memory_v2_model_parsing_enabled
        )

    # ---- 2. 日志 ----
    if configure_logging:
        setup_logging(level=manager.log_level, fmt=manager.log_format)

    _logger.info(
        "app_created",
        extra={
            "service": manager.file.app.name,
            "version": __version__,
            "env": settings.env,
            "config_file": manager.config_path,
            "api_prefix": manager.file.app.api_prefix,
        },
    )

    started_at = time.monotonic()
    calibration_config = manager.file.retrieval
    calibrations = load_calibrations(
        calibration_config.calibration_file, calibration_config.calibration_sha256
    )
    _logger.info(
        "score_calibrations_loaded",
        extra={"calibration_refs": [entry.ref for entry in calibrations.all()]},
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = _init_database(manager)
        if manager.file.runs.annual_question_enabled and engine is None:
            raise ConfigError("问题任务需要 PostgreSQL 数据库")
        if history_runtime is not None:
            if engine is None:
                raise ConfigError("会话记忆 V2 需要可用的 PostgreSQL 数据库")
            try:
                await require_memory_schema(
                    ingest_session_factory
                    or async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
                )
            except (ConfigError, asyncio.CancelledError):
                await dispose_engine(engine)
                raise
        # 动态覆盖必须先于依赖构造加载：LLM/Embedding 等客户端在构造时
        # 固化 model/timeout，若先初始化再 refresh，启动后的实例会继续使用旧值。
        if load_db_overrides:
            try:
                await manager.refresh(with_db=True, reload_file=False)
            except Exception:
                _logger.exception("config_refresh_failed")

        # logging.* 同样是在构造期消费；刷新后重新应用，确保动态日志配置
        # 在本次启动中生效。setup_logging 本身支持幂等调用。
        if configure_logging:
            setup_logging(level=manager.log_level, fmt=manager.log_format)

        deps = _init_dependencies(manager, engine=engine)
        app.state.resources = deps

        # 建立 Redis 连接。
        # 必须显式调用 connect()：init_redis() 只构造客户端对象，不会拨号。
        # 少了这一步，Redis 会永远处于"连接未建立"，而所有依赖它的能力
        # （短期缓存 / 事件唤醒 / 跨实例通知）都会静默降级 ——
        # 表现为"代码写了但永远不生效"，属于最难排查的一类问题。
        # connect() 内部已捕获异常并返回 bool，失败不会阻断启动。
        if deps.redis.enabled:
            await deps.redis.connect()

        registry = health_registry or build_default_registry(
            manager,
            engine=deps.engine,
            redis=deps.redis,
            llm=deps.llm,
            embedding=deps.embedding,
            rerank=deps.rerank,
        )
        app.state.health_service = HealthService(registry, manager)

        def reload_resources(current: ConfigManager) -> None:
            deps.llm.reconfigure(model=current.llm_model, timeout_s=current.file.llm.timeout_s)
            cfg = current.file.embedding
            deps.embedding.reconfigure(
                model=current.embedding_model,
                timeout_s=cfg.timeout_s,
                batch_size=cfg.batch_size,
                max_retries=cfg.max_retries,
            )
            rerank_cfg = current.file.rerank
            deps.rerank.reconfigure(
                model=current.rerank_model,
                timeout_s=rerank_cfg.timeout_s,
                max_documents=rerank_cfg.max_documents,
                max_retries=rerank_cfg.max_retries,
            )
            if configure_logging:
                setup_logging(level=current.log_level, fmt=current.log_format)
            if health_registry is None:
                app.state.health_service = HealthService(
                    build_default_registry(
                        current,
                        engine=deps.engine,
                        redis=deps.redis,
                        llm=deps.llm,
                        embedding=deps.embedding,
                        rerank=deps.rerank,
                    ),
                    current,
                )

        manager.register_reload_hook(reload_resources)
        app.state.facts = None
        ingest_config = manager.file.ingest
        official_references = None
        if (
            engine is not None
            and ingest_config.official_reference_manifest_file
            and ingest_config.official_reference_manifest_sha256
        ):
            manifest_path = resolve_backend_path(ingest_config.official_reference_manifest_file)
            official_references = OfficialReferenceManifest(
                await asyncio.to_thread(manifest_path.read_bytes),
                ingest_config.official_reference_manifest_sha256,
                manifest_path.parent,
            )
        app.state.official_references = official_references
        if engine is not None and manager.file.ingest.auto_facts_enabled:
            catalog = None
            if ingest_config.issuer_catalog_file and ingest_config.issuer_catalog_sha256:
                catalog = IssuerCatalog(
                    await asyncio.to_thread(
                        resolve_backend_path(ingest_config.issuer_catalog_file).read_bytes
                    ),
                    ingest_config.issuer_catalog_sha256,
                )
            app.state.facts = FactProductionRuntime(
                ingest_session_factory
                or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                catalog=catalog,
                official_references=official_references,
                concurrency=ingest_config.max_concurrent_jobs,
            )
            app.state.facts.start_recovery()
        app.state.indexing = None
        if engine is not None:
            cfg = manager.file.embedding
            app.state.indexing = IndexRuntime(
                ingest_session_factory
                or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                manager.file.ingest,
                EmbeddingClient(
                    base_url=manager.embedding_base_url,
                    api_key=manager.embedding_api_key,
                    model=manager.embedding_model,
                    dim=cfg.dim,
                    batch_size=cfg.batch_size,
                    timeout_s=cfg.timeout_s,
                    max_retries=0,
                ),
            )
            app.state.indexing.start_recovery()
        app.state.ingest = (
            IngestRuntime(
                ingest_session_factory
                or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                manager.file.ingest,
                deps.embedding,
                facts=app.state.facts,
                indexing=app.state.indexing,
            )
            if engine is not None
            else None
        )
        if app.state.ingest is not None:
            app.state.ingest.start_recovery()
        # P4 编排运行时（ADR-0034 D1）。inline_worker 默认 false：worker 走独立进程
        # `python -m app.runs.worker`，同进程部署只是少起一个进程的便利选项。
        action_registry = (
            await build_action_registry(settings, manager) if engine is not None else None
        )
        governance_runtime: GovernanceRuntime | None = None
        if engine is not None and manager.file.governance.enabled:
            governance_runtime = GovernanceRuntime(
                runs_session_factory
                or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                manager.file.governance,
                manager.file.runs,
            )
            if action_registry is not None:
                action_registry.register(governance_runtime.action)
                governance_runtime.bind_action_registry(action_registry)
            await governance_runtime.start()
            app.state.governance = governance_runtime
        else:
            app.state.governance = None
        app.state.acquisition = None
        app.state.preparation = None
        app.state.runs = None
        app.state.annual_question_runs = None
        question_worker: asyncio.Task[None] | None = None
        try:
            if engine is not None:
                app.state.acquisition = await assemble_acquisition(
                    runs_session_factory
                    or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                    manager.file,
                    wake_ingest=app.state.ingest.start,
                )
                app.state.runs = RunsRuntime(
                    runs_session_factory
                    or async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                    manager.file.runs,
                    registry=action_registry,
                    acquisition_registry=(
                        app.state.acquisition.registry
                        if app.state.acquisition is not None
                        else None
                    ),
                    worker_workflow_enabled=(
                        manager.file.runs.workflow_enabled or (governance_runtime is not None)
                    ),
                )
            if governance_runtime is not None and app.state.runs is not None:
                governance_runtime.set_waker(app.state.runs.wake_worker)
            if app.state.acquisition is not None and app.state.runs is not None:
                app.state.acquisition.set_waker(app.state.runs.wake_worker)
            if app.state.runs is not None and manager.file.runs.inline_worker:
                app.state.runs.start_inline_worker()
            if governance_runtime is not None and app.state.ingest is not None:
                app.state.preparation = await assemble_preparation(
                    governance_runtime.factory,
                    app.state.ingest.factory,
                    manager.file,
                    acquisition=app.state.acquisition,
                    facts=app.state.facts,
                )
            app.state.conversation_history = history_runtime
            profile = manager.file.answer_synthesis.a_share_profile
            if (
                manager.file.runs.annual_question_enabled
                and access_registry is not None
                and profile is not None
                and app.state.runs is not None
            ):
                sessions = app.state.runs.factory
                entries = {entry.principal: entry for entry in access_registry.entries}

                async def authorize_question(
                    db: AsyncSession, principal: str, ids: set[UUID], lock: bool
                ) -> set[UUID]:
                    entry = entries.get(principal)
                    if entry is None:
                        return set()
                    if lock:
                        return await lock_allowed_documents(db, entry, ids)
                    return ids & await allowed_documents(sessions, entry, db=db)

                service = AnnualQuestionRuns(sessions, profile, authorize_question)
                app.state.annual_question_runs = service
                question_worker = asyncio.create_task(
                    service.serve(manager.file.runs.scanner_poll_s), name="annual-question-worker"
                )
            if (
                engine is not None
                and profile is not None
                and (
                    profile.native_statement_audit_enabled
                    or profile.native_statement_fallback_enabled
                )
            ):
                await prepare_native_statement_worker()
            _logger.info("app_started", extra={"health_checks": registry.names()})
            yield
        finally:
            app.state.conversation_history = None
            app.state.annual_question_runs = None
            if question_worker is not None:
                question_worker.cancel()
                with suppress(asyncio.CancelledError):
                    await question_worker
            if app.state.preparation is not None:
                await app.state.preparation.close()
            # 先让执行中的步骤收尾，再关闭它们依赖的 MCP、下载和 P1 客户端。
            if app.state.runs is not None:
                await app.state.runs.close()
            elif action_registry is not None:
                await action_registry.close()
            if app.state.acquisition is not None:
                await app.state.acquisition.close()
            if governance_runtime is not None:
                await governance_runtime.close()
            if app.state.ingest is not None:
                await app.state.ingest.close()
            if app.state.facts is not None:
                await app.state.facts.close()
            if app.state.indexing is not None:
                await app.state.indexing.close()
            manager.unregister_reload_hook(reload_resources)
            _logger.info("app_stopping")
            await _shutdown_dependencies(deps)

    app = FastAPI(
        title="FinTrace API",
        description=DESCRIPTION,
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    app.state.config = manager
    app.state.calibrations = calibrations
    app.state.p7_enabled = manager.file.p7.enabled
    app.state.preparation_enabled = manager.file.preparation.enabled
    app.state.conversations_enabled = conversation_config.enabled
    app.state.conversation_history = None
    app.state.started_at_monotonic = started_at

    _register_middleware(app, manager, settings)
    access = manager.file.ingest
    access_registry = None
    if access.product_access_file and access.product_access_sha256:
        access_registry = AccessRegistry.load(
            resolve_backend_path(access.product_access_file), access.product_access_sha256
        )
        app.add_middleware(
            ProductAccessMiddleware,
            registry=access_registry,
            prefix=manager.file.app.api_prefix,
        )
    register_exception_handlers(app)
    _register_routes(app, manager)
    app.include_router(upload_product.router, prefix=manager.file.app.api_prefix)
    if access.product_access_file and access.product_access_sha256:
        app.include_router(conversations.router, prefix=manager.file.app.api_prefix)
        app.include_router(product_sources.router, prefix=manager.file.app.api_prefix)
        if manager.file.runs.annual_question_enabled:
            app.include_router(question_runs.router, prefix=manager.file.app.api_prefix)
    app.include_router(upload_product.page_router)

    return app


@dataclass
class _Dependencies:
    """本 app 实例创建的进程级资源。

    记下来的目的只有一个：关闭时能回答"当前全局实例是不是我建的"（R-05）。
    """

    config: ConfigManager
    engine: AsyncEngine | None
    redis: RedisClient
    llm: LLMClient
    embedding: EmbeddingClient
    rerank: RerankClient


def _init_database(manager: ConfigManager) -> AsyncEngine | None:
    env = manager.env
    try:
        return init_engine(
            env.database_url,
            echo=env.db_echo,
            pool_size=env.db_pool_size,
            max_overflow=env.db_pool_max_overflow,
            pool_timeout_s=env.db_pool_timeout_s,
        )
    except Exception:
        _logger.exception("db_engine_init_failed")
        return None


def _init_dependencies(manager: ConfigManager, *, engine: AsyncEngine | None) -> _Dependencies:
    """初始化 DB / Redis / LLM，并返回本次创建的资源。

    三者都刻意"只记日志不抛异常"：依赖不可用应该是 /readyz 的判定结果，
    而不是进程启动失败。否则一个探针能修好的问题会被升级成重启风暴。
    """
    env = manager.env

    redis_client = init_redis(env.redis_url, enabled=env.redis_enabled)
    llm_client = init_llm(
        base_url=manager.llm_base_url,
        api_key=manager.llm_api_key,
        model=manager.llm_model,
        timeout_s=manager.file.llm.timeout_s,
    )
    # 构造不发起网络请求（同 llm）：向量化配置缺失/服务不可用由 /readyz 报 degraded，
    # 真正的探活是 `python scripts/dev.py embedding`
    embedding_cfg = manager.file.embedding
    embedding_client = init_embedding(
        base_url=manager.embedding_base_url,
        api_key=manager.embedding_api_key,
        model=manager.embedding_model,
        dim=embedding_cfg.dim,
        timeout_s=embedding_cfg.timeout_s,
        batch_size=embedding_cfg.batch_size,
        max_retries=embedding_cfg.max_retries,
    )
    rerank_cfg = manager.file.rerank
    rerank_client = init_rerank(
        base_url=manager.rerank_base_url,
        api_key=manager.rerank_api_key,
        model=manager.rerank_model,
        timeout_s=rerank_cfg.timeout_s,
        max_documents=rerank_cfg.max_documents,
        max_retries=rerank_cfg.max_retries,
    )
    return _Dependencies(
        config=manager,
        engine=engine,
        redis=redis_client,
        llm=llm_client,
        embedding=embedding_client,
        rerank=rerank_client,
    )


async def _shutdown_dependencies(deps: _Dependencies) -> None:
    """按 owner 释放进程级单例（R-05）。

    config / redis / llm / engine 都是**进程级**单例，而 finally 原先是无条件
    reset 的：同进程里构造两个 app 时（测试的多 app 用例、一次性脚本、将来可能
    的嵌入/多实例场景），先关闭的那个会把另一个正在用的资源清掉，表现为
    另一个 app 报"配置管理器尚未初始化"或"数据库引擎尚未初始化" —— 与真正的
    原因（别人替你清了全局状态）完全不像，排查方向被带偏。

    所以只释放"当前全局实例确实是我创建的"那一份。改动很小，但它把
    "谁有权销毁全局状态"这件事说清楚了。
    """
    if get_redis_or_none() is deps.redis:
        await reset_redis()
    else:
        await deps.redis.close()
    await deps.llm.close()
    if get_llm_or_none() is deps.llm:
        # 三个模型通道现在共享各自的 httpx 连接池（O-11 第 2 步），
        # 不关就会在"同进程反复构造 app"的场景里持续留下未回收的连接池。
        reset_llm()
    await deps.embedding.close()
    if get_embedding_or_none() is deps.embedding:
        reset_embedding()
    await deps.rerank.close()
    if get_rerank_or_none() is deps.rerank:
        reset_rerank()
    if deps.engine is not None:
        await dispose_engine(deps.engine)
    if get_config_or_none() is deps.config:
        reset_config()


def _register_middleware(app: FastAPI, manager: ConfigManager, settings: EnvSettings) -> None:
    """装配中间件。

    **顺序语义以 Starlette 源码为准**（很容易搞反）：`add_middleware` 内部是
    `user_middleware.insert(0, ...)`，加上 build 时是 `reversed(...)` 逐层包裹，
    净效果是**最后 add 的在最外层**。所以下面按"从内到外"的顺序书写：

        ServerError → Trace → CORS → Timeout → ExceptionMiddleware → 路由

    为什么 Timeout 必须在最内层：它自己生成的 504 要往外流经 CORS（跨域场景下
    浏览器才读得到真实错误，否则只报"CORS 错误"，排查方向被带偏）与 Trace
    （补 trace 头 + 记访问日志）。凡在它外侧的中间件都能看到这个 504，反之看不到。

    为什么 CORS 在 Trace 内侧也可以：4xx/5xx 全部由 ExceptionMiddleware 的处理器
    生成，它们位于 CORS 内侧，响应照样带上 CORS 头。真正的例外是
    ServerErrorMiddleware 处理的未捕获异常 —— 它在所有中间件之外，拿不到 CORS 头；
    那是 Starlette 的结构性限制，靠调顺序解决不了（所以 errors.py 里那批处理器
    会自己写 trace 头）。
    """
    http_cfg = manager.file.http
    origins = list(http_cfg.cors_origins)

    # 最内层
    app.add_middleware(RequestTimeoutMiddleware, config=manager)

    if origins:
        # allow_origins=["*"] 与 allow_credentials=True 是浏览器明确禁止的组合，
        # 这里显式降级而不是交给浏览器报错
        allow_credentials = "*" not in origins
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=allow_credentials,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=[http_cfg.trace_header],
        )

    # 认证 JSON 响应统一 no-store，避免中间缓存保存业务正文/错误细节。
    app.add_middleware(NoStoreAuthenticatedJsonMiddleware)

    # Trace 最后 add，位于最外层，记录经 no-store 处理后的最终响应。
    app.add_middleware(
        TraceIdMiddleware,
        header_name=http_cfg.trace_header,
        access_log=http_cfg.access_log,
        skip_paths=http_cfg.access_log_skip_paths,
        config=manager,
    )


def _register_routes(app: FastAPI, manager: ConfigManager) -> None:
    """挂载路由。

    健康检查挂根路径（不带版本前缀）：探针是基础设施关注点，不该随业务 API 版本变化。
    业务接口统一挂 api_prefix（默认 /api/v1）。
    """
    prefix = manager.file.app.api_prefix
    app.include_router(health.router)
    app.include_router(meta.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(fact_production.router, prefix=prefix)
    app.include_router(acquisition.router, prefix=prefix)
    app.include_router(retrieve.router, prefix=prefix)
    app.include_router(runs.router, prefix=prefix)
    app.include_router(governance.router, prefix=prefix)
    # P7 读取面：路由常挂；缺少 P6 治理运行时/身份时由依赖 fail-closed。
    app.include_router(run_views.router, prefix=prefix)
    app.include_router(preparations.router, prefix=prefix)


def get_app_config() -> ConfigManager:
    """FastAPI 依赖：取当前配置管理器。"""
    return get_config()


def main() -> None:  # pragma: no cover - 仅用于本地 `python -m app.main`
    import uvicorn

    settings = EnvSettings()
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
        reload=settings.env in ("local", "dev"),
    )


if __name__ == "__main__":  # pragma: no cover
    main()
