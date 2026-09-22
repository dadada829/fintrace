"""P2 事实层：通道 A —— 确定性规则抽取（`extractor.py`）。

## 为什么先做规则通道（ADR-0011：确定性核心，LLM 外壳）

通道 B（LLM 结构化输出）留着，但**数字不能由它独断**：同一份报表两次调用可能给出
不同结果，而事实层要求可复现、可逐格溯源。所以 A 先行、B 只补 A 覆盖不到的行，
冲突时以 A / 交叉验证为准并记 `chosen_reason`（ARCHITECTURE §5.3）。

## 抽取算法（对单张表）

1. `detect_period_columns` 找出各列对应的 `period_end`（见 `calendar.py` 的行分行形态）；
2. 标签列 = 第一列（实测三大表的科目名都在第 0 列；`Current assets:` 这种**小节标签**
   用 `section` 变量往后带，拼进匹配文本）；
3. 对每个数据行：整标签优先精确命中指标；命中后取该行**第一个能 parse 出数字、
   且其列有期间**的格子作为值，并记下 `(row, col)` 供溯源；
4. 口径：`unit` / `scale` / `currency` 取表级（TODO 5.6 的继承已在这之前跑完）；
   `scope` 由 `resolve_scopes` 按阅读顺序解析（见下）；
   `period_type` 按报表类型给（`default_period_type`）。

## scope 为什么不能只看表内（实测）

10 份 SEC 申报的三大表里**一处 scope 措辞都没有**：合并口径写在注册主体的介绍句里
（GS："The Goldman Sachs Group, Inc. (the parent company) ... together with its
consolidated subsidiaries"），而 BABA 的母公司单体报表口径写在**它前面的小节标题**上
（"Parent company only condensed financial information"）。所以 scope 的两个来源按优先级：

1. 表自己的标题 / 前几行标签（最具体）；
2. 阅读顺序上最近的、带口径措辞的小节标题（往后传给该节的表）；
3. 文档级回退：注册主体被描述为"母公司 + 合并子公司" → 报表是合并口径。
4. 都没有 → None，进 `fact_gaps`。**绝不默认合并** —— 猜错的 scope 会让母公司单体
   数字冒充合并口径（2026-09-20 实测 GS 的母公司片真的被排到过第 27 名）。

## 明知的边界（进 fact_gaps，不猜）

- **每股收益**：`Diluted` / `Basic` 单独一行、`earnings per share` 在下一行 ——
  竖着拆行（TODO 5.7 的形态 (b)）。现在这类行的标签拼不出完整指标名 → 进 gaps；
  等评测集给出"必须覆盖多少 EPS 行"的判据再决定是否加跨行拼接。
- **附注表 / 分部表**（`statement_kind == other`）：期间列形态未验证，本通道不抽。
- **同一指标多行**（如不同币种的两行）：都产出，靠 scope / period / unit 区分，
  冲突消解交给 Facts Committer。
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.facts.calendar import ColumnPeriod, detect_period_columns
from app.facts.metric_dict import MetricDef, match_metric
from app.facts.models import FactCandidate, Scope, default_period_type
from app.ingest.models import BlockData, BlockKind, TableData
from app.ingest.normalize import is_blank, parse_number

# scope 的显式措辞。**只有显式出现才判定**，否则逐级回退（见模块 docstring）。
# 顺序有意义：`parent company only` 必须先于 `parent company` 检查 ——
# BABA 的原句是 "Parent company only condensed financial information"，
# 两条都命中，但 "only" 那个才是这一节的真实口径。
_PARENT_MARKERS: tuple[str, ...] = (
    "parent company only",
    "parent-only",
    "parent company",
    "母公司",
    "本部",
)
_CONSOLIDATED_MARKERS: tuple[str, ...] = ("consolidated", "合并")
# 注册主体级别的口径声明。SEC 申报 Item 1 的第一句就是这个形态。
_REGISTRANT_GROUP_RE = re.compile(
    r"parent company[^.。]{0,160}consolidated subsidiar|"
    r"consolidated subsidiar[^.。]{0,160}parent company",
    re.I,
)

_SCOPE_BLOCKS = frozenset({BlockKind.TITLE, BlockKind.PARA})


def detect_scope(*texts: str | None) -> Scope | None:
    """从标题/标签里判 scope。没有显式措辞返回 None（不猜）。"""
    joined = " ".join(t for t in texts if t).lower()
    if not joined:
        return None
    for marker in _PARENT_MARKERS:
        if marker in joined:
            return Scope.PARENT
    for marker in _CONSOLIDATED_MARKERS:
        if marker in joined:
            return Scope.CONSOLIDATED
    return None


def detect_document_scope(blocks: Iterable[BlockData]) -> Scope | None:
    """文档级口径回退：注册主体被描述为"母公司 + 合并子公司" → 其报表是合并口径。

    这是**有依据的回退**而不是猜：这句话在 SEC 申报 Item 1 的第一句
    （GS 实测原文见模块 docstring）。找不到 → None，绝不默认合并。
    """
    for block in blocks:
        if _REGISTRANT_GROUP_RE.search(block.text or ""):
            return Scope.CONSOLIDATED
    return None


def resolve_scopes(tables: Iterable[TableData], blocks: Iterable[BlockData]) -> dict[int, Scope]:
    """阅读顺序上解析每张表的 scope：`{table.ordinal: Scope}`。

    与 TODO 5.6 单位继承同一套机制（TABLE 块下标 ↔ `TableData.ordinal`）。
    **小节口径往后传**：BABA 的 "Parent company only condensed financial information"
    小节标题之后的所有表都是母公司口径，直到下一个小节标题改变它。
    找不到的表**不出现在返回值里**（调用方按缺失处理，不猜）。
    """
    table_list = list(tables)
    by_ordinal = {table.ordinal: table for table in table_list}
    if not by_ordinal:
        return {}

    document_scope = detect_document_scope(blocks)
    resolved: dict[int, Scope] = {}

    # 第一趟：表自己的显式措辞（最具体，优先于一切回退）
    for table in table_list:
        own = detect_scope(table.title, table.grid[0][0] if table.grid and table.grid[0] else "")
        if own is not None:
            resolved[table.ordinal] = own

    # 第二趟：阅读顺序上的小节措辞 + 文档级回退，只补第一趟没定的
    section_scope: Scope | None = None
    table_block_index = 0
    for block in blocks:
        if block.block_type is BlockKind.TABLE:
            ordinal = table_block_index
            table_block_index += 1
            if ordinal not in by_ordinal or ordinal in resolved:
                continue
            chosen = section_scope or document_scope
            if chosen is not None:
                resolved[ordinal] = chosen
            continue
        if block.block_type in _SCOPE_BLOCKS:
            # 注册主体的介绍句**不是小节标题**：`The Goldman Sachs Group, Inc.
            # (the parent company) ... together with its consolidated subsidiaries`
            # 既含 parent company 又含 consolidated subsidiaries，`detect_scope` 会按
            # 前者返回 PARENT，于是整份文档的报表都被标成母公司口径（实测踩到）。
            # 这句话的语义由 `detect_document_scope` 单独判定（合并），这里跳过。
            if _REGISTRANT_GROUP_RE.search(block.text or ""):
                continue
            marker = detect_scope(block.text)
            if marker is not None:
                section_scope = marker
    return resolved


@dataclass(frozen=True)
class ExtractionResult:
    """一张表的抽取结果。`gaps` 记下"为什么没抽出来"，便于按类型统计。"""

    table_ordinal: int
    statement_kind: str
    candidates: tuple[FactCandidate, ...]
    gaps: tuple[tuple[str, str], ...]  # (label, reason)


def _value_cells_by_period(
    row: list[str | None],
    periods: dict[int, ColumnPeriod],
    *,
    start_col: int,
) -> dict[ColumnPeriod, tuple[tuple[int, int], Decimal]]:
    """一行里**每个期间组各取第一个**可解析的值格。

    为什么不能只取第一格：三大表的每个数据行都跨多个期间（`Total revenue` 同时有
    FY2025 与 FY2024 两列值），只取第一格等于静默丢掉上一年的数字 ——
    而"同期对比"是尽调最常用的查询。按期间分组取首个，天然排除同一期间内的
    多个数值列（例如 RMB 与 US$ 两组会落在不同期间列组时才都取）。

    `start_col` 从标签列之后开始：标签列是文字，不会命中 `parse_number`，
    显式跳过更省也更不易误判（`$` 单独占一列的排版由 `parse_number` 天然排除）。
    """
    found: dict[ColumnPeriod, tuple[tuple[int, int], Decimal]] = {}
    for col in range(start_col, len(row)):
        period = periods.get(col)
        if period is None or period in found:
            continue
        cell = row[col]
        if cell is None or is_blank(cell):
            continue
        value = parse_number(cell)
        if value is None:
            continue
        found[period] = (0, col), value
    return found


def extract_table(table: TableData, *, scope: Scope | None = None) -> ExtractionResult:
    """从单张表抽事实候选。只处理三大表（`other` 返回空 + 一条 gap 说明原因）。"""
    kind = table.statement_kind.value
    if kind == "other":
        return ExtractionResult(table.ordinal, kind, (), (("", "other 表不抽：期间形态未验证"),))

    periods = detect_period_columns(table)
    if not periods:
        return ExtractionResult(table.ordinal, kind, (), (("", "未识别出期间列"),))

    candidates: list[FactCandidate] = []
    gaps: list[tuple[str, str]] = []
    section = ""
    period_type = default_period_type(table.statement_kind)

    for row_idx, row in enumerate(table.grid):
        label = (row[0] if row else "") or ""
        label = label.strip()
        rest = row[1:]
        if not label:
            continue
        if all(cell is None or is_blank(cell) for cell in rest):
            # 小节标签行（`Current assets:`）—— 不带数字，往后传
            if len(label) < 40 and not any(ch.isdigit() for ch in label):
                section = label.rstrip(":：")
            continue

        values = _value_cells_by_period(row, periods, start_col=1)
        if not values:
            gaps.append((label, "行内没有可解析且能归属期间的数值"))
            continue

        full_label = f"{section} {label}" if section and section not in label else label
        metric: MetricDef | None = match_metric(full_label)
        if metric is None:
            metric = match_metric(label)
        if metric is None:
            gaps.append((label, "标签未匹配到指标"))
            continue
        if metric.is_computed:
            gaps.append((label, "可计算指标不直接抽取"))
            continue

        for period, (cell_at, value) in values.items():
            col = cell_at[1]
            candidates.append(
                FactCandidate(
                    metric_code=metric.code,
                    value=value,
                    source_table_ordinal=table.ordinal,
                    source_cell=(row_idx, col),
                    label=full_label,
                    period_end=period.period_end,
                    period_type=period_type,
                    scope=scope,
                    unit=table.unit,
                    scale=table.scale,
                    currency=table.currency,
                    confidence=Decimal("0.9") if period.precision == "exact" else Decimal("0.7"),
                )
            )

    return ExtractionResult(table.ordinal, kind, tuple(candidates), tuple(gaps))


def extract_facts(
    tables: list[TableData], blocks: Iterable[BlockData] | None = None
) -> tuple[list[FactCandidate], list[tuple[str, str]]]:
    """整份文档的通道 A 抽取。返回 `(candidates, gaps)`。

    `tables` 必须已经跑过 `apply_unit_inheritance`（TODO 5.6）：否则 `unit` / `scale`
    为空的表全部会因口径缺口进 `fact_gaps` —— 那是上一轮的结论，不是本轮的失败。
    `blocks` 给定时才解析 scope（小节措辞 + 文档级回退）。
    """
    scopes = resolve_scopes(tables, blocks) if blocks is not None else {}
    candidates: list[FactCandidate] = []
    gaps: list[tuple[str, str]] = []
    for table in tables:
        result = extract_table(table, scope=scopes.get(table.ordinal))
        candidates.extend(result.candidates)
        gaps.extend(result.gaps)
    return candidates, gaps


__all__ = [
    "ExtractionResult",
    "detect_document_scope",
    "detect_scope",
    "extract_facts",
    "extract_table",
    "resolve_scopes",
]
