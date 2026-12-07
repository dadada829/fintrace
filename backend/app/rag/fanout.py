"""P3 四路 fan-out 执行器（v1.3 方案 §九 / F-08 要求 3 / §十三 隔离纪律）。

把四路通道（Narrative/Table × Lexical/Vector）以**每路独立
AsyncSession** 的方式跑起来：

- 单路 SQL 故障被隔离在该路自己的事务里（独立会话），其余路照常
  返回——可降级的单路错误不把整个检索拖死（§十三）；
- **四路在同一个并发汇合点创建与收集**（F-08/R-05）：词法两路不等
  embedding，向量两路不等词法——模型调用与本地 SQL 互不阻塞。顺序
  等待会把延迟从并发最大值变成两阶段累加：模型卡住时词法路从未运行
  （F-08 原缺陷），慢词法则把健康的向量查询挡在启动线后（R-05）；
- **两路 Vector 共用一次查询嵌入**：查询向量只算一次，embedding
  失败 = 两路 vector 显式 degraded（`embedding_unavailable`），
  lexical 两路不受影响；
- `SET LOCAL`（hnsw.ef_search / iterative_scan）随各自事务生效与
  消失，互不串路；
- 每路产出 `ChannelRun`：ok / failed / skipped + 原因码——降级不
  静默，充分性判定（步骤 8）拿得到逐路状态。

本模块只负责"把四路跑起来并汇总状态"；融合是 `rrf.fuse_channels`，
模型契约是 `vector.retrieve_vector_channel`。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.facts.metric_dict import MetricDef
from app.observability.logging import get_logger
from app.observability.redaction import redact_text
from app.rag.a_share_statement import StatementWindow
from app.rag.disclosure_recall import retrieve_disclosure_narrative
from app.rag.hydration import OriginalSourceLoader
from app.rag.lexical import (
    NARRATIVE_LEXICAL,
    TABLE_LEXICAL,
    LexicalChannelResult,
    retrieve_lexical_channel,
)
from app.rag.models import NARRATIVE_DEFAULT_LIMIT, TABLE_DEFAULT_LIMIT
from app.rag.rrf import (
    ALL_CHANNELS,
    DISCLOSURE_NARRATIVE,
    NARRATIVE_VECTOR,
    TABLE_VECTOR,
    RankedCandidate,
)
from app.rag.vector import (
    SHORTFALL_ANN_SCAN,
    EmbeddingModelMismatchError,
    EvidenceSpace,
    VectorChannelResult,
    retrieve_vector_channel,
)

EmbedFn = Callable[[str], Awaitable[Sequence[float]]]

_logger = get_logger("fintrace.rag.fanout")

# 默认召回数（§十的起点，不是定值；只在冻结 train/dev 上调并绑定配置版本）。
# 数字本身在 `models.py`（单路直调也要用同一份），这里只做"通道名 → 空间"的映射。
DEFAULT_LIMITS: Mapping[str, int] = {
    NARRATIVE_LEXICAL: NARRATIVE_DEFAULT_LIMIT,
    TABLE_LEXICAL: TABLE_DEFAULT_LIMIT,
    NARRATIVE_VECTOR: NARRATIVE_DEFAULT_LIMIT,
    TABLE_VECTOR: TABLE_DEFAULT_LIMIT,
}


@dataclass(frozen=True, slots=True)
class ChannelRun:
    """一路通道的执行结果（含状态与原因码）。

    `requested` 是该路召回的 limit（缺额诊断用：`returned < requested`
    时才看得到；vector 路另有短额三分，见 `vector.classify_shortfall`）。
    `shortfall_reason` / `scan_config` 是 vector 路的缺额诊断透传
    （F-09：转 ChannelRun 时丢掉它们，"合法耗尽"与"扫描不足"在
    Bundle 里就无法区分）。`reason_code` 在 `ok` 通道上非空只表示质量
    告警码（`ann_scan_shortfall`）——status 合法交付，但诊断不静默。
    """

    channel: str
    status: Literal["ok", "failed", "skipped"]
    candidates: tuple[RankedCandidate, ...] = ()
    error: str | None = None
    reason_code: str | None = None
    requested: int = 0
    shortfall_reason: str | None = None
    scan_config: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FanoutResult:
    """四路执行产物（按通道名索引，状态 ⊕ 候选）。"""

    runs: tuple[ChannelRun, ...]
    embedding_shared: bool  # 两路 vector 是否共用了同一次嵌入

    def by_channel(self) -> dict[str, ChannelRun]:
        return {run.channel: run for run in self.runs}

    def ok_channels(self) -> dict[str, list[RankedCandidate]]:
        return {run.channel: list(run.candidates) for run in self.runs if run.status == "ok"}


def _lexical_candidates(result: LexicalChannelResult) -> tuple[RankedCandidate, ...]:
    return tuple(
        RankedCandidate(
            chunk_id=candidate.chunk_id,
            text=candidate.text,
            score=candidate.score,
            channel=result.channel,
        )
        for candidate in result.candidates
    )


def _vector_candidates(result: VectorChannelResult) -> tuple[RankedCandidate, ...]:
    channel = NARRATIVE_VECTOR if result.space is EvidenceSpace.NARRATIVE else TABLE_VECTOR
    return tuple(
        RankedCandidate(
            chunk_id=candidate.chunk_id,
            text=candidate.text,
            score=candidate.distance,  # 向量路原始分 = 距离（升序即排名序）
            channel=channel,
        )
        for candidate in result.candidates
    )


def _safe_error(exc: BaseException, *, channel: str, reason_code: str) -> str:
    """通道异常的对外安全摘要（F-12：成功响应不回显原始异常）。

    `str(exc)` 原样进 `ChannelRun.error` 会随 200 成功信封回到调用方：
    供应商异常里可能带内部地址、请求参数或凭据片段，而成功信封不经过
    失败异常处理器的脱敏逻辑——截短不等于安全处理。对外只给稳定摘要
    （异常类型 + 原因码指引）；原始异常（脱敏后）进受控内部日志。
    """
    _logger.warning(
        "fanout_channel_error",
        extra={
            "channel": channel,
            "reason_code": reason_code,
            "error_type": type(exc).__name__,
            "error": redact_text(str(exc))[:200],
        },
    )
    return f"{type(exc).__name__}（原始异常已入内部日志；分类见 reason_code={reason_code}）"


async def _run_disclosure_narrative(
    session_factory: async_sessionmaker,
    doc_id: uuid.UUID,
    metric_code: str,
    deadline_monotonic: float | None,
    original_source: OriginalSourceLoader | None,
) -> ChannelRun:
    try:
        async with asyncio.timeout_at(deadline_monotonic), session_factory() as session:
            candidate = await retrieve_disclosure_narrative(
                session, doc_id=doc_id, metric_code=metric_code, original_source=original_source
            )
    except (SQLAlchemyError, TimeoutError) as exc:
        reason = "disclosure_narrative_unavailable"
        return ChannelRun(
            DISCLOSURE_NARRATIVE,
            "failed",
            error=_safe_error(exc, channel=DISCLOSURE_NARRATIVE, reason_code=reason),
            reason_code=reason,
            requested=1,
        )
    return ChannelRun(
        DISCLOSURE_NARRATIVE,
        "ok",
        candidates=(candidate,) if candidate is not None else (),
        requested=1,
    )


async def _run_lexical(
    session_factory: async_sessionmaker,
    *,
    query: str,
    allowed_doc_ids: frozenset[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
    statement_metric: MetricDef | None = None,
    include_untitled_cash: bool = False,
    native_statement_windows: Sequence[StatementWindow] = (),
) -> ChannelRun:
    channel = NARRATIVE_LEXICAL if space is EvidenceSpace.NARRATIVE else TABLE_LEXICAL
    try:
        async with session_factory() as session:
            result = await retrieve_lexical_channel(
                session,
                query,
                allowed_doc_ids=allowed_doc_ids,
                space=space,
                limit=limit,
                statement_metric=statement_metric,
                include_untitled_cash=include_untitled_cash,
                native_statement_windows=native_statement_windows,
            )
    except Exception as exc:  # noqa: BLE001 — 单路故障必须隔离成状态，不拖死其余路
        return ChannelRun(
            channel=channel,
            status="failed",
            error=_safe_error(exc, channel=channel, reason_code="lexical_unavailable"),
            reason_code="lexical_unavailable",
            requested=limit,
        )
    return ChannelRun(
        channel=channel,
        status="ok",
        candidates=_lexical_candidates(result),
        requested=result.requested,
        shortfall_reason=result.shortfall_reason,
        scan_config={"scoring_source": result.scoring_source},
    )


async def run_table_lexical(
    session_factory: async_sessionmaker,
    *,
    query: str,
    allowed_doc_ids: frozenset[uuid.UUID],
    metric: MetricDef,
    native_statement_windows: Sequence[StatementWindow] = (),
) -> FanoutResult:
    """Use the existing statement-aware lexical channel without model calls."""
    run = await _run_lexical(
        session_factory,
        query=query,
        allowed_doc_ids=allowed_doc_ids,
        space=EvidenceSpace.TABLE,
        limit=DEFAULT_LIMITS[TABLE_LEXICAL],
        statement_metric=metric,
        include_untitled_cash=True,
        native_statement_windows=native_statement_windows,
    )
    return FanoutResult(runs=(run,), embedding_shared=False)


async def _run_vector(
    session_factory: async_sessionmaker,
    *,
    query_vector: Sequence[float],
    model: str,
    allowed_doc_ids: frozenset[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
) -> ChannelRun:
    channel = NARRATIVE_VECTOR if space is EvidenceSpace.NARRATIVE else TABLE_VECTOR
    try:
        async with session_factory() as session:
            result = await retrieve_vector_channel(
                session,
                query_vector,
                model=model,
                allowed_doc_ids=allowed_doc_ids,
                space=space,
                limit=limit,
            )
    except Exception as exc:  # noqa: BLE001 — 含 EmbeddingModelMismatchError 等契约错误
        reason = (
            "embedding_model_mismatch"
            if isinstance(exc, EmbeddingModelMismatchError)
            else "vector_unavailable"
        )
        return ChannelRun(
            channel=channel,
            status="failed",
            error=_safe_error(exc, channel=channel, reason_code=reason),
            reason_code=reason,
            requested=limit,
        )
    return ChannelRun(
        channel=channel,
        status="ok",
        candidates=_vector_candidates(result),
        requested=result.requested,
        # 缺额三分透传（F-09）：ann_scan_shortfall 是"扫到了候选但没探满"
        # 的质量告警——status 仍 ok（通道合法交付），但原因码必须可见，
        # 否则诊断在 fan-out 转换处丢失；corpus_exhausted 是语料合法耗尽，
        # 只进 shortfall_reason，不占原因码。
        shortfall_reason=result.shortfall_reason,
        reason_code=(
            result.shortfall_reason if result.shortfall_reason == SHORTFALL_ANN_SCAN else None
        ),
        scan_config={
            "model": result.model,
            "ef_search": result.ef_search,
            "iterative_scan": result.iterative_scan,
            "models_in_scope": [
                {"model": model, "rows": rows} for model, rows in result.contract.models_in_scope
            ],
            "requested_rows_in_space": result.contract.requested_rows_in_space,
            "in_scope_total": result.contract.in_scope_total,
        },
    )


async def _shared_embedding(
    embed: EmbedFn, query: str, deadline_monotonic: float | None
) -> tuple[list[float] | None, str | None]:
    """两路 vector 共用的查询嵌入（F-08：受子预算约束，不拖死词法路）。

    返回 `(向量, 错误摘要)`：失败与超时都不抛异常——embedding 的故障
    语义是"两路 vector 显式降级"，词法结果必须照常交付。原始异常只进
    受控内部日志（脱敏后），对外的 `error` 给稳定摘要（F-12）。
    """
    try:
        if deadline_monotonic is None:
            return list(await embed(query)), None
        remaining = deadline_monotonic - time.monotonic()
        if remaining <= 0:
            return None, "embedding 子预算已耗尽：跳过查询嵌入（向量两路受控降级）"
        # 同一单调时钟覆盖完整嵌入调用；到期取消，只放弃向量两路
        async with asyncio.timeout(remaining):
            return list(await embed(query)), None
    except TimeoutError:
        return None, "embedding 超出子预算：已取消（词法结果保留，向量两路降级）"
    except Exception as exc:  # noqa: BLE001 — 嵌入失败 = 两路 vector 显式降级
        # F-12：对外给稳定摘要（异常类型 + 原因码），原始异常进脱敏内部日志
        return None, _safe_error(
            exc, channel="query_embedding", reason_code="embedding_unavailable"
        )


async def _ready(run: ChannelRun) -> ChannelRun:
    """把已判定结果的通道包成协程（统一进同一个 gather 汇合点）。"""
    return run


def _vector_channel_name(space: EvidenceSpace) -> str:
    """证据空间对应的向量通道名（取 limit / 报错用）。"""
    return NARRATIVE_VECTOR if space is EvidenceSpace.NARRATIVE else TABLE_VECTOR


async def _run_vector_gated(
    session_factory: async_sessionmaker,
    *,
    pending: asyncio.Future[tuple[list[float] | None, str | None]],
    shared: dict[str, Any],
    model: str,
    allowed_doc_ids: frozenset[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
) -> ChannelRun:
    """向量路：等共享 embedding 出向量后再查（R-05：只依赖 embedding）。

    与词法两路在**同一个** gather 汇合点创建：模型调用与本地 SQL 互不
    等待——先等两路 lexical 收工再创建向量查询会让健康的向量路排队，
    延迟从并发最大值变成两阶段累加，慢 SQL 可耗尽请求预算。embedding
    失败/超时 → 本路 failed（`embedding_unavailable`），词法两路不受影响。
    """
    vector, error = await pending
    if vector is None:
        channel = _vector_channel_name(space)
        return ChannelRun(
            channel=channel,
            status="failed",
            error=error or "未提供查询向量且无 embed 调用",
            reason_code="embedding_unavailable",
            requested=limit,
        )
    shared["shared"] = True
    return await _run_vector(
        session_factory,
        query_vector=vector,
        model=model,
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
    )


async def run_four_channels(
    session_factory: async_sessionmaker,
    *,
    query: str,
    query_vector: Sequence[float] | None,
    model: str | None,
    allowed_doc_ids: Collection[uuid.UUID],
    limits: Mapping[str, int] = DEFAULT_LIMITS,
    embed: EmbedFn | None = None,
    deadline_monotonic: float | None = None,
    lexical_query: str | None = None,
    table_statement_metric: MetricDef | None = None,
    disclosure_metric_code: str | None = None,
    original_source: OriginalSourceLoader | None = None,
) -> FanoutResult:
    """并发跑四路（每路独立会话，同一汇合点收集）。embedding 失败只拖倒 vector。

    `deadline_monotonic`（`time.monotonic()` 口径，调用方按请求剩余预算
    切分）约束共享 embedding 外调：到期只降级向量两路，词法结果与后续
    hydration/序列化预算不受挤占（F-08）。词法两路不设子预算——它们是
    本地 SQL，失败按单路故障隔离成状态。

    四路在**同一个** `asyncio.gather` 汇合点创建与收集（R-05）：向量两路
    只依赖共享 embedding，不等词法；词法也不等 embedding。外层被取消时
    `finally` 保证嵌入任务与各路一起回收（资源释放）。
    `lexical_query` 只供词法两路补充跨语言主题词，查询嵌入仍使用 `query`。
    """
    docs = frozenset(allowed_doc_ids)
    if not docs:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    unknown = sorted(set(limits) - set(ALL_CHANNELS))
    if unknown:
        raise ValueError(f"limits 含未知通道 {unknown}：合法值 {list(ALL_CHANNELS)}")

    vector = query_vector
    model_ready = model is not None and bool(model.strip())
    embedding_shared = vector is not None
    # 只在确实要跑向量路时发起嵌入（model 缺失 = 向量 skipped，不必调模型）
    embed_task: asyncio.Future[tuple[list[float] | None, str | None]] | None = None
    if vector is None and embed is not None and model_ready:
        embed_task = asyncio.ensure_future(_shared_embedding(embed, query, deadline_monotonic))
    shared: dict[str, Any] = {"shared": embedding_shared}

    tasks: list[Awaitable[ChannelRun]] = [
        _run_lexical(
            session_factory,
            query=query if lexical_query is None else lexical_query,
            allowed_doc_ids=docs,
            space=EvidenceSpace.NARRATIVE,
            limit=limits[NARRATIVE_LEXICAL],
        ),
        _run_lexical(
            session_factory,
            query=query if lexical_query is None else lexical_query,
            allowed_doc_ids=docs,
            space=EvidenceSpace.TABLE,
            limit=limits[TABLE_LEXICAL],
            statement_metric=table_statement_metric,
        ),
    ]
    if disclosure_metric_code is not None and len(docs) == 1:
        tasks.append(
            _run_disclosure_narrative(
                session_factory,
                next(iter(docs)),
                disclosure_metric_code,
                deadline_monotonic,
                original_source,
            )
        )
    if not model_ready:
        tasks.extend(
            _ready(
                ChannelRun(
                    channel=channel,
                    status="skipped",
                    reason_code="embedding_model_unspecified",
                )
            )
            for channel in (NARRATIVE_VECTOR, TABLE_VECTOR)
        )
    elif vector is not None:
        tasks.extend(
            _run_vector(
                session_factory,
                query_vector=vector,
                model=model or "",
                allowed_doc_ids=docs,
                space=space,
                limit=limits[_vector_channel_name(space)],
            )
            for space in (EvidenceSpace.NARRATIVE, EvidenceSpace.TABLE)
        )
    elif embed_task is not None:
        tasks.extend(
            _run_vector_gated(
                session_factory,
                pending=embed_task,
                shared=shared,
                model=model or "",
                allowed_doc_ids=docs,
                space=space,
                limit=limits[_vector_channel_name(space)],
            )
            for space in (EvidenceSpace.NARRATIVE, EvidenceSpace.TABLE)
        )
    else:
        tasks.extend(
            _ready(
                ChannelRun(
                    channel=channel,
                    status="failed",
                    error="未提供查询向量且无 embed 调用",
                    reason_code="embedding_unavailable",
                )
            )
            for channel in (NARRATIVE_VECTOR, TABLE_VECTOR)
        )

    runs: list[ChannelRun] = []
    try:
        # 四路同一汇合点：并发创建、并发收集（R-05）
        runs.extend(await _gather(tasks))
    finally:
        if embed_task is not None and not embed_task.done():
            embed_task.cancel()
    return FanoutResult(runs=tuple(runs), embedding_shared=bool(shared["shared"]))


async def _gather(coros: Sequence[Awaitable[ChannelRun]]) -> list[ChannelRun]:
    """并发执行；单个协程的未预期异常也转成 failed 通道（不拖死其余路）。"""
    results = await asyncio.gather(*coros, return_exceptions=True)
    runs: list[ChannelRun] = []
    for outcome in results:
        if isinstance(outcome, ChannelRun):
            runs.append(outcome)
        elif isinstance(outcome, BaseException):  # 理论不可达（各 run 内部已兜底）
            runs.append(
                ChannelRun(
                    channel="unknown",
                    status="failed",
                    error=_safe_error(
                        outcome, channel="unknown", reason_code="channel_unexpected_error"
                    ),
                    reason_code="channel_unexpected_error",
                )
            )
        else:  # 防御性降级：非异常非 ChannelRun 的结果不当证据
            runs.append(
                ChannelRun(
                    channel="unknown",
                    status="failed",
                    error="channel_unexpected_error（结果类型不是 ChannelRun）",
                    reason_code="channel_unexpected_error",
                )
            )
    return runs


__all__ = [
    "DEFAULT_LIMITS",
    "ChannelRun",
    "FanoutResult",
    "run_four_channels",
]
