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
4. **单位来源不分** —— `unit_source` 区分"表头自带"与"继承来的"（TODO 5.6 的遗留项），
   不然后者无法在 P2 的冲突消解里降权。

## 事务边界

与 `app/ingest/store.py` 的既定约定一致：**Committer 不 commit，事务由调用方给**。
落库幂等由唯一索引 + 冲突裁决保证（重跑同一份文档不会翻倍，也不会改已有事实）。
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.facts import Fact, FactGap, MetricDict
from app.facts.models import ExtractorKind, FactCandidate, PeriodType, Scope

# 冲突消解优先级（ARCHITECTURE §5.3）：XBRL / 官方数据 > 审计后报表 > 附注明细 > MD&A。
# 现在只会用到 rule / xbrl 两档，llm 留位（通道 B 未实现）。
_EXTRACTOR_RANK: dict[str, int] = {
    "xbrl": 3,
    "rule": 2,
    "llm": 1,
}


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
    rejected_conflicts: int = 0
    duplicates: int = 0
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

    existing = set((await session.execute(select(MetricDict.code))).scalars().all())
    rows = []
    for metric in all_metrics():
        if metric.code in existing:
            continue
        rows.append(
            MetricDict(
                code=metric.code,
                name_cn=metric.name_cn,
                name_en=metric.name_en,
                statement=metric.statement.value,
                period_type=metric.period_type.value,
                aliases=list(metric.aliases),
                is_computed=metric.is_computed,
                calc_formula=metric.calc_formula,
            )
        )
    if rows:
        session.add_all(rows)
    return len(rows)


async def _resolve_source_cell(
    session: AsyncSession, *, document_id: uuid.UUID, table_ordinal: int, row: int, col: int
) -> uuid.UUID | None:
    """`(表 ordinal, row, col)` → `table_cells.cell_id`。

    两步：`tables` 按 (doc_id, ordinal) 定位，再按 (table_id, row_idx, col_idx)
    定位单元格。**任一步落空就返回 None** —— Committer 据此拒绝该候选。
    """
    from app.db.models.ingest import Table, TableCell

    table_id = (
        await session.execute(
            select(Table.table_id).where(
                Table.doc_id == document_id, Table.ordinal == table_ordinal
            )
        )
    ).scalar_one_or_none()
    if table_id is None:
        return None
    return (
        await session.execute(
            select(TableCell.cell_id).where(
                TableCell.table_id == table_id,
                TableCell.row_idx == row,
                TableCell.col_idx == col,
            )
        )
    ).scalar_one_or_none()


def _existing_fact_query(*, entity_id: uuid.UUID, candidate: FactCandidate) -> Select[tuple[Fact]]:
    """按唯一索引的口径找已存在的事实（冲突裁决用）。

    `scope` 为 None 时不进 where 条件：这里只可能被 `is_complete()` 为真的
    候选调用（scope 必然已解析），但类型上仍然是可空的 —— 显式窄化而不是
    让 `None` 流进 `where()`（mypy 抓住的正是这个）。
    """
    conditions = [
        Fact.entity_id == entity_id,
        Fact.metric_code == candidate.metric_code,
        Fact.period_end == candidate.period_end,
        Fact.unit == candidate.unit,
        Fact.scale == candidate.scale,
    ]
    if candidate.scope is not None:
        conditions.append(Fact.scope == candidate.scope.value)
    return select(Fact).where(*conditions)


