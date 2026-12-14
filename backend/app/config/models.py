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

from decimal import Decimal
from typing import Literal
from uuid import UUID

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
    product_access_file: str | None = None
    product_access_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    product_models_enabled: bool = True
    product_rerank_price_per_million: Decimal | None = Field(default=None, ge=0)
    product_llm_input_price_per_million: Decimal | None = Field(default=None, ge=0)
    product_llm_output_price_per_million: Decimal | None = Field(default=None, ge=0)
    product_billing_reference: str | None = None
    product_max_questions: int = Field(default=6, ge=1)
    product_max_query_bytes: int = Field(default=4096, ge=1)
    auto_embed_enabled: bool = False
    # 独立索引执行器始终使用无隐式重试的客户端。未登记上界时暂停，绝不外联。
    indexing_request_cap: Decimal = Field(default=Decimal("0"), ge=0)
    indexing_document_budget: Decimal = Field(default=Decimal("0"), ge=0)
    indexing_total_budget: Decimal = Field(default=Decimal("0"), ge=0)
    indexing_price_per_million: Decimal | None = Field(default=None, ge=0)
    indexing_billing_reference: str | None = None
    indexing_max_input_bytes: int = Field(default=8192, ge=1)
    indexing_provider_token_limit: int = Field(default=8192, ge=1)
    indexing_max_chunks: int = Field(default=50000, ge=1)
    indexing_max_attempts: int = Field(default=1, ge=1, le=10)
    indexing_poll_s: float = Field(default=2, gt=0, le=60)
    # 独立实例完成迁移后显式启用；不因部署新代码写入冻结验收实例。
    auto_facts_enabled: bool = False
    issuer_catalog_file: str | None = None
    issuer_catalog_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    official_reference_manifest_file: str | None = None
    official_reference_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    max_upload_mb: int = Field(default=64, ge=1, le=512)
    max_concurrent_jobs: int = Field(default=1, ge=1, le=4)
    ocr_enabled: bool = True
    sse_poll_s: float = Field(default=0.5, gt=0, le=10)
    sse_heartbeat_s: float = Field(default=10.0, gt=0, le=60)

    @model_validator(mode="after")
    def issuer_catalog_binding(self) -> IngestSection:
        if bool(self.product_access_file) != bool(self.product_access_sha256):
            raise ValueError("上传产品访问清单路径及摘要必须同时配置")
        if bool(self.issuer_catalog_file) != bool(self.issuer_catalog_sha256):
            raise ValueError("本地主体名录路径及摘要必须同时配置")
        if bool(self.official_reference_manifest_file) != bool(
            self.official_reference_manifest_sha256
        ):
            raise ValueError("本地官方参考清单路径及摘要必须同时配置")
        return self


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


class ReportExportSection(_Section):
    """真实报告能力的显式部署清单；没有清单时保留旧假服务行为。"""

    deployment_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    storage_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    database_file: str = Field(min_length=1)
    max_storage_bytes: int = Field(strict=True, gt=0, le=1_099_511_627_776)
    max_receipt_rows: int = Field(strict=True, gt=0, le=10_000_000)
    call_timeout_s: float = Field(strict=True, gt=0, le=300)


