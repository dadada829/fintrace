"""P2 事实层：Facts Committer —— 事实的唯一落盘入口（ADR-0021 §4）。

## 为什么必须是"唯一入口"

借鉴 Luna-AI 的"记忆写入不能由模型想写就写"，同构映射为"事实写入必须经 Facts
Committer"。落到本项目的具体形态：`facts` 的字段里有四个可以**悄悄毁掉可信度**的
陷阱，分散写库就会逐个踩中：

1. **口径不全也写进去** —— ARCHITECTURE §5.3 的 I5 要求缺口径不进 `facts`。
   本例中由 `is_complete()` 先拦一次并把缺口写进 `fact_gaps`，
   数据库 NOT NULL 是最后一道（两道都有才防得住"有人绕过 Committer 直写"）。
2. **溯源丢了** —— `source_cell_id` NOT NULL，解析不到 `(ordinal, row, col)` 对应的
   `table_cells` 行就**不写**：没有源格的事实不可信，宁可进 gaps。
3. **冲突被静默覆盖** —— 撞 `uq_facts_identity` 时不覆盖，记 `chosen_reason`
   并保留先到者（可追溯 > 方便）。P2-3 起按值分账：**同值**记 `duplicates`
   （主表与 Selected 数据小节各出现一次的同一事实，无害），**异值**才是
   `rejected_conflicts`（同名不同数，危险）——混记账会让冲突指标虚高。
4. **单位来源不分** —— `unit_source` 区分"表头自带"与"继承来的"（F-06 起是
   `FactCandidate` 的**显式字段**，不再由 confidence 阈值反推），不然后者无法在
   P2 的冲突消解里降权。
5. **来源标记缺失也写进去** —— `period_precision` / `unit_source` 未给的候选
   进 `fact_gaps`（规则 1b）。落库列 NOT NULL，猜一个值比缺口更危险。

落库面分成两个入口：候选走 `commit_facts`（上面四条规则）；**抽不出候选的缺口**
走 `record_extraction_gaps`（F-02：标签未匹配 / 报表类型不符 / 期间未识别…）。
两类都写 `fact_gaps`，ARCHITECTURE §5.3 的"抽不出来就写 fact_gaps 用于诊断"
才对整条路径成立。

## 事务边界

与 `app/ingest/store.py` 的既定约定一致：**Committer 不 commit，事务由调用方给**。
落库幂等由唯一索引 + 冲突裁决保证（重跑同一份文档不会翻倍，也不会改已有事实）。

**同一事务内多次调用也成立**：入口处先 `flush()` 再查库 —— session 是
`autoflush=False`（`app/db/session.py`），不 flush 的话第二次调用的 SELECT
看不到第一次 pending 的 Fact，同身份候选会被当成"库里没有"再写一次，
`report` 重复计数，flush 时撞 `uq_facts_identity` 崩掉（2026-09-23 审查 F-01
的失败样例，回归测试 `test_same_transaction_rerun_*` 钉住）。
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import Select, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact, FactGap, MetricDict
from app.db.models.ingest import Block, Document, Table, TableCell
from app.facts.authority import (
    AUTHORITY_RANK,
    AUTHORITY_REPLACEMENT_REASON,
    EXTRACTOR_RANK,
    FORMAT_RANK,
    candidate_order_key,
    candidate_rank,
)
from app.facts.metric_dict import ANNUAL_COMPARISON_BASE
from app.facts.models import Agreement, ExtractionGap, FactCandidate, PeriodType, Scope
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_METRICS, fee_statement_source_reason
from app.facts.source_scope import stored_context_scope_reason
from app.facts.source_semantics import (
    debt_source_conflict,
    interest_source_conflict,
    stored_metric_source_reason,
)
from app.ingest.models import BlockData, InlineSourceEvidence, StatementKind, TableData
from app.ingest.normalize import parse_number

# 冲突消解优先级（ARCHITECTURE §5.3）：XBRL / 官方数据 > 审计后报表 > 附注明细 > MD&A。
# 现在只会用到 rule / xbrl 两档，llm 留位（通道 B 未实现）。
# 历史别名 `_EXTRACTOR_RANK` 已删除：没有任何引用，留着只会让人以为有两套
# 抽取器权威度。抽取器权威度只有 EXTRACTOR_RANK 一处定义（facts/authority.py）。
_CONFLICT_GAP_REASON = "异值冲突：现有来源权威度更高或相同，拒收候选"
_LEGACY_CONFLICT_REASONS = frozenset(
    {
        "同批异值冲突：按权威度保留候选，拒收此来源",
        "跨表异值冲突：现有来源权威度更高或相同，拒收候选",
    }
)


@dataclass
class CommitReport:
    """一次提交的结果。四个数字都必须能看到，否则"写进去了"是不可信的。

    `duplicates`（P2-3）= **同值重复**：同身份下值与先到者完全一致的候选。
    它不计入 `rejected_conflicts` —— 后者是真冲突（同身份不同值，
    "同名不同数"）。混在一起会让冲突数虚高：实测 10 份样本 468 条富余候选里
    105 条（22%）是同值重复（主表 vs Selected 数据小节），把它们算成冲突
    会让"冲突"这个指标失去意义。
    """

    written: int = 0
    superseded: int = 0
    rejected_conflicts: int = 0
    duplicates: int = 0
    # 本批**新写入**的 gap 行数（自然键去重后，F-07）：同键的缺口第二次提交
    # 不再新写，计数器为 0 —— 与 written/duplicates 同一套"这批新增了什么"语义。
    gaps: int = 0
    unresolved_cells: int = 0
    conflict_details: list[str] = field(default_factory=list)
    duplicate_details: list[str] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"写入 {self.written} / 冲突拒收 {self.rejected_conflicts} / "
            f"同值重复 {self.duplicates} / 缺口 {self.gaps} / 溯源失败 {self.unresolved_cells}"
        )


async def seed_metric_dict(session: AsyncSession) -> int:
    """把 `all_metrics()` 播种进 `metric_dict`（幂等：已存在的跳过）。"""
    from app.facts.metric_dict import all_metrics

    rows = []
    for metric in all_metrics(include_annual_comparison=True):
        rows.append(
            {
                "code": metric.code,
                "name_cn": metric.name_cn,
                "name_en": metric.name_en,
                "statement": metric.statement.value,
                "period_type": metric.period_type.value,
                "aliases": list(metric.aliases),
                "is_computed": metric.is_computed,
                "calc_formula": metric.calc_formula,
            }
        )
    result = await session.execute(
        pg_insert(MetricDict)
        .values(rows)
        .on_conflict_do_nothing(index_elements=[MetricDict.code])
        .returning(MetricDict.code)
    )
    return len(result.scalars().all())


async def _load_sources(
    session: AsyncSession, *, document_id: uuid.UUID, ordinals: set[int]
) -> dict[tuple[int, int, int], tuple[TableCell, uuid.UUID | None]]:
    """批量解析源格与对应行片；来源必须属于同一文档。"""
    if not ordinals:
        return {}
    result = await session.execute(
        select(Table.ordinal, TableCell, Chunk.chunk_id)
        .join(TableCell, TableCell.table_id == Table.table_id)
        .outerjoin(
            Chunk,
            (Chunk.table_id == Table.table_id)
            & (Chunk.doc_id == document_id)
            & (Chunk.chunk_type == "row")
            & (Chunk.row_idx == TableCell.row_idx),
        )
        .where(Table.doc_id == document_id, Table.ordinal.in_(ordinals))
    )
    return {
        (ordinal, cell.row_idx, cell.col_idx): (cell, chunk_id)
        for ordinal, cell, chunk_id in result.all()
    }


def _existing_fact_query(*, entity_id: uuid.UUID, candidate: FactCandidate) -> Select[tuple[Fact]]:
    """按唯一索引的口径找已存在的事实（冲突裁决用）。

    `scope` 为 None 时不进 where 条件：这里只可能被 `is_complete()` 为真的
    候选调用（scope 必然已解析），但类型上仍然是可空的 —— 显式窄化而不是
    让 `None` 流进 `where()`（mypy 抓住的正是这个）。

    `superseded_by IS NULL`（F-03）：与 `uq_facts_identity` 的部分唯一索引
    同口径 —— 被更旧事实取代的行不参与冲突裁决（新事实才是当前有效值）。
    没有这个过滤时，更正公告场景（同身份旧+新两行）会让这个查询一次匹配
    两行，`scalar_one_or_none()` 直接 `MultipleResultsFound`。
    """
    conditions = [
        Fact.entity_id == entity_id,
        Fact.metric_code == candidate.metric_code,
        Fact.period_end == candidate.period_end,
        Fact.unit == candidate.unit,
        Fact.scale == candidate.scale,
        Fact.period_type == (candidate.period_type.value if candidate.period_type else None),
        Fact.period_start == candidate.period_start,
        Fact.currency == candidate.currency,
        Fact.superseded_by.is_(None),
    ]
    if candidate.scope is not None:
        conditions.append(Fact.scope == candidate.scope.value)
    return select(Fact).where(*conditions)


def _existing_rank(existing: Fact) -> tuple[int, int, int]:
    """库内已有事实的权威度三元组（与 `authority.candidate_rank` 同形）。

    `existing.*` 是**从库里读回来的字符串**，不受本进程枚举约束：历史行、
    别的抽取器版本写进去的值都可能落在映射表外。三处一律 `.get(..., 0)`
    （最低权威）——曾经第三处写成 `EXTRACTOR_RANK[existing.extractor]`，
    一条脏历史行就能让 KeyError 逃成 500，把整条摄取流水线带挂。

    未知来源判为"最低权威"而不是抛错，语义上也对：证明不了来源的事实在
    冲突裁决里就该让位。
    """
    return (
        max(
            AUTHORITY_RANK.get(existing.source_authority, 0),
            4 if existing.extractor == "xbrl" else 0,
        ),
        FORMAT_RANK.get(existing.source_format, 0),
        EXTRACTOR_RANK.get(existing.extractor, 0),
    )


async def _stored_excluded_groups(session: AsyncSession, document_id: uuid.UUID) -> set[int]:
    """显式修复时从 L1 原块和原表重建排除证据，不把缺少范围当作失效。"""
    from app.facts.extractor import resolve_scopes

    records = list((await session.scalars(select(Table).where(Table.doc_id == document_id))).all())
    if not records:
        return set()
    cells = list(
        (
            await session.scalars(
                select(TableCell).where(TableCell.table_id.in_([t.table_id for t in records]))
            )
        ).all()
    )
    tables = {
        t.table_id: TableData(
            grid=[[None] * t.n_cols for _ in range(t.n_rows)],
            title=t.title,
            ordinal=t.ordinal,
            extractor=t.extractor,
            statement_kind=t.statement_kind,
        )
        for t in records
    }
    for cell in cells:
        tables[cell.table_id].grid[cell.row_idx][cell.col_idx] = cell.norm_text
    blocks = list(
        (
            await session.scalars(
                select(Block).where(Block.doc_id == document_id).order_by(Block.order_index)
            )
        ).all()
    )
    excluded: set[int] = set()
    resolve_scopes(
        list(tables.values()),
        [
            BlockData(
                b.block_type,
                b.order_index,
                text=b.text or "",
                source_table_ordinal=b.source_table_ordinal,
            )
            for b in blocks
        ],
        excluded_groups=excluded,
    )
    return excluded


async def _existing_source_rejection(
    session: AsyncSession, existing: Fact, document_id: uuid.UUID, excluded: set[int]
) -> str | None:
    """只有同文档的持久原始证据明确否定资格，才能越过旧权威度。"""
    source = (
        await session.execute(
            select(Table, TableCell)
            .join(TableCell, TableCell.table_id == Table.table_id)
            .where(TableCell.cell_id == existing.source_cell_id, Table.doc_id == document_id)
        )
    ).first()
    if source is None:
        return None
    table, cell = source
    if table.ordinal in excluded:
        return "原表属于明确排除的担保人／债务人组，不能作为集团完整余额"
    metadata = table.extract_quality
    context = metadata.get("inline_scope_contexts", {}).get(f"{cell.row_idx},{cell.col_idx}")
    row_context = metadata.get("source_metric_contexts", {}).get(str(cell.row_idx))
    label = metadata.get("source_row_labels", {}).get(str(cell.row_idx), "")
    from app.facts.note_durations import EXPENSE_METRICS, expense_source_sign_conflict

    if existing.metric_code in EXPENSE_METRICS:
        visible = parse_number(cell.norm_text if cell.norm_text is not None else cell.raw_text)
        if visible == existing.value_num and expense_source_sign_conflict(
            existing.metric_code,
            visible,
            metadata.get("inline_source_evidence", {})
            .get("cells", {})
            .get(f"{cell.row_idx},{cell.col_idx}", []),
        ):
            return "费用负展示值与原始正绑定冲突"
    # 缺失或损坏的元数据不能证明旧来源失格；不把资格门的“尚未证明”当作反证。
    if (
        not isinstance(label, str)
        or (
            context is not None
            and (not isinstance(context, dict) or not isinstance(context.get("concept"), str))
        )
        or (
            row_context is not None
            and (
                not isinstance(row_context, dict)
                or not all(
                    isinstance(k, str) and isinstance(v, str) for k, v in row_context.items()
                )
            )
        )
    ):
        return None
    interest_conflict = interest_source_conflict(
        existing.metric_code, label, (context or {}).get("concept", "")
    )
    if interest_conflict is not None:
        return interest_conflict
    return debt_source_conflict(
        existing.metric_code, label, (context or {}).get("concept", ""), row_context
    )


async def commit_facts(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    document_id: uuid.UUID,
    candidates: Sequence[FactCandidate],
    revalidate_existing_sources: bool = False,
) -> CommitReport:
    """把候选写入 `facts` / `fact_gaps`。**不 commit**（事务由调用方给）。

    四条规则见模块 docstring。任何一条不满足都不会"部分写入"：
    溯源失败的候选写 gap（`reason` 说明原因），口径不全的写 gap，
    冲突的拒收并留 `chosen_reason`。

    入口先 flush（F-01）：让下面的 SELECT 看见同一事务里上一次调用写的 Fact。
    flush ≠ commit，不破坏"事务由调用方给"的约定。

    `revalidate_existing_sources` 仅用于显式来源修复：从持久原文证明旧来源失格后
    才能按原版本链替换；不信调用者声明，不改变有效来源的优先级。

    没有 `extractor` 参数：抽取器身份是**每条候选自带的**
    （`FactCandidate.extractor`），同一批次里规则候选与 LLM 候选本来就会混在
    一起。早先版本收了一个 `extractor` 入参却从没读过，调用方照它传反而会
    以为"这批候选都是这个抽取器抽的"——删掉比留着一个撒谎的参数安全。
    """
    report = CommitReport()
    await session.flush()
    # 同批次内的已写身份 → 先到者的值。**必须有这个字典**：候选里同指标同期间
    # 同口径可以出现多次（实测 aapl 的 `Net sales Products` 与 `Net sales Services`
    # 都匹配 `net_sales`），而基于 SELECT 的冲突检查看不到"还没插入的行"——
    # 只查库会让同一 executemany 里的两条撞唯一索引，整批回滚。先写内存字典
    # （顺带记下值，供 P2-3 分辨同值重复与真冲突），再查库兜底。
    # 值类型带 None 是类型检查的折中：走到这里的候选都过了 is_complete()，
    # value 必然非空；mypy 推不出去，写 `Decimal | None` 比加不可达分支干净。
    seen: dict[tuple[object, ...], Decimal | None] = {}
    # gap 写入走统一记录器（自然键去重，F-02/F-07）：本批内同一 (label, reason,
    # table, row) 只落一行，跨调用（同事务重跑 / 多次 commit）也不翻倍。
    add_gap = await _gap_writer(session, entity_id=entity_id, document_id=document_id)

    sources = await _load_sources(
        session, document_id=document_id, ordinals={c.source_table_ordinal for c in candidates}
    )
    source_metadata = {
        ordinal: (extractor, dict(quality))
        for ordinal, extractor, quality in (
            await session.execute(
                select(Table.ordinal, Table.extractor, Table.extract_quality).where(
                    Table.doc_id == document_id,
                    Table.ordinal.in_({c.source_table_ordinal for c in candidates}),
                )
            )
        ).all()
    }
    note_tables = await _load_note_tables(session, document_id, set(source_metadata))
    document = await session.get(Document, document_id) if note_tables else None
    entity = await session.get(Entity, entity_id) if note_tables else None
    from app.facts.note_fees_esef import ESEF_SCHEMAS

    entity_identifier = None
    if any(
        t.inline_source_evidence and t.inline_source_evidence.schema_version in ESEF_SCHEMAS
        for t in note_tables.values()
    ):
        from app.db.models.fact_jobs import EntityIdentifier

        identifiers = list(
            (
                await session.scalars(
                    select(EntityIdentifier).where(
                        EntityIdentifier.entity_id == entity_id, EntityIdentifier.namespace == "lei"
                    )
                )
            ).all()
        )
        if len(identifiers) == 1:
            entity_identifier = (identifiers[0].namespace, identifiers[0].value)
    excluded_groups = (
        await _stored_excluded_groups(session, document_id)
        if revalidate_existing_sources
        else set()
    )
    ordered = sorted(candidates, key=candidate_order_key)
    for candidate in ordered:
        # 规则 1：口径不全 → gaps，不写 facts
        if not candidate.is_complete():
            if add_gap(
                label=candidate.label,
                reason=f"口径不全：缺 {'/'.join(candidate.missing())}",
                table_ordinal=candidate.source_table_ordinal,
                row=candidate.source_cell[0] if candidate.source_cell else None,
                metric_code=candidate.metric_code,
                missing_fields=list(candidate.missing()),
            ):
                report.gaps += 1
            continue

        # 规则 1b（F-06）：来源标记未给 → gaps，不猜。
        # `period_precision` / `unit_source` 是 FactCandidate 的显式字段
        # （修复前 committer 用 confidence<0.8 推导，一个数决定两个语义）。
        # 通道 A 两个都填；外部候选（测试 / 未来的通道 B）忘了给就进 gaps ——
        # 落库列 NOT NULL，猜一个值比缺口更危险。
        if candidate.period_precision is None or candidate.unit_source is None:
            missing = [
                name
                for name, value in (
                    ("period_precision", candidate.period_precision),
                    ("unit_source", candidate.unit_source),
                )
                if value is None
            ]
            if add_gap(
                label=candidate.label,
                reason=f"来源标记缺失：{'/'.join(missing)}",
                table_ordinal=candidate.source_table_ordinal,
                row=candidate.source_cell[0] if candidate.source_cell else None,
                metric_code=candidate.metric_code,
                missing_fields=missing,
            ):
                report.gaps += 1
            continue

        # 规则 2：溯源解析不到 → gaps，不写 facts
        # `source_cell` 在这里必然非空（`is_complete()` 在上一条规则拦过）。
        # 绑到局部变量 + 显式断言：既给类型检查器锚点，也守住"绕过 Committer
        # 直调 commit_facts"时的 fail-loud（坐标为空的事实不可信，I5）。
        source_cell = candidate.source_cell
        if source_cell is None:  # pragma: no cover - is_complete() 已拦截
            raise ValueError(
                f"{candidate.metric_code} 的 source_cell 未解析却被提交（is_complete 应已拦截）"
            )
        resolved = sources.get((candidate.source_table_ordinal, *source_cell))
        cell_id = resolved[0].cell_id if resolved is not None else None
        if cell_id is None:
            if add_gap(
                label=candidate.label,
                reason="溯源失败：库中找不到对应的 table_cells 行",
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_cell"],
            ):
                report.unresolved_cells += 1
                report.gaps += 1
            continue

        if resolved is None:  # pragma: no cover - 上面的来源缺口已拦截
            raise ValueError("源格未解析")
        cell, source_chunk_id = resolved
        note_value = None
        if candidate.source_table_ordinal in note_tables:
            from app.facts.note_banking import BANKING_METRICS
            from app.facts.note_cashflows import CASH_FLOW_METRICS
            from app.facts.note_debt import DEBT_METRICS
            from app.facts.note_durations import DURATION_METRICS, EXPENSE_METRICS
            from app.facts.note_investments import INVESTMENT_METRICS
            from app.facts.note_semantics import note_candidate_reason

            reason = note_candidate_reason(
                note_tables[candidate.source_table_ordinal],
                candidate,
                entity_cik=entity.cik if entity is not None else None,
                entity_identifier=entity_identifier,
                source_hash=document.file_hash if document is not None else None,
            )
            if reason is not None:
                if add_gap(
                    label=candidate.label,
                    reason=f"note-v1:{reason};col={source_cell[1]}",
                    table_ordinal=candidate.source_table_ordinal,
                    row=source_cell[0],
                    metric_code=candidate.metric_code,
                    missing_fields=["note_source"],
                ):
                    report.gaps += 1
                continue
        if candidate.source_table_ordinal in excluded_groups:
            if add_gap(
                label=candidate.label,
                reason="原表属于明确排除的担保人／债务人组",
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_scope"],
            ):
                report.gaps += 1
            continue
        source_extractor, metadata = source_metadata.get(candidate.source_table_ordinal, (None, {}))
        if candidate.source_table_ordinal not in note_tables and (
            reason := fee_statement_source_reason(
                candidate.metric_code,
                source_extractor,
                metadata.get("fee_statement_authority", metadata.get("note_origin_authority")),
            )
        ):
            if add_gap(
                label=candidate.label,
                reason=reason,
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_authority"],
            ):
                report.gaps += 1
            continue
        column_role = metadata.get("source_column_roles", {}).get(str(source_cell[1]))
        if column_role == "note_reference" or (
            column_role == "entity_subset" and candidate.scope == Scope.CONSOLIDATED
        ):
            if add_gap(
                label=candidate.label,
                reason="来源列为附注编号或实体组成列，不能写作集团金额",
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_column_role"],
            ):
                report.gaps += 1
            continue
        context = metadata.get("inline_scope_contexts", {}).get(
            f"{source_cell[0]},{source_cell[1]}"
        )
        source_scope_error = stored_context_scope_reason(context, candidate.scope)
        if source_scope_error is not None:
            if add_gap(
                label=candidate.label,
                reason=source_scope_error,
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_scope"],
            ):
                report.gaps += 1
            continue
        metric_context = metadata.get("source_metric_contexts", {}).get(str(source_cell[0]))
        if candidate.source_table_ordinal in note_tables:
            from app.facts.note_maturities import METRIC_MATURITIES
            from app.facts.note_semantics import qualify_note

            if (
                candidate.metric_code in METRIC_MATURITIES
                or candidate.metric_code in INVESTMENT_METRICS
                or candidate.metric_code in DEBT_METRICS
                or candidate.metric_code in DURATION_METRICS
                or candidate.metric_code in CASH_FLOW_METRICS
                or candidate.metric_code in BANKING_METRICS
                or candidate.metric_code in FEE_METRICS
            ):
                # 普通主表行层级可能没有 Current/Noncurrent 的附注主题。
                # 仅从刚通过完整源证据复查的原格重建口径，不信候选自报标签。
                note_value, _ = qualify_note(
                    note_tables[candidate.source_table_ordinal], *source_cell
                )
                if note_value is not None:
                    metric_context = {**(metric_context or {})}
                    if note_value.metric_code in METRIC_MATURITIES:
                        metric_context["maturity"] = METRIC_MATURITIES[note_value.metric_code]
                    elif note_value.metric_code in BANKING_METRICS:
                        metric_context["banking_boundary"] = note_value.metric_code
                    elif note_value.metric_code in DEBT_METRICS:
                        metric_context["debt_boundary"] = note_value.metric_code
                    elif note_value.metric_code in INVESTMENT_METRICS:
                        metric_context["investment_boundary"] = note_value.metric_code
                        if metric_context.get("subset") == "fair_value":
                            # 完整分类列已用同原件主表证明；行名的资产合计不改变列的事实身份。
                            metric_context.pop("subset")
        semantic_error = stored_metric_source_reason(
            ANNUAL_COMPARISON_BASE.get(candidate.metric_code, candidate.metric_code),
            metadata.get("source_row_labels", {}).get(str(source_cell[0])),
            context,
            metric_context,
        )
        if semantic_error is not None:
            if add_gap(
                label=candidate.label,
                reason=semantic_error,
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_metric"],
            ):
                report.gaps += 1
            continue
        source_value = parse_number(cell.norm_text if cell.norm_text is not None else cell.raw_text)
        if source_value is None and note_value is not None and note_value.value == 0:
            # 可见 dash 与官方 fixed-zero 已由持久原始绑定复查，不能默认为任意空值补零。
            source_value = Decimal(0)
        original_source_value = source_value
        if candidate.source_table_ordinal not in note_tables:
            from app.facts.note_durations import expense_source_sign_conflict

            if expense_source_sign_conflict(
                candidate.metric_code,
                source_value,
                metadata.get("inline_source_evidence", {})
                .get("cells", {})
                .get(f"{source_cell[0]},{source_cell[1]}", []),
            ):
                if add_gap(
                    label=candidate.label,
                    reason="费用负展示值与原始正绑定冲突",
                    table_ordinal=candidate.source_table_ordinal,
                    row=source_cell[0],
                    metric_code=candidate.metric_code,
                    missing_fields=["source_value"],
                ):
                    report.gaps += 1
                continue
        if (
            note_value is not None
            and note_value.metric_code
            in {
                "long_term_debt_current",
                "short_term_borrowings",
                FEE_EXPENSE_METRIC,
                *EXPENSE_METRICS,
            }
            and source_value is not None
            and source_value < 0
            and note_value.value == -source_value
        ):
            # 原始正绑定及借款分类/完整年度费用减项已由持久资格重建。
            source_value = note_value.value
        if (
            source_value is None
            or not source_value.is_finite()
            or source_value != candidate.value
            or (cell.value_num is not None and cell.value_num != original_source_value)
        ):
            if add_gap(
                label=candidate.label,
                reason="源格值不一致或源格非数值：拒收候选",
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_value"],
            ):
                report.gaps += 1
            continue
        if source_chunk_id is None:
            if add_gap(
                label=candidate.label,
                reason="溯源失败：库中找不到对应的 row chunk",
                table_ordinal=candidate.source_table_ordinal,
                row=source_cell[0],
                metric_code=candidate.metric_code,
                missing_fields=["source_chunk"],
            ):
                report.unresolved_cells += 1
                report.gaps += 1
            continue

        # 规则 3：冲突 → 拒收并留痕，不覆盖。先查**本批已写**，再查库。
        # P2-3：同身份撞车时先比**值** —— 完全一致记 `duplicates`（同值重复，
        # 主表与 Selected 数据小节各出现一次的同一事实），不一致才是
        # `rejected_conflicts`（同名不同数）。混记账会让"冲突"这个指标虚高
        # （实测 468 条富余候选里 105 条同值），也会埋掉真冲突。
        identity = candidate.identity
        prior_value = seen.get(identity)
        if prior_value is not None:
            if candidate.value == prior_value:
                report.duplicates += 1
                report.duplicate_details.append(
                    f"{candidate.metric_code} {candidate.period_end} {candidate.label!r}："
                    f"同批同值重复，保留先到者"
                )
            else:
                report.rejected_conflicts += 1
                report.conflict_details.append(
                    f"{candidate.metric_code} {candidate.period_end} {candidate.label!r}："
                    f"同批已有同口径事实（值 {prior_value} ≠ {candidate.value}），保留先到者"
                )
                if add_gap(
                    label=candidate.label,
                    reason=_CONFLICT_GAP_REASON,
                    table_ordinal=candidate.source_table_ordinal,
                    row=source_cell[0],
                    metric_code=candidate.metric_code,
                    missing_fields=[],
                ):
                    report.gaps += 1
            continue

        existing = (
            await session.execute(_existing_fact_query(entity_id=entity_id, candidate=candidate))
        ).scalar_one_or_none()
        existing_source_error = None
        if existing is not None:
            if (existing.currency, existing.period_type, existing.period_start) != (
                candidate.currency,
                candidate.period_type.value if candidate.period_type else None,
                candidate.period_start,
            ):
                report.rejected_conflicts += 1
                if add_gap(
                    label=candidate.label,
                    reason="同身份口径冲突：币种/期间类型/起点不同",
                    table_ordinal=candidate.source_table_ordinal,
                    row=source_cell[0],
                    metric_code=candidate.metric_code,
                    missing_fields=[],
                ):
                    report.gaps += 1
                continue
            if revalidate_existing_sources:
                existing_source_error = await _existing_source_rejection(
                    session, existing, document_id, excluded_groups
                )
            old_rank = _existing_rank(existing)
            if (
                existing_source_error is None
                and existing.value_num == candidate.value
                and candidate_rank(candidate) <= old_rank
            ):
                if (
                    candidate.xbrl_agreement is Agreement.MISMATCH
                    and existing.source_cell_id == cell_id
                    and existing.unit == candidate.unit
                    and existing.scale == candidate.scale
                ):
                    # Keep the existing identity and provenance while withdrawing
                    # the numeric answer after the same source is revalidated.
                    existing.xbrl_agreement = Agreement.MISMATCH.value
                report.duplicates += 1
                report.duplicate_details.append(
                    f"{candidate.metric_code} {candidate.period_end} {candidate.label!r}："
                    f"库内已有同值事实，保留先到者"
                )
                continue
            if existing_source_error is None and candidate_rank(candidate) <= old_rank:
                reason = _CONFLICT_GAP_REASON
                existing.chosen_reason = reason
                report.conflict_details.append(f"{candidate.metric_code}: {reason}")
                report.rejected_conflicts += 1
                if add_gap(
                    label=candidate.label,
                    reason=reason,
                    table_ordinal=candidate.source_table_ordinal,
                    row=source_cell[0],
                    metric_code=candidate.metric_code,
                    missing_fields=[],
                ):
                    report.gaps += 1
                continue

        seen[identity] = candidate.value
        new_fact = Fact(
            fact_id=uuid.uuid4(),
            entity_id=entity_id,
            metric_code=candidate.metric_code,
            scope=candidate.scope.value if candidate.scope else Scope.CONSOLIDATED.value,
            period_type=(
                candidate.period_type.value
                if candidate.period_type
                else PeriodType.POINT_IN_TIME.value
            ),
            period_end=candidate.period_end,
            period_start=candidate.period_start,
            unit=candidate.unit,
            scale=candidate.scale,
            currency=candidate.currency,
            value_num=candidate.value,
            source_cell_id=cell_id,
            source_chunk_id=source_chunk_id,
            source_table_ordinal=candidate.source_table_ordinal,
            source_row=source_cell[0],
            source_col=source_cell[1],
            label=candidate.label,
            extractor=candidate.extractor.value,
            confidence=candidate.confidence,
            source_authority=candidate.source_authority,
            source_format=candidate.source_format,
            xbrl_agreement=candidate.xbrl_agreement.value,
            # F-06：候选显式给的来源标记直写（规则 1b 已保证非 None）。
            # 修复前这里是 `unit_source=("inherited" if confidence<0.8 ...)`、
            # `period_precision=("year" if confidence<0.8 ...)` —— 一个阈值
            # 同时决定两个语义字段，通道 B 一降 confidence 两个一起错。
            unit_source=candidate.unit_source.value,
            period_precision=candidate.period_precision.value,
        )
        if existing is not None:
            new_fact.superseded_by = existing.fact_id
            new_fact.chosen_reason = (
                f"原来源资格复核失效：{existing_source_error}；旧行保留在版本链"
                if existing_source_error
                else AUTHORITY_REPLACEMENT_REASON
            )
            session.add(new_fact)
            await session.flush()
            existing.superseded_by = new_fact.fact_id
            await session.flush()
            new_fact.superseded_by = None
            await session.flush()
            report.superseded += 1
        else:
            session.add(new_fact)
        report.written += 1

    return report


async def _load_note_tables(
    session: AsyncSession, document_id: uuid.UUID, ordinals: set[int]
) -> dict[int, TableData]:
    records = list(
        (
            await session.scalars(
                select(Table).where(
                    Table.doc_id == document_id,
                    Table.ordinal.in_(ordinals),
                    Table.statement_kind == StatementKind.OTHER,
                )
            )
        ).all()
    )
    if not records:
        return {}
    cells = list(
        (
            await session.scalars(
                select(TableCell).where(TableCell.table_id.in_([t.table_id for t in records]))
            )
        ).all()
    )
    restored = {}
    for table in records:
        grid: list[list[str | None]] = [[None] * table.n_cols for _ in range(table.n_rows)]
        spans = {}
        raw_overrides = {}
        for cell in cells:
            if cell.table_id == table.table_id:
                grid[cell.row_idx][cell.col_idx] = cell.norm_text
                if cell.raw_text is not None and cell.raw_text != cell.norm_text:
                    raw_overrides[cell.row_idx, cell.col_idx] = cell.raw_text
                if cell.row_span > 1 or cell.col_span > 1:
                    spans[cell.row_idx, cell.col_idx] = (cell.row_span, cell.col_span)
        evidence = table.extract_quality.get("inline_source_evidence")
        parsed_evidence = None
        if isinstance(evidence, dict):
            fields = dict(evidence)
            fields["cells"] = {
                tuple(map(int, key.split(","))): value for key, value in fields["cells"].items()
            }
            parsed_evidence = InlineSourceEvidence(**fields)
        restored[table.ordinal] = TableData(
            grid=grid,
            raw_overrides=raw_overrides,
            spans=spans,
            title=table.title,
            ordinal=table.ordinal,
            header_rows=table.header_rows,
            extractor=table.extractor,
            statement_kind=table.statement_kind,
            unit=table.unit,
            scale=table.scale,
            currency=table.currency,
            unit_source=table.extract_quality.get("note_unit_source", ""),
            source_authority=table.extract_quality.get("note_origin_authority", "unknown"),
            inline_source_evidence=parsed_evidence,
        )
    return restored


async def _gap_writer(
    session: AsyncSession, *, entity_id: uuid.UUID, document_id: uuid.UUID
) -> Callable[..., bool]:
    """造一个"只补不删"的 `fact_gaps` 记录器（F-02/F-07 共用）。

    自然键 = (label, reason, source_table_ordinal, source_row)。`fact_gaps`
    没有唯一约束，重跑同一文档会把同一行缺口再插一遍（F-07 实测：同一不全
    候选提交两次 → 2 行）；这里查一次已有键、只补缺口。不用 delete+insert ——
    那会误伤别的写入方留下的行。
    """
    await session.flush()
    # 同主体的事实与缺口裁决串行，防止并发先查后写撞唯一索引或重复记缺口。
    await session.execute(
        select(Entity.entity_id).where(Entity.entity_id == entity_id).with_for_update()
    )
    existing = {
        (
            row[0],
            _CONFLICT_GAP_REASON if row[1] in _LEGACY_CONFLICT_REASONS else row[1],
            row[2],
            row[3],
        )
        for row in (
            await session.execute(
                select(
                    FactGap.label,
                    FactGap.reason,
                    FactGap.source_table_ordinal,
                    FactGap.source_row,
                ).where(
                    FactGap.entity_id == entity_id,
                    FactGap.document_id == document_id,
                )
            )
        ).all()
    }

    def add(
        *,
        label: str,
        reason: str,
        table_ordinal: int,
        row: int | None,
        metric_code: str | None = None,
        missing_fields: list[str],
    ) -> bool:
        key = (label, reason, table_ordinal, row)
        if key in existing:
            return False
        existing.add(key)
        session.add(
            FactGap(
                entity_id=entity_id,
                document_id=document_id,
                metric_code=metric_code,
                label=label,
                reason=reason,
                missing_fields=missing_fields,
                source_table_ordinal=table_ordinal,
                source_row=row,
            )
        )
        return True

    return add


async def record_extraction_gaps(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    document_id: uuid.UUID,
    gaps: Sequence[ExtractionGap],
) -> int:
    """把**抽取层**缺口写进 `fact_gaps`（F-02：ARCHITECTURE §5.3 的诊断承诺）。

    与 `commit_facts` 写的几类 gap（口径不全 / 来源标记缺失 / 溯源失败）分工：
    这里落的是"这个行/表根本没产出候选"的缺口 —— 标签未匹配到指标、指标与报表
    类型不符、期间列未识别、行内无可归属期间的数值、other 表不抽。它们在抽出
    候选之前就注定产不出事实，`commit_facts` 看不到它们；在 F-02 修复前它们全部
    留在 `extract_facts` 调用方的 `_gaps` 里被丢掉，`fact_gaps` 只剩 committer
    路径（实测 aapl-10k：抽取 121 条缺口 → 落库 0 条）。

    幂等按自然键"只补不删"（与 `commit_facts` 的 gap 路径同一套记录器），
    重跑同一文档不会翻倍。
    """
    if not gaps:
        return 0
    add = await _gap_writer(session, entity_id=entity_id, document_id=document_id)
    written = 0
    for gap in gaps:
        if add(
            label=gap.label,
            reason=gap.reason,
            table_ordinal=gap.table_ordinal,
            row=gap.row,
            metric_code=None,
            missing_fields=[],
        ):
            written += 1
    return written


__all__ = [
    "CommitReport",
    "commit_facts",
    "record_extraction_gaps",
    "seed_metric_dict",
]
