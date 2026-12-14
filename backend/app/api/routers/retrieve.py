"""`POST /retrieve`：P3 证据检索端点（步骤 8，ADR-0029 §1~§6）。

编排顺序（结构化优先，方案 §二十二）：

```text
参数校验（allowed_doc_ids 必填非空）
   │  显式文档必须解析到真实 documents 行（否则参数错误，不放宽范围）
   ▼
Query Analysis（确定性规则；LLM 不参与路由）
   ▼
结构化探针 run_structured（FACT_QUERY / COMPUTE / DIAGNOSTIC）
   │
   ├─ FACTS / CALCULATION ──▶ 只水合 Facts/Calc 输入（概率通道按设计不调用）
   │
   └─ TABLE_FALLBACK / TEXT_RETRIEVAL / COMPOSITE ──▶ 四路 fan-out
              │                                   （每路独立会话，单路故障隔离）
              ▼
          RRF Top-100 → 同次 Rerank Top-10（子预算；不可用降级）
              ▼
          Hydration（批量装载 + 回原文 + scope/hash 复核）
              ▼
          evaluate()：requirements → 四态充分性 × 三态健康 → EvidenceBundle
              ▼
          12 格出口：SUCCESS → HTTP 200 / OK；FAILURE_ONLY → 受控失败信封
```

失败出口（ADR-0029 §6）：参数/范围错误 → `SYS_1001` / 422；embedding 模型
契约不兼容 → `EMBEDDING_ERROR` / 502（不可重试，不靠词法回退伪装兼容）；
全部必需通道不可用 → `DB_UNAVAILABLE` / 503（含词法失败）或
`EMBEDDING_UNAVAILABLE` / 503（仅向量失败）。`insufficient / conflicting /
ambiguous` 都是合法 200 结果。12 格判定与 guard 口径出现未预期组合 →
`SYS_1000`（内部不变量：代码缺陷，重试修不好，别报成 DB 故障）。
子预算耗尽（探针/embedding/rerank）→ `SYS_1010` / 504。
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable, Collection, Mapping
from contextlib import suppress
from dataclasses import dataclass, field, replace
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import __version__
from app.api.envelope import make_router
from app.api.schemas.retrieve import (
    EvidenceBundleModel,
    RetrieveRequest,
    bundle_to_model,
)
from app.config.models import AShareProfile, AShareReport
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.errors import (
    DatabaseUnavailableError,
    EmbeddingError,
    EmbeddingUnavailableError,
    InternalInvariantError,
    ValidationError,
)
from app.facts.metric_dict import by_code
from app.facts.official_reference import OfficialReferenceManifest
from app.observability.logging import get_logger
from app.rag.a_share_statement import (
    NOMINATION_TITLES,
    TABLE_LEXICAL_POLICY,
    TABLE_LEXICAL_REWRITE_POLICY,
    StatementWindow,
    read_statement_windows,
)
from app.rag.a_share_statement import TITLES as REBIND_TITLES
from app.rag.annual_trend import read_annual_trend_facts
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY, corpus_digest, runtime_config
from app.rag.disclosure_recall import DISCLOSURE_RRF_TOP_N, disclosure_metric
from app.rag.esef_conflicts import find_esef_conflicts
from app.rag.evaluation import (
    CalibrationRegistry,
    CombinationOutcome,
    EvaluationInput,
    EvidenceBundle,
    bundle_exit,
    evaluate,
    evaluate_annual_trend,
)
from app.rag.fanout import (
    DEFAULT_LIMITS,
    ChannelRun,
    FanoutResult,
    run_four_channels,
    run_table_lexical,
)
from app.rag.hydration import (
    HydrationContext,
    OriginalSourceLoader,
    RankingHydration,
    StructuredHydration,
    attach_original_pdf_context,
    hydrate_ranking_chain,
    hydrate_structured_facts,
    load_hydration_snapshot,
)
from app.rag.lexical import NARRATIVE_LEXICAL, TABLE_LEXICAL
from app.rag.models import (
    Intent,
    ParsedQuery,
    ProbeReason,
    RouteChannel,
    StructuredOutcome,
)
from app.rag.native_statement_probe import observe_native_statement
from app.rag.original_pdf import OriginalPdfPageCache
from app.rag.query_analysis import (
    ExplicitConstraints,
    a_share_lexical_query,
    analyze,
    lexical_query,
    retrieval_query,
)
from app.rag.report_cutoff import resolve_report_cutoff
from app.rag.rerank_stage import (
    RankingChain,
    RerankStageResult,
    build_ranking_chain,
    run_rerank_stage,
)
from app.rag.rrf import DISCLOSURE_NARRATIVE, RrfResult, fuse_channels
from app.rag.source_eligibility import filter_uncitable_intros
from app.rag.statement_recheck import recheck_statement_rows
from app.rag.structured import run_structured

router = make_router(tags=["retrieve"])
_logger = get_logger("fintrace.retrieve")

#: rerank 子预算占请求总预算的比例（ADR-0013：预留 hydration/序列化时间，
#: 预算不足时跳过可选模型并显式降级，不等总超时才失去全部已有证据）。
RERANK_BUDGET_FRACTION = 0.5

#: 查询 embedding 子预算占请求总预算的比例（F-08：模型卡住不淹没词法路
#: 与回查预算——到期只降级向量两路，词法结果照常交付）。
EMBEDDING_BUDGET_FRACTION = 0.5

#: 结构化探针子预算占请求总预算的比例。探针是**顺序多次事实查询**（直查 /
#: 两期比较 / 公式全量输入），不切预算时前几条慢 SQL 就能吃掉整条请求的时间，
#: 后面的四路检索、rerank 与 hydration 一点不剩（ADR-0013）。
PROBE_BUDGET_FRACTION = 0.25

#: 探针结果 → 是否需要四路概率检索（其余路由只走确定性证据）。
_RETRIEVAL_ROUTES = frozenset(
    {
        RouteChannel.TABLE_FALLBACK,
        RouteChannel.TEXT_RETRIEVAL,
        RouteChannel.COMPOSITE,
    }
)


@dataclass(frozen=True, slots=True)
class RetrievalDeps:
    """端点依赖（从 app.state 取；测试可整体注入假件）。"""

    session_factory: async_sessionmaker[AsyncSession]
    rerank: Any | None  # app.rerank.client.RerankClient（duck-typed）
    embedding: Any | None  # app.embed.client.EmbeddingClient（duck-typed）
    original_source: OriginalSourceLoader | None = None
    calibrations: CalibrationRegistry | None = None
    calibration_config: Mapping[str, object] = field(default_factory=dict)
    official_references: OfficialReferenceManifest | None = None
    authorize_read: Callable[[AsyncSession], Awaitable[None]] | None = None
    a_share_adaptive: bool = False
    a_share_rewrite: bool = False
    native_statement_audit_report: AShareReport | None = None
    native_statement_fallback: bool = False
    observe_ranking: (
        Callable[[RankingChain | None, dict[str, ChannelRun], RankingHydration | None], None] | None
    ) = None


def a_share_retrieval_deps(
    deps: RetrievalDeps,
    profile: AShareProfile,
    selected_docs: Collection[uuid.UUID],
    authorize_read: Callable[[AsyncSession], Awaitable[None]],
) -> RetrievalDeps:
    report = None
    if len(selected_docs) == 1 and (
        profile.native_statement_audit_enabled or profile.native_statement_fallback_enabled
    ):
        (doc_id,) = selected_docs
        report = next((item for item in profile.reports if item.doc_id == doc_id), None)
    return replace(
        deps,
        authorize_read=authorize_read,
        a_share_adaptive=profile.adaptive_retrieval_enabled,
        a_share_rewrite=profile.lexical_rewrite_enabled,
        native_statement_audit_report=report,
        native_statement_fallback=profile.native_statement_fallback_enabled,
    )


async def load_original_source(
    sessions: async_sessionmaker[AsyncSession], doc_id: uuid.UUID, file_hash: str
) -> bytes | None:
    # 与本次已解析 documents 身份精确连接；不按文件名或任意路径回读。
    async with sessions() as session:
        return await session.scalar(
            select(IngestJob.source_data)
            .where(
                IngestJob.doc_id == doc_id,
                IngestJob.file_hash == file_hash,
                IngestJob.status == JobStatus.SUCCEEDED,
                IngestJob.source_data.is_not(None),
            )
            .order_by(IngestJob.finished_at.desc(), IngestJob.job_id)
            .limit(1)
        )


def _deps(request: Request) -> RetrievalDeps:
    resources = getattr(request.app.state, "resources", None)
    engine = getattr(resources, "engine", None) if resources is not None else None
    if engine is None:
        # 用 INF_2001（DB_UNAVAILABLE）而不是 SYS_1001：`SYS_1001` 的语义是
        # "调用方改输入就能好"，而这里是后端没连上库，调用方改什么请求都没用，
        # 该做的是按 INF_2xxx 的约定稍后重试（见 errors/codes.py 的分段表）。
        raise DatabaseUnavailableError(
            "检索数据库尚未就绪（应用未初始化数据库引擎）",
            details={"hint": "检查 FINTRACE_DATABASE_URL 与 /readyz 的 database 检查"},
        )
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def original_source(doc_id: uuid.UUID, file_hash: str) -> bytes | None:
        return await load_original_source(sessions, doc_id, file_hash)

    calibrations = getattr(request.app.state, "calibrations", None)
    return RetrievalDeps(
        session_factory=sessions,
        rerank=getattr(resources, "rerank", None),
        embedding=getattr(resources, "embedding", None),
        original_source=original_source,
        calibrations=calibrations,
        official_references=getattr(request.app.state, "official_references", None),
        calibration_config=(
            runtime_config(request.app.state.config)
            if calibrations is not None and calibrations.all()
            else {}
        ),
    )


def _request_budget_s(request: Request) -> float:
    """请求总预算（与超时中间件同一配置口径，ADR-0013）。"""
    manager = getattr(request.app.state, "config", None)
    http = getattr(getattr(manager, "file", None), "http", None)
    return float(getattr(http, "request_timeout_s", 30.0))


def _parse(body: RetrieveRequest) -> ParsedQuery:
    """请求 → ParsedQuery（确定性规则；显式约束压过规则解析）。

    `allowed_doc_ids` 空集合/缺失由 pydantic（min_length=1）先行拦截；
    `QueryConstraints.__post_init__` 的第二道拒绝转成参数错误信封。
    """
    explicit = ExplicitConstraints(
        allowed_doc_ids=body.allowed_doc_ids,
        entity_id=body.entity_id,
        entity_name=body.entity_name,
        scope=body.scope,
        metric_code=body.metric_code,
        period_end=body.period_end,
        period_start=body.period_start,
        period_type=body.period_type,
        currency=body.currency,
    )
    try:
        return analyze(body.query, explicit=explicit)
    except ValueError as exc:
        raise ValidationError(f"检索约束解析失败：{exc}") from exc


async def _missing_documents(
    session: AsyncSession, allowed: Collection[uuid.UUID]
) -> tuple[uuid.UUID, ...]:
    """允许文档集中解析不到真实 documents 行的部分（参数错误，不放宽范围）。"""
    rows = (
        await session.execute(select(Document.doc_id).where(Document.doc_id.in_(list(allowed))))
    ).scalars()
    found = set(rows)
    return tuple(sorted(set(allowed) - found, key=str))


async def _run_structured_probe(
    session_factory: async_sessionmaker[AsyncSession],
    parsed: ParsedQuery,
    *,
    deadline: float,
) -> StructuredOutcome:
    """结构化探针（带子预算：预算尽则显式超时，不静默产出 insufficient）。"""
    remaining = deadline - time.monotonic()
    probe_deadline = time.monotonic() + max(remaining, 0.0) * PROBE_BUDGET_FRACTION
    async with session_factory() as session:
        return await run_structured(session, parsed, deadline_monotonic=probe_deadline)


@dataclass(frozen=True, slots=True)
class _RetrievalOutcome:
    """概率检索链路的产物（None 成员 = 该次请求未启用概率通道）。"""

    fanout: FanoutResult | None = None
    rrf: RrfResult | None = None
    rerank: RerankStageResult | None = None
    ranking_hydration: RankingHydration | None = None


async def _run_retrieval_chain(
    deps: RetrievalDeps,
    parsed: ParsedQuery,
    *,
    deadline: float,
    parser_version: str,
    route: RouteChannel,
) -> _RetrievalOutcome:
    """四路 fan-out → RRF → 同次 Rerank → Hydration（ADR-0029 §4）。"""
    query = retrieval_query(parsed)
    allowed = parsed.constraints.allowed_doc_ids
    embed_fn = None
    model: str | None = None
    embedding = deps.embedding
    if embedding is not None and getattr(embedding, "configured", False):
        embed_fn = embedding.embed_query
        model = str(embedding.model)

    statement_metric = None
    if (
        route is RouteChannel.TABLE_FALLBACK
        and parsed.intent is Intent.FACT_QUERY
        and len(allowed) == 1
        and parsed.constraints.metric_code
    ):
        metric = by_code(parsed.constraints.metric_code)
        if metric is not None and not metric.is_computed:
            statement_metric = metric
    table_only = deps.a_share_adaptive and route is RouteChannel.TABLE_FALLBACK
    rewrite = deps.a_share_rewrite and (table_only or parsed.intent is Intent.TEXT_EVIDENCE)
    lexical = (
        a_share_lexical_query(parsed, table_only=table_only) if rewrite else lexical_query(parsed)
    )
    if table_only:
        if statement_metric is None:
            # No safe statement lookup outside the registered direct-amount shape.
            return _RetrievalOutcome()
        windows: tuple[StatementWindow, ...] = ()
        source = deps.original_source
        if source is not None and statement_metric.statement in NOMINATION_TITLES:
            (doc_id,) = allowed
            async with deps.session_factory() as session:
                file_hash = await session.scalar(
                    select(Document.file_hash).where(Document.doc_id == doc_id)
                )
            if file_hash and (raw := await source(doc_id, file_hash)) is not None:
                # An unreadable original still reaches the normal integrity guard.
                with suppress(ValueError, RuntimeError):
                    windows = read_statement_windows(
                        raw, source_sha256=file_hash, kind=statement_metric.statement
                    )
                if windows:

                    async def same_source(doc: uuid.UUID, digest: str) -> bytes | None:
                        return raw if (doc, digest) == (doc_id, file_hash) else None

                    deps = replace(deps, original_source=same_source)
        fanout = await run_table_lexical(
            deps.session_factory,
            query=lexical,
            allowed_doc_ids=allowed,
            metric=statement_metric,
            native_statement_windows=windows,
        )
        _guard_channel_failures(fanout)
        rrf = fuse_channels(fanout.ok_channels())
        chain = build_ranking_chain(
            rrf,
            query=query,
            rerank_items=None,
            reason_code="table_lexical_by_policy",
        )
        chain = replace(
            chain,
            config_ref={
                **chain.config_ref,
                "retrieval_policy": (
                    TABLE_LEXICAL_REWRITE_POLICY if rewrite else TABLE_LEXICAL_POLICY
                ),
            },
        )
        ranked = await _hydrate_ranking(
            deps,
            parsed,
            chain,
            parser_version,
            a_share_table_proof=True,
        )
        return _RetrievalOutcome(
            fanout=fanout,
            rrf=rrf,
            ranking_hydration=ranked,
            rerank=RerankStageResult(chain, True, 0, 0, None),
        )

    # embedding 子预算（F-08）：与 rerank 同一切分口径，约束共享查询嵌入，
    # 到期只降级向量两路——健康的词法路必须已经在跑。
    now = time.monotonic()
    embed_deadline = now + max(deadline - now, 0.0) * EMBEDDING_BUDGET_FRACTION

    attribution_metric = (
        disclosure_metric(parsed)
        if deps.calibration_config.get("coverage_policy") == COMPOSITE_COVERAGE_POLICY
        else None
    )
    fanout = await run_four_channels(
        deps.session_factory,
        query=query,
        lexical_query=lexical,
        query_vector=None,
        model=model,
        allowed_doc_ids=allowed,
        limits=DEFAULT_LIMITS,
        embed=embed_fn,
        deadline_monotonic=embed_deadline,
        table_statement_metric=statement_metric,
        disclosure_metric_code=attribution_metric,
        original_source=deps.original_source,
    )
    _guard_channel_failures(fanout)

    async with deps.session_factory() as session:
        fanout = await filter_uncitable_intros(session, fanout, allowed)

    channels = fanout.ok_channels()
    rrf = (
        fuse_channels(channels, top_n=DISCLOSURE_RRF_TOP_N)
        if attribution_metric is not None
        else fuse_channels(channels)
    )
    rerank = await _run_rerank(deps, rrf, query, deadline=deadline)
    chain = rerank.chain
    if rewrite:
        chain = replace(
            chain, config_ref={**chain.config_ref, "retrieval_policy": "a-share-hybrid-rewrite-v1"}
        )
        rerank = replace(rerank, chain=chain)

    period = parsed.constraints.period
    include_fiscal_notes = (
        statement_metric is not None
        and deps.original_source is not None
        and period is not None
        and period.has_annual_week_length
    )
    ranking_hydration = await _hydrate_ranking(
        deps, parsed, chain, parser_version, include_fiscal_notes=include_fiscal_notes
    )
    return _RetrievalOutcome(
        fanout=fanout, rrf=rrf, rerank=rerank, ranking_hydration=ranking_hydration
    )


def _guard_channel_failures(fanout: FanoutResult) -> None:
    """通道级受控失败（ADR-0029 §6）：两种必须显式失败的形态。

    1. embedding 模型/维度与索引契约不兼容 → 502 不可重试**且不靠词法
       回退伪装兼容**（哪怕其余路有合法证据）；
    2. 实际跑了的通道全部失败（无合法替代）→ 503：含词法失败按 DB
       不可用，仅向量失败按 embedding 不可用。
    """
    mismatch = [
        run
        for run in fanout.runs
        if run.status == "failed" and run.reason_code == "embedding_model_mismatch"
    ]
    if mismatch:
        raise EmbeddingError(
            "embedding 模型与所绑定索引契约不兼容（缺模型/维度不符）："
            "不回退到其他模型或词法通道伪装兼容",
            details={
                "channels": [{"channel": run.channel, "error": run.error} for run in mismatch]
            },
        )
    ran = [
        run
        for run in fanout.runs
        if run.status != "skipped" and run.channel != DISCLOSURE_NARRATIVE
    ]
    if ran and all(run.status == "failed" for run in ran):
        details = {
            "channels": [
                {"channel": run.channel, "reason_code": run.reason_code, "error": run.error}
                for run in ran
            ]
        }
        if any(run.channel in (NARRATIVE_LEXICAL, TABLE_LEXICAL) for run in ran):
            raise DatabaseUnavailableError("全部检索通道不可用（含词法通道）", details=details)
        raise EmbeddingUnavailableError("向量检索通道不可用且无合法替代", details=details)


async def _run_rerank(
    deps: RetrievalDeps, rrf: RrfResult, query: str, *, deadline: float
) -> RerankStageResult:
    """同次 Rerank Top-10（ADR-0029 §4）。

    未配置 rerank = 覆盖缺口：按 RRF 序受控降级并显式标记
    （`rerank_unconfigured`），不静默。
    """
    client = deps.rerank
    if client is None or not getattr(client, "configured", False):
        chain = build_ranking_chain(
            rrf,
            query=query,
            rerank_items=None,
            model=None,
            degraded=True,
            reason_code="rerank_unconfigured",
        )
        return RerankStageResult(
            chain=chain,
            skipped=True,
            requested_top_n=0,
            returned=0,
            error="rerank 未配置：按 RRF 序受控降级（覆盖率缺口，非静默）",
        )
    remaining = deadline - time.monotonic()
    sub_deadline = time.monotonic() + max(remaining, 0.0) * RERANK_BUDGET_FRACTION
    return await run_rerank_stage(client, rrf, query, deadline_monotonic=sub_deadline)


def _chunk_ids(chain: RankingChain) -> tuple[uuid.UUID, ...]:
    """最终候选（effective_top）的 chunk_id（运行时校验 UUID，不把类型断言当事实）。

    降级链的 `reranked` 为空而 `delivered` 仍有原 RRF 候选（F-02）：
    装载必须覆盖 effective_top 全部条目（含补足来源），只遍历 reranked
    会把降级路径的已有证据整体丢出 hydration。
    """
    ids: list[uuid.UUID] = []
    for item in chain.effective_top:
        chunk_id = item.chunk_id
        if not isinstance(chunk_id, uuid.UUID):
            raise ValidationError(
                f"排名链候选 {chunk_id!r} 不是 UUID：hydration 需要 chunk 主键定位"
            )
        ids.append(chunk_id)
    return tuple(ids)


async def _hydrate_ranking(
    deps: RetrievalDeps,
    parsed: ParsedQuery,
    chain: RankingChain,
    parser_version: str,
    *,
    include_fiscal_notes: bool = False,
    a_share_table_proof: bool = False,
) -> RankingHydration:
    """排名链 hydration（补足来源 = effective_top 全部候选的 chunk_id）。"""
    async with deps.session_factory() as session:
        snapshot = await load_hydration_snapshot(
            session,
            chunk_ids=_chunk_ids(chain),
            doc_ids=parsed.constraints.allowed_doc_ids,
            include_fiscal_notes=include_fiscal_notes,
            include_source_entity=a_share_table_proof,
        )
    if a_share_table_proof:
        snapshot = await attach_original_pdf_context(
            snapshot,
            deps.original_source,
            parsed.constraints.allowed_doc_ids,
            a_share_table_proof=True,
            a_share_native_rebind=(
                (metric := by_code(parsed.constraints.metric_code or "")) is not None
                and metric.statement in REBIND_TITLES
            ),
        )
    else:
        snapshot = await attach_original_pdf_context(
            snapshot, deps.original_source, parsed.constraints.allowed_doc_ids
        )
    context = HydrationContext(
        allowed_doc_ids=parsed.constraints.allowed_doc_ids,
        parser_version=parser_version,
        a_share_table_proof=a_share_table_proof,
        a_share_metric_code=parsed.constraints.metric_code if a_share_table_proof else None,
    )
    return hydrate_ranking_chain(snapshot, chain, context)


async def _hydrate_structured(
    deps: RetrievalDeps,
    parsed: ParsedQuery,
    outcome: StructuredOutcome,
    *,
    parser_version: str,
    pdf_pages: OriginalPdfPageCache | None = None,
) -> StructuredHydration | None:
    """Facts / Calc 全部输入的 hydration（确定性输入不进 Top-8 预算）。"""
    facts = tuple(outcome.input_facts) or tuple(outcome.facts)
    if not facts:
        return None
    cell_ids = {fact.fact.source.cell_id for fact in facts if fact.fact.source.cell_id is not None}
    async with deps.session_factory() as session:
        snapshot = await load_hydration_snapshot(
            session,
            chunk_ids=(),
            fact_cell_ids=cell_ids,
            doc_ids=parsed.constraints.allowed_doc_ids,
        )
    snapshot = await attach_original_pdf_context(
        snapshot,
        deps.original_source,
        parsed.constraints.allowed_doc_ids,
        a_share_table_proof=(
            parsed.a_share_annual_yoy
            or bool(parsed.annual_trend_reports)
            or parsed.a_share_report_column_fact
        ),
        pdf_pages=pdf_pages,
    )
    context = HydrationContext(
        allowed_doc_ids=parsed.constraints.allowed_doc_ids,
        parser_version=parser_version,
    )
    return hydrate_structured_facts(snapshot, facts, context)


async def collect_annual_trend_evidence(
    deps: RetrievalDeps,
    parsed: ParsedQuery,
    *,
    deadline: float,
    parser_version: str,
    report_id: uuid.UUID | None = None,
) -> tuple[StructuredOutcome, StructuredHydration | None]:
    async with deps.session_factory() as session:
        facts = await read_annual_trend_facts(
            session, parsed, deadline=deadline, report_id=report_id
        )
    outcome = StructuredOutcome(RouteChannel.FACTS, ProbeReason.UNIQUE_FACT, facts=facts)
    if report_id is not None:
        parsed = replace(
            parsed, constraints=replace(parsed.constraints, allowed_doc_ids=frozenset({report_id}))
        )
    hydration = await _hydrate_structured(deps, parsed, outcome, parser_version=parser_version)
    return outcome, hydration


def _resolve_parser_version(body: RetrieveRequest) -> tuple[str, bool, list[str]]:
    """hydration 解析版本 + 是否显式钉死 + 未显式时的告警。

    `documents` 表不存解析器版本（F-05）：调用方应经 manifest 显式传入；
    省略时按**应用版本**绑定（保守方向：解析器变更若未 bump 应用版本，
    身份会漂移，但漂移方向是多判不同、不少判相同）并留 warning，不是
    静默猜测。
    """
    manifest = body.manifest
    if manifest is not None and manifest.parser_version:
        return manifest.parser_version, True, []
    return (
        __version__,
        False,
        [
            "parser_version 未由调用方显式钉死：按应用版本绑定"
            f"（app {__version__}）；P1 解析器版本字段落地后应经 manifest 传入"
        ],
    )


async def run_evidence_retrieval(
    deps: RetrievalDeps,
    *,
    body: RetrieveRequest,
    deadline: float,
    structured_only: bool = False,
    allow_native_fallback: bool = False,
    prefer_current_report: bool = False,
    parsed: ParsedQuery | None = None,
) -> EvidenceBundle:
    """全链编排（与 HTTP 层解耦；测试直接喂假 deps 与假时钟）。"""
    if parsed is None:
        parsed = _parse(body)
    elif parsed.constraints.allowed_doc_ids != frozenset(body.allowed_doc_ids):
        raise ValidationError("已解析问题的文档范围不一致")
    elif parsed.constraints.historical_fact_revisions:
        # Historical visibility is proved for this request, independently of query parsing.
        parsed = replace(
            parsed, constraints=replace(parsed.constraints, historical_fact_revisions=())
        )
    async with deps.session_factory() as session:
        if deps.authorize_read is not None:
            await deps.authorize_read(session)
        missing = await _missing_documents(session, parsed.constraints.allowed_doc_ids)
        cutoff = (
            await resolve_report_cutoff(session, parsed.constraints.allowed_doc_ids, body.as_of)
            if body.as_of is not None and not missing
            else None
        )
    if missing:
        raise ValidationError(
            "allowed_doc_ids 含不存在的文档：显式文档集必须解析到真实文档（不放宽范围）",
            details={"missing_doc_ids": [str(one) for one in missing]},
        )

    parser_version, pinned, version_warnings = _resolve_parser_version(body)
    if parsed.annual_trend_reports:
        outcome, hydration = await collect_annual_trend_evidence(
            deps, parsed, deadline=deadline, parser_version=parser_version
        )
        return evaluate_annual_trend(
            EvaluationInput(
                parsed=parsed,
                outcome=outcome,
                structured_hydration=hydration,
                input_warnings=tuple(version_warnings),
                manifest_ref={
                    "parser_version": parser_version,
                    "parser_version_binding": "explicit" if pinned else "app-version",
                },
            )
        )
    if cutoff is not None and cutoff.gap is not None:
        outcome = StructuredOutcome(
            RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT, reason_detail=cutoff.gap
        )
    else:
        if cutoff is not None:
            parsed = replace(
                parsed,
                constraints=replace(
                    parsed.constraints,
                    allowed_doc_ids=cutoff.selected,
                    historical_fact_revisions=cutoff.historical_fact_revisions,
                ),
            )
        outcome = await _run_structured_probe(deps.session_factory, parsed, deadline=deadline)
    if (
        deps.a_share_adaptive
        and not structured_only
        and outcome.channel is RouteChannel.TABLE_FALLBACK
        and parsed.intent is Intent.FACT_QUERY
        and len(parsed.constraints.allowed_doc_ids) != 1
        and deps.native_statement_audit_report is None
    ):
        outcome = StructuredOutcome(
            RouteChannel.CLARIFY,
            ProbeReason.AMBIGUOUS_IDENTITY,
            reason_detail="原表回退需要指定一份已审核的报告",
        )
    numeric = outcome.numeric
    preferred_report = deps.native_statement_audit_report
    prefer_current_column = (
        prefer_current_report
        and deps.native_statement_fallback
        and preferred_report is not None
        and outcome.channel is RouteChannel.FACTS
        and numeric is not None
        and numeric.doc_id != preferred_report.doc_id
    )
    native_comparison = (
        parsed.a_share_annual_yoy
        and prefer_current_report
        and outcome.channel is RouteChannel.CALCULATION
        and outcome.reason in {ProbeReason.FACT_ABSENT, ProbeReason.MISSING_PRIOR}
    )
    audit_report = (
        deps.native_statement_audit_report
        if body.as_of is None
        and deps.authorize_read is not None
        and (
            prefer_current_column
            or native_comparison
            or (
                (not structured_only or allow_native_fallback)
                and outcome.channel is RouteChannel.TABLE_FALLBACK
                and outcome.reason is ProbeReason.FACT_ABSENT
            )
        )
        else None
    )
    source_loader = deps.original_source
    if source_loader is not None and (
        outcome.channel in {RouteChannel.FACTS, RouteChannel.CALCULATION}
        or audit_report is not None
    ):
        originals: dict[tuple[uuid.UUID, str], bytes | None] = {}

        async def shared_source(doc_id: uuid.UUID, file_hash: str) -> bytes | None:
            key = (doc_id, file_hash)
            if key not in originals:
                originals[key] = await source_loader(doc_id, file_hash)
            return originals[key]

        deps = replace(deps, original_source=shared_source)

    retrieval = _RetrievalOutcome()
    scope_resolved = cutoff is None or cutoff.gap is None
    esef_conflicts = (
        await find_esef_conflicts(
            deps.session_factory,
            parsed,
            parser_version=parser_version,
            deadline=deadline,
            original_source=deps.original_source,
        )
        if scope_resolved and outcome.channel in {RouteChannel.FACTS, RouteChannel.TABLE_FALLBACK}
        else ()
    )
    native_audit = (
        await observe_native_statement(
            audit_report,
            replace(
                parsed,
                constraints=replace(
                    parsed.constraints, allowed_doc_ids=frozenset({audit_report.doc_id})
                ),
            ),
            deps.original_source,
            deadline=deadline,
            for_publication=True,
            comparison_facts=outcome.facts if native_comparison else None,
        )
        if deps.native_statement_fallback and audit_report is not None and not esef_conflicts
        else None
    )
    if (
        scope_resolved
        and native_audit is None
        and not esef_conflicts
        and not structured_only
        and outcome.channel in _RETRIEVAL_ROUTES
    ):
        retrieval = await _run_retrieval_chain(
            deps, parsed, deadline=deadline, parser_version=parser_version, route=outcome.channel
        )

    pdf_pages = OriginalPdfPageCache() if deps.original_source is not None else None
    structured_hydration = await _hydrate_structured(
        deps, parsed, outcome, parser_version=parser_version, pdf_pages=pdf_pages
    )
    statement_recheck = await recheck_statement_rows(
        deps.session_factory,
        parsed,
        outcome,
        structured_hydration,
        parser_version=parser_version,
        deadline=deadline,
        original_source=deps.original_source,
        official_references=deps.official_references,
        pdf_pages=pdf_pages,
    )

    manifest_ref: dict[str, object] = {
        "parser_version": parser_version,
        "parser_version_binding": "explicit" if pinned else "app-version",
        "app_version": __version__,
    }
    if native_audit is not None:
        manifest_ref["native_statement_audit"] = {
            **native_audit.receipt,
            "status": native_audit.status,
            "mode": (
                "current_report_citation" if prefer_current_column else "deterministic_fallback"
            ),
        }
        if prefer_current_column:
            # An annual comparison column can supply the numeric Fact. Cite the
            # fiscal-year original only when its independently proven cell agrees.
            item = native_audit.item
            if (
                item is None
                or numeric is None
                or item.value is None
                or item.scale is None
                or item.currency != numeric.currency
                or item.value * item.scale != numeric.value * numeric.scale
            ):
                native_audit = None
    if cutoff is not None and body.as_of is not None:
        manifest_ref["report_cutoff"] = {
            "as_of": body.as_of.isoformat(),
            "policy": "latest_qualified_as_of",
            "document_ids": [str(doc) for doc in sorted(cutoff.selected)],
            "gap": cutoff.gap,
            "historical_fact_ids": [
                str(item.fact.fact_id)
                for item in (structured_hydration.items if structured_hydration else ())
                if item.fact.historical
            ],
        }
    if statement_recheck is not None:
        manifest_ref["statement_recheck"] = {
            "scope": "fact_input_report_versions",
            "document_ids": [str(doc) for doc in statement_recheck.document_ids],
            "examined_rows": statement_recheck.examined_rows,
            "qualified_rows": statement_recheck.qualified_rows,
            "clipped_rows": statement_recheck.clipped_rows,
            "incomplete_reason": statement_recheck.incomplete_reason,
        }
    if deps.official_references is not None:
        manifest_ref["official_reference_manifest_sha256"] = deps.official_references.digest
    manifest = body.manifest
    schema_id = (
        manifest.evaluation_schema_id if manifest and manifest.evaluation_schema_id else None
    )
    evaluation_schema_ref: dict[str, object] = {
        "schema_id": schema_id or "p3-evaluation-schema",
        "frozen": bool(manifest.evaluation_schema_frozen) if manifest else False,
        "note": "覆盖函数/阈值/切片由独立 evaluation schema 冻结（ADR-0029 §7）",
    }

    chain = retrieval.rerank.chain if retrieval.rerank is not None else None
    calibrations = deps.calibrations
    retrieval_policy = chain.config_ref.get("retrieval_policy") if chain is not None else None
    if retrieval_policy:
        manifest_ref["retrieval_policy"] = retrieval_policy
        # Registry lookup is a subset comparison. Explicitly exclude older scores
        # calibrated for different channels or a different lexical projection.
        calibrations = CalibrationRegistry()
        for entry in deps.calibrations.all() if deps.calibrations is not None else ():
            if entry.config_ref.get("retrieval_policy") == retrieval_policy:
                calibrations.register(entry)
    if chain is not None and (
        (calibrations is not None and calibrations.all())
        or (retrieval_policy and deps.observe_ranking is not None)
    ):
        async with deps.session_factory() as session:
            corpus_sha256 = await corpus_digest(session)
        chain = replace(
            chain,
            config_ref={
                **deps.calibration_config,
                **chain.config_ref,
                "corpus_sha256": corpus_sha256,
                "parser_version": parser_version,
                "intent": parsed.intent.value,
                "route": outcome.channel.value,
            },
        )
    rerank_result = retrieval.rerank
    channel_runs = retrieval.fanout.by_channel() if retrieval.fanout is not None else {}
    if deps.observe_ranking is not None:
        deps.observe_ranking(chain, channel_runs, retrieval.ranking_hydration)
    bundle = evaluate(
        EvaluationInput(
            parsed=parsed,
            outcome=outcome,
            ranking_hydration=retrieval.ranking_hydration,
            structured_hydration=structured_hydration,
            statement_recheck=statement_recheck,
            esef_conflicts=esef_conflicts,
            official_references=deps.official_references,
            native_statement=native_audit,
            chain=chain,
            calibrations=calibrations,
            channel_runs=channel_runs,
            rrf_total=retrieval.rrf.total_before_truncation if retrieval.rrf else 0,
            rrf_truncated=retrieval.rrf.truncated if retrieval.rrf else 0,
            rerank_requested=rerank_result.requested_top_n if rerank_result else 0,
            rerank_returned=rerank_result.returned if rerank_result else 0,
            # rerank 降级诊断必须进 Bundle：`scoring_source=rrf` 分不清"没跑"
            # 和"跑了但失败"，而降级率是 P3 的正式退出门之一（ADR-0029 §6）。
            rerank_reason_code=rerank_result.chain.reason_code if rerank_result else None,
            rerank_error=rerank_result.error if rerank_result else None,
            doc_scope_resolved=scope_resolved,
            manifest_ref=manifest_ref,
            evaluation_schema_ref=evaluation_schema_ref,
            input_warnings=tuple(version_warnings)
            + (retrieval.ranking_hydration.context_warnings if retrieval.ranking_hydration else ())
            + (structured_hydration.context_warnings if structured_hydration else ()),
        )
    )
    if (
        prefer_current_column
        and native_audit is not None
        and native_audit.item is not None
        and any(slot.evidence_id == native_audit.item.evidence_id for slot in bundle.answer_slots)
    ):
        bundle = replace(bundle, route=RouteChannel.TABLE_FALLBACK)
    if not deps.native_statement_fallback and audit_report is not None and not esef_conflicts:
        audit = await observe_native_statement(
            audit_report, parsed, deps.original_source, deadline=deadline
        )
        if audit is not None:
            return replace(
                bundle,
                manifest_ref={
                    **bundle.manifest_ref,
                    "native_statement_audit": {**audit.receipt, "status": audit.status},
                },
            )
    return bundle


@router.post("/retrieve", summary="P3 证据检索：结构化优先 + 四路混合")
async def retrieve(request: Request, body: RetrieveRequest) -> EvidenceBundleModel:
    """检索证据包（ADR-0002 信封；充分性四态与健康三态见 data 字段）。

    `insufficient / conflicting / ambiguous` 都是合法 200 结果；全链路
    失败走统一错误信封（本模块 `_guard_channel_failures` 与 12 格出口）。
    """
    if getattr(request.state, "product_principal", None):
        # 产品入口共享问答的授权、容量、逐次费用预留和总调用次数限制。
        from app.api.routers.upload_product import answer

        result = await answer(request, body)
        return EvidenceBundleModel.model_validate(result["evidence"])
    deps = _deps(request)
    deadline = time.monotonic() + _request_budget_s(request)
    bundle = await run_evidence_retrieval(deps, body=body, deadline=deadline)
    exit_code = bundle_exit(bundle)
    if exit_code is not CombinationOutcome.SUCCESS:
        # failed×非 sufficient = 仅失败诊断：不交付成功 Bundle。
        # （通道级失败已在 _guard_channel_failures 先行精确映射；这里是
        # 纵深防御，绝不把失败诊断包成 200。）
        #
        # 用 InternalInvariantError 而不是 DatabaseUnavailableError：走到这里
        # 说明 12 格判定与 guard 的口径出现了没人预期的组合——那是代码缺陷，
        # 不是"数据库挂了"。报成 INF_2001 会把一次 bug 变成一次"稍后重试"，
        # 监控上看不见，重试也修不好。
        raise InternalInvariantError(
            "检索链路失败且无合法替代（不交付成功 Bundle）",
            details={"bundle": bundle.summary(), "gaps": list(bundle.gaps)},
        )
    _logger.info("retrieve_bundle", extra=bundle.summary())
    return bundle_to_model(bundle)