class GovernanceSection(_Section):
    """P6 工具治理（ADR-0057）。默认关闭：生产接入必须逐工具另行验收。

    所有值都是结构性配置，不进 dynamic_config 白名单：改审批/许可期限或
    MCP 命令必须重新通过治理验收，而不是在运行期静默放宽。
    """

    enabled: bool = False
    report_export: ReportExportSection | None = None
    # 治理请求去重命名空间；与客户端 create_request_id 一起构成唯一键。
    namespace: str = Field(default="local", min_length=1, max_length=200)
    # 服务端冻结的工具/风险政策版本；工具定义变化必须提升版本并新建请求。
    policy_version: str = Field(default="p6-gateway-v1", min_length=1, max_length=100)
    audit_chain_id: str = Field(default="governance", min_length=1, max_length=100)
    # 默认为本地 stdio 假服务；真实报告清单改用专用受管命令，不开放动态安装。
    mcp_enabled: bool = True
    mcp_command: list[str] = Field(
        default_factory=lambda: ["python", "-m", "app.mcp.fake_server"],
        min_length=1,
        max_length=16,
    )
    mcp_cwd: str | None = None
    mcp_handshake_timeout_s: float = Field(default=10.0, gt=0, le=120)
    mcp_call_timeout_s: float = Field(default=15.0, gt=0, le=300)
    # 传输字节上限必须在 JSON 解析/整体缓冲前执行；StreamReader 的 limit 用同一值。
    mcp_max_message_bytes: int = Field(default=1_048_576, ge=4096, le=16_777_216)
    mcp_max_tools: int = Field(default=64, ge=1, le=512)
    mcp_max_pages: int = Field(default=8, ge=1, le=64)
    mcp_stderr_limit_bytes: int = Field(default=65_536, ge=1024, le=1_048_576)
    # 审批与许可期限；严格到期即不再接受批准/续批/新发送（以 PG 时间为准）。
    approval_ttl_s: int = Field(default=900, ge=30, le=86_400)
    approval_max_ttl_s: int = Field(default=3_600, ge=30, le=604_800)
    grant_ttl_s: int = Field(default=300, ge=10, le=86_400)
    call_deadline_s: int = Field(default=1_800, ge=60, le=604_800)
    approval_max_pending: int = Field(default=100, ge=1, le=10_000)
    approval_max_renewals: int = Field(default=3, ge=0, le=20)
    max_request_bytes: int = Field(default=262_144, ge=1024, le=4_194_304)
    # 独立锚点目录；应用只读，签名私钥只允许锚定进程访问。
    audit_anchor_dir: str = "./var/p6-anchor"
    # 隔离部署使用公开目录之外的私有路径；None 仅兼容旧的单身份本地配置。
    audit_private_key_file: str | None = Field(default=None, min_length=1)
    audit_public_key_file: str | None = None
    audit_anchor_interval_s: float = Field(default=60.0, gt=0, le=3600)
    audit_verify_max_events: int = Field(default=10_000, ge=1, le=100_000)
    # 独立有界过期扫描器；不依赖页面/SSE/worker 正在持有 lease。
    expiry_scan_enabled: bool = True
    expiry_scan_poll_s: float = Field(default=5.0, gt=0, le=300)
    # 最小本地审批页；关闭时治理 API 仍可用，但不能把“无页面”当作完整人工闭环。
    page_enabled: bool = True

    @model_validator(mode="after")
    def _check_windows(self) -> GovernanceSection:
        if self.report_export is not None:
            if not self.enabled or not self.mcp_enabled:
                raise ValueError("真实报告清单要求显式启用治理和 MCP")
            if self.mcp_command != ["python", "-m", "app.mcp.fake_server"]:
                raise ValueError("真实报告使用受管执行端，不能覆盖 MCP 命令")
        if self.approval_ttl_s > self.approval_max_ttl_s:
            raise ValueError("governance.approval_ttl_s 不能大于 approval_max_ttl_s")
        if self.grant_ttl_s > self.call_deadline_s:
            raise ValueError("governance.grant_ttl_s 不能大于 call_deadline_s")
        if self.mcp_enabled and any(not part for part in self.mcp_command):
            raise ValueError("governance.mcp_command 不能包含空参数")
        return self


class AcquisitionSection(_Section):
    """ADR-0072 固定来源装配；部署清单和目录均由部署方冻结。"""

    enabled: bool = False
    source_manifest_file: str | None = None
    source_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    issuer_directory_file: str | None = None
    issuer_directory_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _required_files(self) -> AcquisitionSection:
        if self.enabled and not all(
            (
                self.source_manifest_file,
                self.source_manifest_sha256,
                self.issuer_directory_file,
                self.issuer_directory_sha256,
            )
        ):
            raise ValueError("启用 acquisition 需要来源部署清单、主体目录及各自摘要")
        return self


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
    annual_question_enabled: bool = False
    diligence_enabled: bool = False
    diligence_attribution_enabled: bool = False
    diligence_namespace: str = Field(default="local", min_length=1, max_length=200)
    # P7 上下文审计：只记录发送前的完整请求摘要，不改变请求体；默认关闭。
    # 开启后每个归因步骤在发送前写一份不可变审计，审计写失败则不发送。
    context_audit_enabled: bool = False
    context_audit_policy_version: str = Field(default="p7-context-v1", min_length=1, max_length=100)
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


class RetrievalSection(_Section):
    """静态校准产物；修改路径或摘要后重启，由应用独立加载。"""

    calibration_file: str | None = None
    calibration_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def check_calibration_pair(self) -> RetrievalSection:
        if (self.calibration_file is None) != (self.calibration_sha256 is None):
            raise ValueError("retrieval.calibration_file 与 calibration_sha256 必须同时配置")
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


class P7Section(_Section):
    """P7 读取面开关；默认关闭，关闭时保持 P4/P6 既有端点行为。"""

    enabled: bool = False
    upload_input_policy_file: str | None = None
    upload_input_policy_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def upload_policy_pair(self) -> P7Section:
        if bool(self.upload_input_policy_file) != bool(self.upload_input_policy_sha256):
            raise ValueError("上传尽调政策文件和摘要须同时登记")
        return self


