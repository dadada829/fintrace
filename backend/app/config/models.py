"""config.yaml 的 schema（静态配置）。

分层约定（ARCHITECTURE.md / ROADMAP P0）：
  .env            → 密钥与部署相关（不入库、不进 Git）          由 EnvSettings 承载
  config.yaml     → 结构性与默认行为（可进 Git）                由本文件的 ConfigFile 承载
  dynamic_config  → 运行时可调项（白名单内，可审计）            由 ConfigManager 的 overrides 承载

为什么把 schema 写成 Pydantic 而不是直接读 dict：配置文件写错是最高频的
启动故障。用 Pydantic 校验可以在启动第一秒就报出"哪个字段、期望什么类型"，
而不是等到某个功能被触发时才 KeyError。

关于默认值：这里的默认值就是"没有 config.yaml 也能跑起来"的保证。
配置文件是覆盖，不是必需。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppSection(_Section):
    name: str = "FinTrace"
    api_prefix: str = "/api/v1"


class LoggingSection(_Section):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    format: Literal["json", "console"] = "json"


class HttpSection(_Section):
    cors_origins: list[str] = Field(default_factory=list)
    trace_header: str = "X-Trace-Id"
    access_log: bool = True
    # 健康检查会被探针高频调用，默认不进访问日志，否则会淹没业务日志。
    # 前缀匹配：/healthz 同时覆盖 /healthz/error-codes
    access_log_skip_paths: list[str] = Field(default_factory=lambda: ["/healthz", "/readyz"])
    # 单个请求的处理时长上限（秒）。<=0 表示不启用超时。
    # 没有它，慢请求会持续占用连接直到连接池耗尽，表现为"服务整体变慢"
    # 而不是某个请求失败 —— 排查成本很高（P4 接上模型长调用后尤其明显）。
    request_timeout_s: float = Field(default=300.0, gt=0)
    request_timeout_skip_paths: list[str] = Field(
        default_factory=list,
        description=(
            "超时豁免路径（前缀匹配）。**SSE / 长连接端点必须列在这里**，"
            "否则一条正常的长流会被超时中间件掐断"
        ),
    )


class HealthCheckSection(_Section):
    enabled: bool = True
    # critical=True 的检查失败会让 /readyz 返回 503（摘流量）；
    # critical=False 只降级为 degraded，服务仍可接流量
    critical: bool = True
    timeout_s: float | None = Field(default=None, gt=0)


class HealthSection(_Section):
    timeout_s: float = Field(default=3.0, gt=0)
    checks: dict[str, HealthCheckSection] = Field(
        default_factory=lambda: {
            "database": HealthCheckSection(critical=True),
            "redis": HealthCheckSection(critical=False),
            "llm": HealthCheckSection(critical=False),
            "disk": HealthCheckSection(critical=True),
        }
    )


class StorageSection(_Section):
    data_dir: str = "./var/data"
    min_free_mb: int = Field(default=512, ge=0)


class LLMSection(_Section):
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    timeout_s: float = Field(default=60.0, gt=0)
    # 是否需要真实发起一次探活请求。默认关闭：本地/CI 不应该依赖外网。
    probe_on_ready: bool = False


class ConfigFile(BaseModel):
    """config.yaml 的根结构。"""

    model_config = ConfigDict(extra="forbid")

    app: AppSection = Field(default_factory=AppSection)
    logging: LoggingSection = Field(default_factory=LoggingSection)
    http: HttpSection = Field(default_factory=HttpSection)
    health: HealthSection = Field(default_factory=HealthSection)
    storage: StorageSection = Field(default_factory=StorageSection)
    llm: LLMSection = Field(default_factory=LLMSection)
