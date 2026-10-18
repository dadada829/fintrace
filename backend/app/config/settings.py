"""环境配置（.env / 环境变量）。

这一层只放两类东西：
1. 密钥（API Key、DB 密码所在的 DSN）—— 绝不进 Git、绝不进数据库
2. 部署差异（环境的 DSN、Redis 地址、是否 debug）

业务行为参数一律放 config.yaml 或 dynamic_config，不要塞进环境变量，
否则"这个值谁改的、什么时候改的"就无从追溯。

**关于下面那些"默认值"**：它们是本地开发的占位回退值，不是本项目的实际配置。
真实的 DSN / 密码只写在 `backend/.env`（已被 .gitignore 忽略）。
优先级：环境变量 > `.env` > 这里的默认值。

不要把真实地址或密码填进本文件 —— 本文件受 Git 跟踪，一旦写入就等于把
密码提交进版本历史，且无法通过后续删除挽回（历史里永久留存）。

`app/api/routers/meta.py` 的 `GET /api/v1/meta/config` 可以查看当前生效值，
用来确认"到底用的是 .env 还是默认值"。

fail-fast：validate_for_env() 在启动时调用，配置问题必须在进程起来的
第一秒暴露，而不是等到线上某个分支被触发。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.errors import ConfigError

AppEnv = Literal["local", "dev", "test", "prod"]

_PROD = "prod"

# backend/ 目录（本文件位于 backend/app/config/settings.py）
BACKEND_DIR = Path(__file__).resolve().parents[2]

# .env 用绝对路径锚定，而不是相对当前工作目录。
# 原因：`env_file=(".env",)` 是 cwd 相对的 —— 从 backend/ 之外启动
# （例如在仓库根跑 uvicorn、或在 IDE 里把工作目录设成项目根）时，
# .env 会被**静默忽略**，然后回落到下面的 localhost 默认值。
# 症状是"连不上数据库"但配置看起来明明是对的，排查方向极易被带偏。
# 锚定到 backend/ 后，从哪里启动都能读到同一份 .env。
ENV_FILE = BACKEND_DIR / ".env"


def resolve_backend_path(value: str | Path) -> Path:
    """把相对路径锚定到 backend/，绝对路径原样返回。

    与 ENV_FILE 是同一个坑的两处：
    1. `settings.config_file` 默认 "config.yaml"，`Path("config.yaml").exists()`
       是 cwd 相对的 —— 从仓库根启动时文件找不到，而 `load_config_file`
       **静默**返回全默认配置（不报错、不打日志），于是"改了配置不生效"，
       且可观测差异可能只是某个超时从 2s 变成 3s，几乎不可能联想到配置没加载。
    2. `storage.data_dir` 默认 "./var/data" —— 从仓库根启动会在仓库根建出
       var/，而不是在 backend/ 下。

    注意：读的是模块级 BACKEND_DIR（而不是在函数里算一次），这样测试可以
    把它指到临时目录，验证"锚定"这件事本身。
    """
    path = Path(value)
    return path if path.is_absolute() else BACKEND_DIR / path


# 本地占位值：故意指向 127.0.0.1 且用不存在的账号，
# 这样"忘了配 .env"会立刻表现为连接失败（fail fast），
# 而不是悄悄连上某个意外的库。
DEFAULT_DATABASE_URL = "postgresql+asyncpg://fintrace:fintrace@127.0.0.1:5432/fintrace"
DEFAULT_REDIS_URL = "redis://127.0.0.1:6379/0"


class EnvSettings(BaseSettings):
    """环境变量（前缀 FINTRACE_）。"""

    model_config = SettingsConfigDict(
        env_prefix="FINTRACE_",
        env_file=(str(ENV_FILE),),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    env: AppEnv = "local"
    debug: bool = False

    # 配置文件路径。相对路径会被锚定到 backend/（见 resolve_backend_path），
    # 因此从仓库根启动也能读到同一份配置
    config_file: str = "config.yaml"

    # 覆盖 config.yaml 的高频项；留空表示不覆盖
    log_level: str | None = None
    log_format: Literal["json", "console"] | None = None

    database_url: str = DEFAULT_DATABASE_URL
    # P4 检索专用只读角色；未配置时禁止回退到主写库。
    runs_retrieval_database_url: str | None = None
    db_echo: bool = False
    db_pool_size: int = Field(default=10, ge=1)
    db_pool_max_overflow: int = Field(default=5, ge=0)
    # 取连接的等待上限（秒）。默认 10，见 db/session.py 的 DEFAULT_POOL_TIMEOUT_S：
    # 必须显式且远小于 http.request_timeout_s，否则池耗尽表现为"偶发 30 s 卡顿"
    # 而不是可解释的错误（2026-09-21 优化审查 O-17）。
    db_pool_timeout_s: float = Field(default=10.0, gt=0)

    redis_url: str = DEFAULT_REDIS_URL
    redis_enabled: bool = True

    llm_api_key: SecretStr | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None

    # 向量化（embedding）单独一套凭证：对话模型与 embedding 往往不是同一个供应商
    # （例如对话走 DeepSeek、向量走硅基流动的 BGE-M3），共用一个 key 会立刻不成立。
    embedding_api_key: SecretStr | None = None
    embedding_base_url: str | None = None
    embedding_model: str | None = None

    # 重排（rerank）。api_key **刻意不设默认**：硅基流动的 rerank 与 embedding
    # 同 key，manager 层会回退到 embedding_api_key（见 ConfigManager.rerank_api_key）；
    # 这里单独留一个变量是为了"将来 rerank 换供应商"时不用改代码。
    rerank_api_key: SecretStr | None = None
    rerank_base_url: str | None = None
    rerank_model: str | None = None

    def is_using_default_database(self) -> bool:
        """是否在用本地占位值（说明 .env 没配或没被读到）。

        供 /readyz 或排障使用：把"配置缺失"和"依赖挂了"区分开，
        否则两者在日志里长得一样，都会表现为"连不上数据库"。
        """
        return self.database_url == DEFAULT_DATABASE_URL

    def is_using_default_redis(self) -> bool:
        return self.redis_url == DEFAULT_REDIS_URL

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        # 必须是 async 驱动。用同步驱动会让整个 asyncio 事件循环被阻塞，
        # 这类错误在压测前很难发现，所以在配置阶段直接拦住。
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("database_url 必须以 postgresql+asyncpg:// 开头（异步驱动）")
        parts = urlsplit(value)
        if not parts.hostname:
            raise ValueError("database_url 缺少主机名")
        return value

    @field_validator("redis_url")
    @classmethod
    def _check_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://", "unix://")):
            raise ValueError("redis_url 必须以 redis:// 或 rediss:// 开头")
        return value

    def validate_for_env(self) -> None:
        """跨字段校验。生产环境的危险组合在这里拒绝启动。"""
        problems: list[str] = []

        if self.env == _PROD:
            if self.debug:
                problems.append("prod 环境不允许 debug=True")
            if self.log_format == "console":
                problems.append("prod 环境必须使用 json 日志格式以便采集")

        if self.redis_enabled and not self.redis_url:
            problems.append("redis_enabled=True 但 redis_url 为空")

        if problems:
            raise ConfigError(
                "环境配置校验失败：" + "；".join(problems),
                details={"env": self.env, "problems": problems},
            )
