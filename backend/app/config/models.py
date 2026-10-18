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

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    trace_header: str = Field(
        default="X-Trace-Id",
        min_length=1,
        pattern=r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$",
        description="合法的 HTTP field-name；禁止空白、冒号与控制字符",
    )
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
            "额外的超时豁免路径（前缀匹配）；P1 ingest-events 自动随 api_prefix 豁免。"
            "其他 SSE / 长连接端点必须显式配置"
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
            # 向量化是 P3 的整条检索链路的入口（没有向量就没有检索），
            # 但它同样是**外部依赖**：不可用不该摘掉整个服务的流量，
            # 因此非 critical，由调用方按 INF_2007 决定重试（同 llm 的处理）。
            "embedding": HealthCheckSection(critical=False),
            "rerank": HealthCheckSection(critical=False),
            "disk": HealthCheckSection(critical=True),
        }
    )


class StorageSection(_Section):
    data_dir: str = "./var/data"
    min_free_mb: int = Field(default=512, ge=0)


class IngestSection(_Section):
    max_upload_mb: int = Field(default=64, ge=1, le=512)
    max_concurrent_jobs: int = Field(default=1, ge=1, le=4)
    ocr_enabled: bool = True
    sse_poll_s: float = Field(default=0.5, gt=0, le=10)
    sse_heartbeat_s: float = Field(default=10.0, gt=0, le=60)


class LLMSection(_Section):
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    timeout_s: float = Field(default=60.0, gt=0)
    # 是否需要真实发起一次探活请求。默认关闭：本地/CI 不应该依赖外网。
    probe_on_ready: bool = False


class EmbeddingSection(_Section):
    """向量化（BGE-M3，OpenAI 兼容 `/embeddings`）。决策见 ADR-0019。

    与 `LLMSection` 分开的四个字段（`dim` / `batch_size` / `max_retries`）都是
    "检索质量与成本"直接相关、而对话模型没有的参数，所以不并进 llm 段。
    """

    # 默认值是**本项目的选择**（硅基流动托管 BAAI/bge-m3，见 ADR-0019），
    # 不是"随便给个兜底"：embedding 服务没有事实标准（OpenAI 的 text-embedding-3
    # 与 BGE 的维度/口径都不同），给一个点不中的默认值等于每次都要人去查文档。
    # 实际生效值仍由 .env 覆盖（base_url / model / api_key 三项）。
    base_url: str = "https://api.siliconflow.cn/v1"
    model: str = "BAAI/bge-m3"
    # 维度是 **schema 契约**，不是运行期可调参数：
    #   chunk_embeddings.embedding = Vector(1024)（迁移 + ORM）
    #   app/embed/client.py 的 EMBEDDING_DIM
    # 三处是同一个数字，测试钉死（tests/test_embedding_client.py）。
    # 换模型若维度不同 → 必须新增迁移改列维度 + 全量重建向量，改这里没用。
    dim: int = Field(default=1024, gt=0)
    # 单次 HTTP 请求携带的文本条数。批量的意义是省掉 per-request 开销与 TLS 往返；
    # 上限受服务端 input 数组长度限制，32 是留有余量的取值（BGE-M3 单条已近 8k token）。
    batch_size: int = Field(default=32, ge=1)
    timeout_s: float = Field(default=60.0, gt=0)
    # 网络抖动的重试次数（仅对超时/5xx/429 生效；维度不符这类错误不重试，见 EmbeddingError）
    max_retries: int = Field(default=3, ge=0)
    # 语义同 llm.probe_on_ready：readiness 探针不该去打外部 API，真实探活用
    # `python scripts/dev.py embedding`
    probe_on_ready: bool = False