class PreparationSection(_Section):
    """ADR0074 preparation stages; external work is separately gated."""

    enabled: bool = False
    catalog_file: str | None = None
    catalog_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    timeout_s: int = Field(default=3600, ge=60, le=86400)
    retry_interval_s: float = Field(default=5, ge=1, le=60)
    automatic_acquisition_enabled: bool = False
    automatic_fact_production_enabled: bool = False
    handoff_manifest_file: str | None = None
    handoff_public_key_b64: str | None = None

    @model_validator(mode="after")
    def catalog_pair(self) -> PreparationSection:
        if (self.catalog_file is None) != (self.catalog_sha256 is None):
            raise ValueError("准备目录文件与摘要须同时登记")
        if self.enabled and self.catalog_file is None:
            raise ValueError("准备功能需要真实材料目录")
        if (self.handoff_manifest_file is None) != (self.handoff_public_key_b64 is None):
            raise ValueError("只读交接清单与签名公钥须同时登记")
        if self.handoff_public_key_b64 is not None:
            try:
                import base64

                key = base64.b64decode(self.handoff_public_key_b64, validate=True)
            except (ValueError, TypeError) as exc:
                raise ValueError("交接公钥必须是 Base64 编码的 Ed25519 公钥") from exc
            if len(key) != 32:
                raise ValueError("交接 Ed25519 公钥必须为 32 字节")
        if self.automatic_fact_production_enabled and self.handoff_manifest_file is None:
            raise ValueError("自动事实补产需要登记受信任的只读交接清单和公钥")
        return self


class ConversationsSection(_Section):
    enabled: bool = True
    memory_v2_enabled: bool = False
    memory_v2_model_parsing_enabled: bool = False
    retention_days: int | None = Field(default=None, ge=1, le=3650)
    max_sessions: int = Field(default=100, ge=1, le=10000)
    max_turns_per_session: int = Field(default=100, ge=1, le=10000)
    max_snapshot_bytes: int = Field(default=512 * 1024, ge=1024, le=2097152)

    @model_validator(mode="after")
    def _check_memory_switches(self) -> ConversationsSection:
        if self.memory_v2_model_parsing_enabled and not self.memory_v2_enabled:
            raise ValueError("memory_v2_model_parsing_enabled 需要 memory_v2_enabled")
        if self.memory_v2_enabled and not self.enabled:
            raise ValueError("memory_v2_enabled 需要会话功能已启用")
        return self


class AnswerPresentationSection(_Section):
    """ADR-0073 确定性回答展示。"""

    enabled: bool = True
    v2_enabled: bool = False


class AnswerR06Policy(_Section):
    """Explicit deployment policy for the deterministic R06 question template."""

    revenue_metric: Literal["total_revenue", "net_sales", "total_operating_revenue"]
    max_period_day_difference: int = Field(ge=0, strict=True)
    divergence_threshold: Decimal = Field(ge=0, allow_inf_nan=False)


class AShareReport(_Section):
    """Server-reviewed Chinese annual PDF for the A_SHARE_V1 experiment."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    doc_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_version: int = Field(ge=1)
    parser_version: str = Field(min_length=1)
    locator_version: str = Field(min_length=1)
    entity_id: UUID
    exchange_namespace: Literal["cn-sse", "cn-szse", "cn-bse"]
    ticker: str = Field(pattern=r"^[0-9]{6}$")
    fiscal_year: int = Field(ge=1990, le=2099)
    official_report_ref: str = Field(min_length=1)
    nonfinancial_industry_ref: str = Field(min_length=1)
    issuer_name: str | None = Field(default=None, min_length=1, max_length=256)


class AShareProfile(_Section):
    """Opt-in manifest of reviewed reports and signed-off capabilities."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    policy_version: str = Field(min_length=1)
    reports: tuple[AShareReport, ...] = Field(min_length=1)
    metric_codes: frozenset[str] = Field(min_length=1)
    annual_yoy_same_report_enabled: bool = False
    annual_trend_enabled: bool = False
    hybrid_intent_enabled: bool = False
    adaptive_retrieval_enabled: bool = False
    native_statement_audit_enabled: bool = False
    native_statement_fallback_enabled: bool = False
    lexical_rewrite_enabled: bool = False
    requirement_coverage_enabled: bool = False
    gap_retrieval_enabled: bool = False
    stage_context_enabled: bool = False

    @model_validator(mode="after")
    def check_manifest(self) -> AShareProfile:
        if self.gap_retrieval_enabled and not self.requirement_coverage_enabled:
            raise ValueError("A_SHARE_V1 同报告补证需要启用需求级覆盖")
        if self.stage_context_enabled and not self.requirement_coverage_enabled:
            raise ValueError("A_SHARE_V1 阶段上下文需要启用需求级覆盖")
        if len({report.doc_id for report in self.reports}) != len(self.reports):
            raise ValueError("A_SHARE_V1 审核清单中文档身份重复")
        from app.facts.metric_dict import A_SHARE_BASE_METRICS, by_code

        core = A_SHARE_BASE_METRICS | {
            "debt_to_assets",
            "gross_margin",
            "operating_margin",
            "net_margin",
            "roe",
            "roa",
            "current_ratio",
            "debt_to_equity",
        }
        if not self.metric_codes <= core or any(
            by_code(code) is None for code in self.metric_codes
        ):
            raise ValueError("A_SHARE_V1 清单超出核心指标范围")
        return self


