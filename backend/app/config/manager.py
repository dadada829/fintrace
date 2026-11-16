"""配置管理器：合并 env / config.yaml / 动态覆盖，并提供统一读取入口。

读取优先级（高 → 低）：
  1. dynamic_config 表中 is_active 的白名单键（运行时可调，可审计）
  2. config.yaml（结构性配置）
  3. 代码内默认值（保证没有配置文件也能跑）

为什么动态覆盖必须走白名单：如果允许任意键从数据库覆盖，就等于给了一个
"通过写数据库来改变服务行为"的后门——审计和回滚都无从谈起。白名单让
"可调"与"不可调"有明确边界，这也是把 gating 思想用在自己配置上的体现。

热重载现状：当前提供显式 refresh()。基于 Event Bus 的自动热重载属于 P7，
在那之前由调用方（管理接口或 SIGHUP）触发 refresh。这样避免在 P0 引入
一套还没有真实使用者的订阅机制。
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Iterable
from copy import deepcopy
from typing import Any

from pydantic import ValidationError

from app.config.loader import load_config_file
from app.config.models import ConfigFile
from app.config.settings import EnvSettings, resolve_backend_path
from app.errors import ConfigError
from app.observability.logging import get_logger

_logger = get_logger("fintrace.config")

# 允许被 dynamic_config 覆盖的键（精确匹配）
_OVERRIDABLE_EXACT: frozenset[str] = frozenset(
    {
        "logging.level",
        "logging.format",
        "http.access_log",
        "http.request_timeout_s",
        "health.timeout_s",
        "storage.min_free_mb",
        # M1 展示由每次请求读取；允许运行时关停，不改变模型或校准身份。
        "answer_presentation.enabled",
        "llm.model",
        "llm.timeout_s",
        "llm.probe_on_ready",
        # embedding 段：model 与批大小/超时是可调的（换模型、按服务端限流调批大小），
        # dim 刻意**不可覆盖** —— 它是 chunk_embeddings.embedding 的列维度契约，
        # 改它只会让写入在运行期报维度错误，而正确做法是一次新迁移（ADR-0019）。
        "embedding.model",
        "embedding.batch_size",
        "embedding.timeout_s",
        "embedding.max_retries",
        "embedding.probe_on_ready",
        # rerank 段：与 embedding 的五个键逐一对齐（2026-09-21 R-19）。
        # 动态覆盖的设计初衷就是"运行时可调、可审计"，模型通道的参数恰是最典型
        # 对象：ADR-0020 写了"8B 计费不可接受时降档到 4B"（改 rerank.model），
        # 候选集规模要随检索质量调（改 rerank.max_documents）—— 这两个都是
        # 明示的运营动作，却曾只能改 config.yaml + 重启。
        # `base_url` **刻意不加**（换供应商不是运行时动作，embedding 的也没加）；
        # rerank 没有 dim 这类 schema 契约，所以没有"刻意不可覆盖"的键。
        "rerank.model",
        "rerank.timeout_s",
        "rerank.max_retries",
        "rerank.max_documents",
        "rerank.probe_on_ready",
    }
)

# health.checks.<name>.<field> 这类结构化路径用模式匹配
_OVERRIDABLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^health\.checks\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+$"),
)

# HealthCheckSection 的全部字段。结构化路径的清单要靠它展开，
# 加字段时必须同步（否则新字段又是"能覆盖但不在清单里"）。
_HEALTH_CHECK_FIELDS: tuple[str, ...] = ("enabled", "critical", "timeout_s")


def is_overridable(key: str) -> bool:
    if key in _OVERRIDABLE_EXACT:
        return True
    return any(pattern.match(key) for pattern in _OVERRIDABLE_PATTERNS)


def overridable_keys(health_checks: Iterable[str] = ()) -> list[str]:
    """当前实例允许被动态覆盖的键清单（用于 /api/v1/meta/config）。

    结构化路径必须**展开成具体键**。旧实现只返回精确表，于是
    `health.checks.redis.critical` 明明是允许覆盖的（is_overridable 为 True），
    却不出现在清单里 —— 排障接口给出不完整清单比不给更糟：运维会据此得出
    "这个键不能调"的结论，然后去改代码或绕过流程。

    展开要依赖当前生效配置里的检查名，因为配置可以增删检查项（配置文件允许
    先于代码演进），清单得跟着变。
    """
    keys = set(_OVERRIDABLE_EXACT)
    for name in health_checks:
        keys.update(f"health.checks.{name}.{field}" for field in _HEALTH_CHECK_FIELDS)
    return sorted(keys)


def _set_dotted(tree: dict[str, Any], dotted: str, value: Any) -> None:
    """把 a.b.c = value 写进嵌套 dict，中间层不存在则创建。"""
    parts = dotted.split(".")
    node = tree
    for part in parts[:-1]:
        child = node.get(part)
        if not isinstance(child, dict):
            child = {}
            node[part] = child
        node = child
    node[parts[-1]] = value


def _get_dotted(tree: Any, dotted: str, default: Any = None) -> Any:
    node = tree
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def _anchor_relative_paths(config: ConfigFile) -> ConfigFile:
    """把配置里的相对路径锚定到 backend/（R-03）。

    见 `settings.resolve_backend_path`：相对 config_file 的静默失效是同一个坑，
    这里是 storage.data_dir 那一处 —— 从仓库根启动会在仓库根建出 var/，
    而不是在 backend/ 下。

    返回**副本**：入参可能由调用方（测试、多实例场景）持有，就地改会让人
    在别处看到被改过的配置对象，属于很难查的副作用。
    """
    anchored = config.model_copy(deep=True)
    anchored.storage.data_dir = str(resolve_backend_path(anchored.storage.data_dir))
    return anchored


class ConfigManager:
    """配置读取的唯一入口。业务代码不要直接读 os.environ 或 yaml。"""

    def __init__(
        self,
        env: EnvSettings | None = None,
        *,
        file_config: ConfigFile | None = None,
    ) -> None:
        self._env = env or EnvSettings()
        # 相对路径锚到 backend/：否则从仓库根启动时"配置读不到"是静默的
        self._config_path = str(resolve_backend_path(self._env.config_file))
        self._base_file: ConfigFile = _anchor_relative_paths(
            file_config if file_config is not None else load_config_file(self._config_path)
        )
        self._overrides: dict[str, Any] = {}
        self._effective: ConfigFile = self._base_file
        self._reload_hooks: list[Callable[[ConfigManager], None]] = []
        self._refresh_lock = asyncio.Lock()
        self._static_snapshot: dict[str, Any] | None = None

    def lock_static_settings(self) -> None:
        """中间件、地址、凭证与 schema 参数在 app 运行期间保持启动快照。"""
        self._static_snapshot = _static_settings(self._effective.model_dump(mode="json"))

    # ---- 基础访问 ----

    @property
    def env(self) -> EnvSettings:
        return self._env

    @property
    def file(self) -> ConfigFile:
        """当前生效的静态配置（已应用动态覆盖）。"""
        return self._effective

    @property
    def config_path(self) -> str:
        return self._config_path

    @property
    def overrides(self) -> dict[str, Any]:
        return dict(self._overrides)

    def get(self, dotted: str, default: Any = None) -> Any:
        """按点号路径读取生效配置，例如 get("health.timeout_s")。"""
        return _get_dotted(self._effective.model_dump(mode="json"), dotted, default)

    # ---- 派生配置（env 优先） ----

    @property
    def log_level(self) -> str:
        return (self._env.log_level or self._effective.logging.level).upper()

    @property
    def log_format(self) -> str:
        return self._env.log_format or self._effective.logging.format

    @property
    def llm_api_key(self) -> str | None:
        secret = self._env.llm_api_key
        return secret.get_secret_value() if secret is not None else None

    @property
    def llm_base_url(self) -> str:
        return self._env.llm_base_url or self._effective.llm.base_url

    @property
    def llm_model(self) -> str:
        return self._env.llm_model or self._effective.llm.model

    @property
    def embedding_api_key(self) -> str | None:
        secret = self._env.embedding_api_key
        return secret.get_secret_value() if secret is not None else None

    @property
    def embedding_base_url(self) -> str:
        return self._env.embedding_base_url or self._effective.embedding.base_url

    @property
    def embedding_model(self) -> str:
        return self._env.embedding_model or self._effective.embedding.model

    @property
    def rerank_api_key(self) -> str | None:
        """rerank 的 key 回退到 embedding 的 key。

        硅基流动的 rerank 与 embedding 是同一套凭证（2026-09-20 实测两边都通）。
        单独设 rerank key 是为了"将来 rerank 换供应商"不用改代码；没设就复用
        embedding 的，少一个必须配的变量就少一个忘配的失效点。
        """
        secret = self._env.rerank_api_key or self._env.embedding_api_key
        return secret.get_secret_value() if secret is not None else None

    @property
    def rerank_base_url(self) -> str:
        return self._env.rerank_base_url or self._effective.rerank.base_url

    @property
    def rerank_model(self) -> str:
        return self._env.rerank_model or self._effective.rerank.model

    # ---- 动态覆盖 ----

    def apply_overrides(self, overrides: dict[str, Any]) -> None:
        """应用动态覆盖。非法键被拒绝，非法值被拒绝（类型校验走 ConfigFile）。"""
        snapshot = self._prepare_snapshot(self._base_file, overrides)
        if snapshot is not None:
            self._effective, self._overrides = snapshot

    def _prepare_snapshot(
        self, base: ConfigFile, overrides: dict[str, Any]
    ) -> tuple[ConfigFile, dict[str, Any]] | None:
        accepted: dict[str, Any] = {}
        rejected: dict[str, str] = {}

        for key, value in overrides.items():
            if not is_overridable(key):
                rejected[key] = "不在可覆盖白名单内"
                continue
            accepted[key] = value

        if not accepted and rejected:
            _log_rejected(rejected)
            return None

        candidate = deepcopy(base.model_dump(mode="json"))
        for key, value in accepted.items():
            _set_dotted(candidate, key, value)

        try:
            effective = ConfigFile.model_validate(candidate)
        except ValidationError as exc:
            # 动态覆盖把配置改坏了：拒绝整批覆盖，保留原配置继续服务。
            # 宁可"改动不生效"也不能"启动不了"。
            _logger.error(
                "config_override_rejected",
                extra={"reason": "类型校验失败", "overrides": accepted, "error": str(exc)},
            )
            return None

        if (
            self._static_snapshot is not None
            and _static_settings(effective.model_dump(mode="json")) != self._static_snapshot
        ):
            _logger.error("config_refresh_rejected", extra={"reason": "结构参数变化，需要重启"})
            return None
        if self._env.env == "prod" and (self._env.log_format or effective.logging.format) != "json":
            _logger.error("config_refresh_rejected", extra={"reason": "生产环境要求 JSON 日志"})
            return None

        if rejected:
            _log_rejected(rejected)
        return effective, accepted

    async def load_overrides_from_db(self) -> dict[str, Any]:
        """从 dynamic_config 表读取启用的覆盖项。

        存储层用专用异常区分读取失败和正常没有 active 覆盖。
        """
        # 延迟导入：避免 config 层依赖 db 层造成导入环
        from app.config.store import fetch_active_overrides

        return await fetch_active_overrides()

    # ---- 刷新 ----

    def register_reload_hook(self, hook: Callable[[ConfigManager], None]) -> None:
        """注册刷新回调（P7 的自动热重载会复用同一入口）。"""
        self._reload_hooks.append(hook)

    def unregister_reload_hook(self, hook: Callable[[ConfigManager], None]) -> None:
        if hook in self._reload_hooks:
            self._reload_hooks.remove(hook)

    async def refresh(self, *, with_db: bool = True, reload_file: bool = True) -> None:
        """重新加载 config.yaml 与动态覆盖，并通知回调。"""
        async with self._refresh_lock:
            await self._refresh(with_db=with_db, reload_file=reload_file)

    async def _refresh(self, *, with_db: bool, reload_file: bool) -> None:
        base = (
            _anchor_relative_paths(load_config_file(self._config_path))
            if reload_file
            else self._base_file
        )
        overrides = self._overrides
        if with_db:
            from app.config.store import DynamicConfigUnavailableError

            try:
                overrides = await self.load_overrides_from_db()
            except DynamicConfigUnavailableError as exc:
                # 数据库暂时不可用时保留 last-known-good 动态覆盖；只有数据库
                # 成功返回空 dict 时才应清空覆盖。
                _logger.warning(
                    "dynamic_config_refresh_skipped",
                    extra={"reason": type(exc).__name__, "detail": str(exc)[:200]},
                )

        snapshot = self._prepare_snapshot(base, overrides)
        if snapshot is None:
            return
        self._base_file = base
        self._effective, self._overrides = snapshot

        for hook in self._reload_hooks:
            try:
                hook(self)
            except Exception:
                _logger.exception("config_reload_hook_failed", extra={"hook": repr(hook)})

        _logger.info(
            "config_refreshed",
            extra={
                "config_path": self._config_path,
                "overrides_applied": sorted(self._overrides),
            },
        )

    # ---- 展示 ----

    def effective_dict(self) -> dict[str, Any]:
        """给 /meta/config 用的生效配置快照。

        这里只报告"密钥是否已配置"，绝不回显密钥本身。
        字段命名刻意避开敏感词（不用 secrets / credentials / api_key 之类），
        否则脱敏层会按键名把整块信息盖掉 —— 那会让这个排障接口失去意义。
        DSN 里的密码由值级正则兜底遮掩，主机与库名保留（排障需要知道连的是哪个库）。
        """
        return {
            "env": self._env.env,
            "debug": self._env.debug,
            "config_file": self._config_path,
            "sections": self._effective.model_dump(mode="json"),
            "dynamic_overrides": self._overrides,
            "overridable_keys": overridable_keys(self._effective.health.checks),
            "integrations": {
                "database": {
                    "url": self._env.database_url,
                    "pool_size": self._env.db_pool_size,
                    "pool_max_overflow": self._env.db_pool_max_overflow,
                },
                "redis": {
                    "enabled": self._env.redis_enabled,
                    "url": self._env.redis_url,
                },
                "llm": {
                    "base_url": self.llm_base_url,
                    "model": self.llm_model,
                    # 只报状态，不回显值。字段名不用 "api_key_state"，
                    # 因为它含敏感词 "api_key"，会被脱敏层替换成 [REDACTED]
                    "key_state": "configured" if self._env.llm_api_key else "missing",
                },
                "embedding": {
                    "base_url": self.embedding_base_url,
                    "model": self.embedding_model,
                    "dim": self._effective.embedding.dim,
                    "key_state": "configured" if self._env.embedding_api_key else "missing",
                },
                # rerank 的 key_state 看**回退后的** key（没单独配就复用 embedding 的），
                # 否则会出现"embedding 配了、rerank 显示 missing"的误导快照
                "rerank": {
                    "base_url": self.rerank_base_url,
                    "model": self.rerank_model,
                    "max_documents": self._effective.rerank.max_documents,
                    "key_state": "configured" if self.rerank_api_key else "missing",
                },
            },
        }


def _log_rejected(rejected: dict[str, str]) -> None:
    _logger.warning("config_override_rejected", extra={"rejected": rejected})


def _static_settings(tree: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in tree.items():
        dotted = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(_static_settings(value, dotted))
        elif not is_overridable(dotted):
            result[dotted] = value
    return result


# ---------------------------------------------------------------------------
# 进程级单例
#
# 刻意不在导入时创建：如果模块级就构造 ConfigManager，那么 import 顺序会
# 决定配置是否正确加载，测试里也没法换成临时配置。显式 init/get 让依赖关系
# 可见，代价是启动路径上多一行 init_config()。
# ---------------------------------------------------------------------------
_manager: ConfigManager | None = None


def init_config(env: EnvSettings | None = None) -> ConfigManager:
    global _manager
    _manager = ConfigManager(env)
    return _manager


def set_config(manager: ConfigManager) -> None:
    """挂载一个外部构造的 ConfigManager（测试注入 / 多实例场景）。"""
    global _manager
    _manager = manager


def get_config() -> ConfigManager:
    if _manager is None:
        # 内部提示只进日志：响应体里出现"请先调用 init_config()"属于把实现细节
        # 交给调用方（ADR-0007：可以降级，但对外文案不该暴露内部状态名）。
        # 对外只给 CONFIG_ERROR 的默认文案。
        _logger.error(
            "config_not_initialized",
            extra={"hint": "请先调用 init_config()", "impact": "请求无法读取配置"},
        )
        raise ConfigError(details={"reason": "config_not_initialized"})
    return _manager


def get_config_or_none() -> ConfigManager | None:
    """取当前全局管理器，未初始化时返回 None（**不会**抛异常）。

    存在意义是 owner 判定：lifespan 关闭时要能回答"这个全局实例是不是我建的"，
    见 app/main.py 的 _shutdown_dependencies。
    """
    return _manager


def reset_config() -> None:
    """仅供测试与热重载使用。"""
    global _manager
    _manager = None