async def commit_facts(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    document_id: uuid.UUID,
    candidates: Sequence[FactCandidate],
    extractor: ExtractorKind = ExtractorKind.RULE,
) -> CommitReport:
    """把候选写入 `facts` / `fact_gaps`。**不 commit**（事务由调用方给）。

    四条规则见模块 docstring。任何一条不满足都不会"部分写入"：
    溯源失败的候选写 gap（`reason` 说明原因），口径不全的写 gap，
    冲突的拒收并留 `chosen_reason`。
    """
    report = CommitReport()
    # 同批次内的已写身份 → 先到者的值。**必须有这个字典**：候选里同指标同期间
    # 同口径可以出现多次（实测 aapl 的 `Net sales Products` 与 `Net sales Services`
    # 都匹配 `net_sales`），而基于 SELECT 的冲突检查看不到"还没插入的行"——
    # 只查库会让同一 executemany 里的两条撞唯一索引，整批回滚。先写内存字典
    # （顺带记下值，供 P2-3 分辨同值重复与真冲突），再查库兜底。
    # 值类型带 None 是类型检查的折中：走到这里的候选都过了 is_complete()，
    # value 必然非空；mypy 推不出去，写 `Decimal | None` 比加不可达分支干净。
    seen: dict[tuple[str, object, str, str, int], Decimal | None] = {}

    for candidate in candidates:
        # 规则 1：口径不全 → gaps，不写 facts
        if not candidate.is_complete():
            session.add(
                FactGap(
                    entity_id=entity_id,
                    document_id=document_id,
                    metric_code=candidate.metric_code,
                    label=candidate.label,
                    reason=f"口径不全：缺 {'/'.join(candidate.missing())}",
                    missing_fields=list(candidate.missing()),
                    source_table_ordinal=candidate.source_table_ordinal,
                    source_row=candidate.source_cell[0] if candidate.source_cell else None,
                )
            )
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
        cell_id = await _resolve_source_cell(
            session,
            document_id=document_id,
            table_ordinal=candidate.source_table_ordinal,
            row=source_cell[0],
            col=source_cell[1],
        )
        if cell_id is None:
            session.add(
                FactGap(
                    entity_id=entity_id,
                    document_id=document_id,
                    metric_code=candidate.metric_code,
                    label=candidate.label,
                    reason="溯源失败：库中找不到对应的 table_cells 行",
                    missing_fields=["source_cell"],
                    source_table_ordinal=candidate.source_table_ordinal,
                    source_row=source_cell[0],
                )
            )
            report.unresolved_cells += 1
            continue

        # 规则 3：冲突 → 拒收并留痕，不覆盖。先查**本批已写**，再查库。
        # P2-3：同身份撞车时先比**值** —— 完全一致记 `duplicates`（同值重复，
        # 主表与 Selected 数据小节各出现一次的同一事实），不一致才是
        # `rejected_conflicts`（同名不同数）。混记账会让"冲突"这个指标虚高
        # （实测 468 条富余候选里 105 条同值），也会埋掉真冲突。
        identity = (
            candidate.metric_code,
            candidate.period_end,
            candidate.scope.value if candidate.scope else Scope.CONSOLIDATED.value,
            candidate.unit or "",
            candidate.scale or 0,
        )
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
            continue

        existing = (
            await session.execute(_existing_fact_query(entity_id=entity_id, candidate=candidate))
        ).scalar_one_or_none()
        if existing is not None:
            if existing.value_num == candidate.value:
                report.duplicates += 1
                report.duplicate_details.append(
                    f"{candidate.metric_code} {candidate.period_end} {candidate.label!r}："
                    f"库内已有同值事实，保留先到者"
                )
                continue
            new_rank = _EXTRACTOR_RANK[candidate.extractor.value]
            old_rank = _EXTRACTOR_RANK[existing.extractor]
            if new_rank > old_rank:
                report.conflict_details.append(
                    f"{candidate.metric_code} {candidate.period_end}: 保留 {existing.extractor}"
                    f"（候选 {candidate.extractor.value} 优先级更低）"
                )
            report.rejected_conflicts += 1
            continue

        seen[identity] = candidate.value
        session.add(
            Fact(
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
                source_table_ordinal=candidate.source_table_ordinal,
                source_row=source_cell[0],
                source_col=source_cell[1],
                label=candidate.label,
                extractor=candidate.extractor.value,
                confidence=candidate.confidence,
                unit_source=("inherited" if _is_inherited(candidate) else "table"),
                period_precision=("year" if candidate.confidence < Decimal("0.8") else "exact"),
            )
        )
        report.written += 1

    return report


def _is_inherited(candidate: FactCandidate) -> bool:
    """这个单位是继承来的吗。

    临时判据（P2 完整方案见 ADR-0021 §2）：`unit_source` 要做成显式字段，
    但现在 `FactCandidate` 还没有它，先用"置信度 < 0.8"——继承路径必然伴随
    `precision=year` 而置信度降到 0.7。**这是权宜之计，已在 TODO 5.6 记录**。
    """
    return candidate.confidence < Decimal("0.8")


__all__ = ["CommitReport", "commit_facts", "seed_metric_dict"]
