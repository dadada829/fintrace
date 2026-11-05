"""API 与独立 worker 共用的 OQ9 装配：显式 manifest、独立只读 DSN、失败即拒绝。"""

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.settings import EnvSettings, resolve_backend_path
from app.diligence.action import DiligenceAction
from app.diligence.online import AttributionAction
from app.errors import ConfigError
from app.runs.actions import ActionRegistry, NoopAction
from app.runs.isolation import verify_environment
from app.runs.retrieval import RetrievalAction, RetrievalManifest


async def build_action_registry(settings: EnvSettings, config: ConfigManager) -> ActionRegistry:
    if settings.env == "prod" and config.file.runs.workflow_enabled:
        raise ConfigError("P4-B 尚未完成验收，禁止在生产启用")
    path = config.file.runs.retrieval_manifest_path
    from app.runs.actions import Action

    local: list[Action] = (
        [
            DiligenceAction(
                settings.llm_api_key.get_secret_value()
                if settings.llm_api_key is not None
                else None
            )
        ]
        if config.file.runs.diligence_enabled
        else []
    )
    if config.file.runs.diligence_attribution_enabled:
        if not config.file.runs.diligence_enabled or settings.llm_api_key is None:
            raise ConfigError("在线归因需要显式启用 P5 并设置 LLM 密钥")
        local.append(AttributionAction(settings.llm_api_key.get_secret_value()))
    if path is None:
        return ActionRegistry([NoopAction(), *local])
    manifest = RetrievalManifest.model_validate_json(resolve_backend_path(path).read_bytes())
    reader_url = settings.runs_retrieval_database_url
    if not reader_url:
        raise ConfigError("OQ9 需要显式 FINTRACE_RUNS_RETRIEVAL_DATABASE_URL，禁止回落主写库")
    parsed = make_url(reader_url)
    writer = make_url(settings.database_url)
    if parsed.username == writer.username and parsed.database == writer.database:
        raise ConfigError("OQ9 账本写角色与语料读角色必须分离")
    profiles = (manifest.embedding, manifest.rerank, *manifest.receipt_lookups.values())
    if settings.env == "prod" and any(profile.test_only for profile in profiles):
        raise ConfigError("生产环境不能启用测试供应商能力")
    embedding_key = config.embedding_api_key
    rerank_key = config.rerank_api_key
    if not embedding_key or not rerank_key:
        raise ConfigError("OQ9 已启用但模型凭据未配置")
    if not manifest.embedding.verified or not manifest.rerank.verified:
        raise ConfigError("OQ9 供应商能力尚未验证，拒绝启用")
    search_path = ",".join(manifest.reader.search_path)
    engine = create_async_engine(
        reader_url,
        connect_args={
            "server_settings": {
                "search_path": search_path,
                "default_transaction_read_only": "on",
            }
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        await verify_environment(factory, manifest.reader)
        action = RetrievalAction(
            manifest,
            factory,
            embedding_api_key=embedding_key,
            rerank_api_key=rerank_key,
            owned_engine=engine,
        )
        return ActionRegistry([NoopAction(), action, *local])
    except BaseException:
        await engine.dispose()
        raise