class AnswerSynthesisSection(_Section):
    """文本与联合分析独立开关；费用政策绑定实际模型和端点。"""

    enabled: bool = True
    text_evidence_enabled: bool = True
    composite_enabled: bool = True
    m3a_plan_receipt_enabled: bool = False
    rag_requirement_diagnostics_enabled: bool = False
    a_share_profile: AShareProfile | None = None
    r06_policy: AnswerR06Policy | None = None
    max_output_tokens: Literal[1024] = 1024
    max_generation_calls: Literal[1] = 1
    max_verification_calls: Literal[1] = 1
    request_budget_cny: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    model: str | None = Field(default=None, min_length=1)
    provider: str | None = Field(default=None, min_length=1)
    billing_reference: str | None = Field(default=None, min_length=1)
    max_claims: int = Field(default=6, ge=1, le=8)
    max_claim_chars: int = Field(default=600, ge=1, le=800)

    @model_validator(mode="after")
    def check_model_registration(self) -> AnswerSynthesisSection:
        registration = (self.model, self.provider, self.billing_reference)
        if any(registration) and not all(registration):
            raise ValueError("answer_synthesis 的模型、端点和费用政策必须同时登记")
        return self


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
    governance: GovernanceSection = Field(default_factory=GovernanceSection)
    acquisition: AcquisitionSection = Field(default_factory=AcquisitionSection)
    p7: P7Section = Field(default_factory=P7Section)
    preparation: PreparationSection = Field(default_factory=PreparationSection)
    conversations: ConversationsSection = Field(default_factory=ConversationsSection)
    llm: LLMSection = Field(default_factory=LLMSection)
    embedding: EmbeddingSection = Field(default_factory=EmbeddingSection)
    rerank: RerankSection = Field(default_factory=RerankSection)
    retrieval: RetrievalSection = Field(default_factory=RetrievalSection)
    answer_presentation: AnswerPresentationSection = Field(
        default_factory=AnswerPresentationSection
    )
    answer_synthesis: AnswerSynthesisSection = Field(default_factory=AnswerSynthesisSection)

    @model_validator(mode="after")
    def _p7_requires_governance(self) -> ConfigFile:
        if self.preparation.enabled and not (
            self.p7.enabled
            and self.ingest.product_access_file
            and self.ingest.product_access_sha256
        ):
            raise ValueError("准备功能需要 P7 和显式产品身份映射")
        if self.preparation.automatic_acquisition_enabled and not self.acquisition.enabled:
            raise ValueError("准备自动获取需要 ADR-0072 获取运行时已启用")
        if (
            self.preparation.automatic_acquisition_enabled
            or self.preparation.automatic_fact_production_enabled
        ) and not self.preparation.enabled:
            raise ValueError("准备子阶段开关需要准备功能已启用")
        if (
            self.preparation.automatic_fact_production_enabled
            and not self.ingest.auto_facts_enabled
        ):
            raise ValueError("准备自动事实补产需要既有事实生产运行时已启用")
        if self.p7.enabled and not self.governance.enabled:
            raise ValueError("p7.enabled 需要 governance.enabled：P7 不建立第二套身份")
        if self.acquisition.enabled and not (
            self.ingest.product_access_file and self.ingest.product_access_sha256
        ):
            raise ValueError("acquisition.enabled 需要产品访问清单及摘要")
        if self.runs.annual_question_enabled and not (
            self.answer_synthesis.a_share_profile is not None
            and self.ingest.product_access_file
            and self.ingest.product_access_sha256
        ):
            raise ValueError("runs.annual_question_enabled 需要 A 股审核清单和产品访问清单")
        if self.conversations.memory_v2_enabled and not (
            self.ingest.product_access_file and self.ingest.product_access_sha256
        ):
            raise ValueError("会话记忆 V2 需要产品访问清单及摘要")
        return self