class RunsSection(_Section):
    """P4 编排内核（ADR-0034 D3，OQ5 已于 2026-10-12 拍板预登记）。

    lease 三参数是**结构性配置**（ADR-0004）：不进 dynamic_config 白名单，
    每次 run 创建时把生效值冻结进 execution_config；defaults 调整不改变已有
    run 的 lease 规则，参数新版本须重新通过 lease 与崩溃门。

    接管以 PG 中 lease 实际到期为准；疑似死亡（missed heartbeats）只用于告警，
    不能在疑似阈值抢占。
    """

    # lease 时长。60s 的取值理由：大于一次有费外调的最坏耗时（含供应商限流退避），
    # 小于"worker 假死却长期占位"的可容忍窗口。
    lease_ttl_s: int = Field(default=60, ge=5, le=3600)
    # 续租间隔。20s = TTL 的 1/3：连续两次 missed 后（40s）距到期还有 20s 余量。
    heartbeat_interval_s: float = Field(default=20.0, gt=0, le=600)
    # 仅告警用途：连续缺失这么多次 heartbeat 记疑似死亡，不触发接管。
    suspect_after_missed_heartbeats: int = Field(default=2, ge=1, le=10)
    # lease 扫描器轮询间隔：服务未领取/过期 run 的发现延迟下限。
    scanner_poll_s: float = Field(default=5.0, gt=0, le=300)
    # 单步骤有限重试次数上限（attempt 从 1 起）；L2/L3 高风险动作另行登记。
    max_attempts: int = Field(default=3, ge=1, le=10)
    # 持久假供应商（ADR-0027）回执目录：worker 被杀时供应商与数据库保持运行。
    fake_provider_dir: str = "./var/p4-fake-provider"
    # 是否随 API 进程内启动 worker（False 时由独立进程 python -m app.runs.worker 承担）。
    inline_worker: bool = False
    # 是否允许公开的 POST /runs 接受 `inject` 故障注入字段（force_new_send /
    # usage_missing / drop_response）。**默认 False**：注入仅供测试装置与崩溃矩阵
    # 驱动使用。注入本身走进程内侧信道（InjectionRegistry，不落库、不进 hash/动作
    # 身份、不进 digest）；此开关只决定"是否允许从 HTTP 请求体传入"。
    # 独立进程 worker 与崩溃矩阵驱动不经此开关（它们直接构造 InjectionRegistry）。
    allow_test_inject: bool = False
    # OQ9 能力/语料/环境 manifest；显式配置才注册真实检索动作，不进入动态白名单。
    retrieval_manifest_path: str | None = None
    # P4-B 仅供受控开发环境；两阶段验收完成前禁止生产启用。
    workflow_enabled: bool = False
    diligence_enabled: bool = False
    diligence_attribution_enabled: bool = False
    diligence_namespace: str = Field(default="local", min_length=1, max_length=200)
    # SSE 轮询与心跳间隔（与 P1 ingest 同构）。SSE 心跳不复用 lease 心跳间隔：
    # 后者是 lease 参数，改它必须重跑 lease/崩溃门，不应顺带改变 SSE 节奏。
    sse_poll_s: float = Field(default=1.0, gt=0, le=60)
    sse_heartbeat_s: float = Field(default=10.0, gt=0, le=300)

    @model_validator(mode="after")
    def _check_lease_beats_heartbeat(self) -> RunsSection:
        """heartbeat 必须在 lease 到期前至少成功一次。

        两个字段各自校验时 `heartbeat_interval_s=600, lease_ttl_s=5` 是**合法配置**，
        而 heartbeat 循环先 sleep 再发第一跳 —— 该配置下每个 run 的 lease 都会在
        第一次心跳前过期，被反复接管、fencing_token 持续递增、外调被重复触发。
        启动即 fail-fast，不留着到线上才暴露。
        """
        if self.heartbeat_interval_s * 2 >= self.lease_ttl_s:
            raise ValueError(
                "runs.heartbeat_interval_s 必须小于 lease_ttl_s 的一半："
                f"{self.heartbeat_interval_s} vs {self.lease_ttl_s}"
                "（否则第一次续租前 lease 已过期，run 会被反复接管）"
            )
        return self


class RerankSection(_Section):
    """重排（cross-encoder `/rerank`）。选型实测见 docs/reviews/2026-09-20-p3-reranker-ab.md。

    与 `EmbeddingSection` 分开的原因：两者是检索链路上**不同的模型角色**——
    向量化在摄取期把切片编码成向量（决定"候选集从哪来"），重排在检索期按查询给
    候选集重新打分（决定"候选集内谁排前面"）。故障域、计费、限流各自独立，
    配置合在一起会让"换重排模型"和"换向量模型"互相牵连。
    """

    # 默认值与 embedding 同供应商：硅基流动同时托管 embedding 与 rerank，
    # 实测（2026-09-20）同一个 key 两边都通 —— 少一套凭证就少一个失效点。
    base_url: str = "https://api.siliconflow.cn/v1"
    # Qwen3-Reranker-8B：A/B 实测两个真实案例均第一（nvda 第 1 / gs 第 3），
    # 4B 为性价比备选（第 1 / 第 7）。bge-reranker-v2-m3 与 0.6B 两案例均失败，不采用。
    model: str = "Qwen/Qwen3-Reranker-8B"
    timeout_s: float = Field(default=60.0, gt=0)
    # 网络抖动的重试次数（仅对超时/5xx/429 生效；条数不符这类契约错误不重试）
    max_retries: int = Field(default=3, ge=0)
    # 单次 rerank 的文档数上限。**超出即报错，不静默截断**：截断会静默丢掉候选
    # （包括答案片），症状是"重排后排名变差"而不是报错——正是本模块要防的那类失败。
    max_documents: int = Field(default=100, ge=1)
    # 语义同 llm/embedding 的 probe_on_ready：readiness 探针不打外部 API
    probe_on_ready: bool = False


class ConfigFile(BaseModel):
    """config.yaml 的根结构。"""

    model_config = ConfigDict(extra="forbid")

    app: AppSection = Field(default_factory=AppSection)
    logging: LoggingSection = Field(default_factory=LoggingSection)
    http: HttpSection = Field(default_factory=HttpSection)
    health: HealthSection = Field(default_factory=HealthSection)
    storage: StorageSection = Field(default_factory=StorageSection)
    ingest: IngestSection = Field(default_factory=IngestSection)
    runs: RunsSection = Field(default_factory=RunsSection)
    llm: LLMSection = Field(default_factory=LLMSection)
    embedding: EmbeddingSection = Field(default_factory=EmbeddingSection)
    rerank: RerankSection = Field(default_factory=RerankSection)
