"""P2 事实层：通道 A —— 确定性规则抽取（`extractor.py`）。

## 为什么先做规则通道（ADR-0011：确定性核心，LLM 外壳）

通道 B（LLM 结构化输出）留着，但**数字不能由它独断**：同一份报表两次调用可能给出
不同结果，而事实层要求可复现、可逐格溯源。所以 A 先行、B 只补 A 覆盖不到的行，
冲突时以 A / 交叉验证为准并记 `chosen_reason`（ARCHITECTURE §5.3）。

## 抽取算法（对单张表）

1. `detect_period_columns` 找出各列对应的 `period_end`（见 `calendar.py` 的行分行形态）；
2. 标签列 = 第一列（实测三大表的科目名都在第 0 列；`Current assets:` 这种**小节标签**
   用 `section` 变量往后带，拼进匹配文本）；
3. 对每个数据行：原格唯一 XBRL 概念可确认指标；一对多概念由标签消歧。
   其余行沿用裸标签优先规则。每个期间/口径组取第一个独立数值格，记 `(row, col)`；
4. 口径：`unit` / `scale` / `currency` 取表级（TODO 5.6 的继承已在这之前跑完）；
   `scope` 由阅读顺序和显式合并/公司列头解析；
   原格概念绑定时取其精确期间，否则按报表类型和期间列给。

## scope 为什么不能只看表内（实测）

10 份 SEC 申报的三大表里**一处 scope 措辞都没有**：合并口径写在注册主体的介绍句里
（GS："The Goldman Sachs Group, Inc. (the parent company) ... together with its
consolidated subsidiaries"），而 BABA 的母公司单体报表口径写在**它前面的小节标题**上
（"Parent company only condensed financial information"）。所以 scope 的来源按优先级：

1. 表自己的标题 / 前几行标签（最具体）；
2. 阅读顺序上最近的、带母公司措辞的小节标题（往后传给该节的表）；
3. 文档级回退：注册主体被描述为"母公司 + 合并子公司" → 报表是合并口径。
4. 都没有 → None，进 `fact_gaps`。**绝不默认合并** —— 猜错的 scope 会让母公司单体
   数字冒充合并口径（2026-09-20 实测 GS 的母公司片真的被排到过第 27 名）。

**两个 2026-09-22 增补的实测订正**：

- 小节级**不认**裸 "consolidated" 提及：`...disclosed in the consolidated
  financial statements` 是引用不是口径，实测它把已生效的母公司/VIE 状态改回合并。
  合并口径只由表自己的标题或文档级回退给。
- **VIE 引导句**（`following table ... VIEs`）让小节进入"非合并实体"状态，
  其后的表连文档级回退都禁用 —— VIE 简明表（baba 表33 总资产 159,545）是另一个
  报告主体的数字，与合并口径、母公司口径都不同，不猜、只进 gaps。

## 明知的边界（进 fact_gaps，不猜）

- **每股收益**：中文 EPS 横向拆行和带明确 XBRL 概念的英文 Basic/Diluted 已验证。
  不带概念且标签无法确认的简写仍进 gaps。
- **附注表 / 分部表**（`statement_kind == other`）：期间列形态未验证，本通道不抽。
- **同一指标多行**（如不同币种的两行）：都产出，靠 scope / period / unit 区分，
  冲突消解交给 Facts Committer。
- **报表类型门拦掉的行**：现金流量表的变动行不再以资产负债表科目落库
  （`metric.statement != table.statement_kind` → gap）。代价是分类器一旦把报表
  类型认错，该表的对应事实会整体缺失（记为 gap，不静默）。
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from app.facts.authority import table_authority
from app.facts.metric_dict import (
    ANNUAL_COMPARISON_CODES,
    OPENING_BALANCE_CODES,
    MetricDef,
    by_code,
    match_metric,
    normalize_label,
)
from app.facts.models import (
    ExtractionGap,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
    default_period_type,
)
from app.facts.note_fees import fee_statement_source_reason
from app.facts.pdf_guard import (
    canonical_label,
    is_standalone_pdf_revenue,
    pdf_label_column,
    pdf_row_error,
    pdf_value_error,
)
from app.facts.source_scope import context_scope_reason
from app.facts.source_semantics import (
    metric_source_reason,
    qualified_metric_code,
    source_metric_contexts,
)
from app.ingest.models import BlockData, BlockKind, Extractor, StatementKind, TableData
from app.ingest.normalize import is_blank, parse_number
from app.ingest.periods import (
    PRECISION_EXACT,
    ColumnPeriod,
    detect_period_columns,
    numeric_column_for_header,
)
from app.ingest.statements import STATEMENT_TITLE, is_statement_title_line

# TableData.unit_source 的字面量 → 领域枚举。只认这两个值，别的（含未来的新
# 来源）返回 None 让 committer 走 gap，不猜。
_UNIT_SOURCES: dict[str, UnitSource] = {
    "table": UnitSource.TABLE,
    "inherited": UnitSource.INHERITED,
}
_LABEL_CURRENCY_CELLS = frozenset({"$", "¥", "￥", "€", "£", "RMB", "USD", "CNY", "HKD"})


def _row_label(row: list[str | None], label_column: int) -> str:
    """Join horizontally split label fragments up to the first numeric cell."""
    start_column = label_column
    if start_column > 0:
        preceding = (row[start_column - 1] or "").strip()
        current = (row[start_column] or "").strip() if len(row) > start_column else ""
        if (preceding in {"（", "("} and current[:1] not in {"（", "("}) or (
            current
            and re.fullmatch(r"[\u3400-\u9fff]{1,2}", preceding)
            and match_metric(canonical_label(preceding)) is None
            and match_metric(canonical_label(current)) is None
        ):
            start_column -= 1
    first = (row[start_column] if len(row) > start_column else "") or ""
    first = first.strip()
    if first and match_metric(canonical_label(first)) is not None:
        return first
    parts: list[str] = []
    for cell in row[start_column:]:
        text = (cell or "").strip()
        if not text:
            continue
        if parse_number(text) is not None:
            break
        if text.upper() in _LABEL_CURRENCY_CELLS:
            continue
        parts.append(text)
    label = ""
    for part in parts:
        separator = (
            " "
            if label
            and label[-1].isascii()
            and label[-1].isalnum()
            and part[0].isascii()
            and part[0].isalnum()
            else ""
        )
        label += separator + part
    return label.strip()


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
    "银行资产负债表",
    "银行利润表",
    "银行现金流量表",
)
# 小节级口径标记**只用披露句式**（`parent company only` / `Parent Company-only`）。
# 裸 "parent company" 不入口 —— 实测它在正文里 95% 是噪声：jpm 的解困策略段、
# gs 的 PRA 描述段都含这个词，基线曾因此把 11 张正常表误标成母公司口径；
# 而真正的母公司小节（baba / jd 的 "parent company only condensed financial
# information"、jpm 的 "Parent Company-only financial statements"）用的都是带
# only 的句式。连字符/空格两种形态都要（jpm 是 "Company-only"）。
_SECTION_PARENT_RE = re.compile(
    r"parent[\s-]?company[\s-]?only|parent-only|母公司|本部",
    re.I,
)
# Berkshire 的母公司标题没有 only；只接受大写发行人行末的完整括号标记。
# 正文里的 parent company、括号后的介绍句均不能切换小节口径。
_PARENTHETICAL_PARENT_HEADING_RE = re.compile(
    r"[A-Z0-9][A-Z0-9 &.,'’/-]{1,119}\s+\((?i:parent company)\)"
)
# 单体简明报表的标题句式：`Group Inc. - Condensed Balance Sheets`（gs 实测）/
# `Condensed Balance Sheets`（jd [3605]）。**不含 "consolidated" 的才算** ——
# jd 的 `Selected Condensed Consolidated ... Information` 是含合并列的报表，
# 走合并口径；只有 condensed 单独出现才是单体报表。
_CONDENSED_ENTITY_TITLE_RE = re.compile(
    r"condensed (?:balance sheets?|statements?|statements of|statement of)",
    re.I,
)
# 弱信号：正文里提 "consolidated"。只在状态为**未定**时生效 —— 它治不了已生效的
# 母公司/VIE 状态（实测 clobber bug：jd [3604] 一句 "...disclosed in the
# consolidated financial statements" 曾把已生效的母公司小节改回合并）。
_SECTION_CONSOLIDATED_RE = re.compile(r"consolidated|合并", re.I)
# VIE（可变利益实体）简明表的**引导句**：中概股标配，介绍的是"consolidated VIEs
# and their subsidiaries"这一**子集**（既不是合并口径也不是母公司口径）的财务信息。
# 必须带"following table / financial information"：全文到处提 VIE（风险因素即为 118 处），
# 只有引导句形态才表示"接下来的表是 VIE 口径"。
# 实测：baba 表33 的总资产 159,545 与 jd 表460 的 85,451 就是这样以合并口径落库的。
_VIE_INTRO_RE = re.compile(
    r"following (?:table|financial information|schedules?)[^.]{0,200}\bvies?\b",
    re.I,
)
# F 页家具块：页码 / 目录 / 公司名 / 短小节标签。判据只用**长度**（≤60）——
# 曾试过 "NOTES TO ... FINANCIAL STATEMENTS" 跑页眉形态，实测它把 jpm 的免责句
# "The Notes to ... are an integral part of these statements." 也算成家具，VIE
# 状态会多活一张主表；而所有实测点名集群（baba 表33 / jd 表460-463 / jpm 表333）
# 的引导句都紧贴表，本来就跨不过去，不需要页眉形态。
_PAGE_FURNITURE_MAX_LEN = 60

# 发行人及担保债务人的组合报表明确排除子公司，不能继承集团合并口径，
# 也不能把多实体 combined basis 误标成单一母公司。保留未定口径进入 gaps。
_EXCLUDED_SUBSIDIARIES_RE = re.compile(
    r"\bexclud(?:e|es|ed|ing)\s+(?:(?:its|their|the)\s+)?"
    r"(?:consolidated\s+)?subsidiar(?:y|ies)\b",
    re.I,
)
_RESTRICTED_FINANCIAL_GROUP_RE = re.compile(
    r"\bsummari[sz]ed\s+(?:guarantor|obligor)\s+financial\s+information\b|"
    r"\b(?:following|these)\s+tables?\b[^.]{0,240}"
    r"\b(?:obligor group|(?:issuers?\s+and\s+)?guarantors?)\b",
    re.I,
)
_GUARANTEE_GROUP_RE = re.compile(
    r"\bobligor group\b|\bnon[- ]obligor\s+subsidiar(?:y|ies)\b|"
    r"\b(?:non-)?guarantors?\b|\bcombined basis\b",
    re.I,
)


def _is_full_group_statement_heading(text: str) -> bool:
    match = STATEMENT_TITLE.search(text)
    return bool(
        match
        and detect_scope(text) is Scope.CONSOLIDATED
        and is_statement_title_line(text, match.group(0))
    )


def _is_page_furniture(text: str) -> bool:
    """页码 / 目录 / 公司名 —— 不改变也不终结小节状态的块。"""
    return len(text.strip()) <= _PAGE_FURNITURE_MAX_LEN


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


def _is_condensed_entity_title(text: str) -> bool:
    """单体简明报表标题（gs `Group Inc. - Condensed Balance Sheets` 实测）。

    带 "consolidated" 的不算：那是含合并列的报表（jd `Selected Condensed
    Consolidated ...`），走合并口径。
    """
    lowered = text.lower()
    if "consolidated" in lowered or "合并" in lowered:
        return False
    return bool(_CONDENSED_ENTITY_TITLE_RE.search(lowered))


def _detect_section_scope(text: str) -> Scope | None:
    """小节标题的口径判定。**只认母公司披露句式**（见 `_SECTION_PARENT_RE`），
    既不听裸 "parent company"（正文噪声），也不听裸 "consolidated"
    （`...disclosed in the consolidated financial statements` 式引用不是口径，
    实测它把 baba VIE 表 / jd 母公司表后面的状态改回合并）。合并口径由表自己的
    标题（第一趟）或文档级回退给，不需要小节级重申。
    """
    # 主体别名定义中的 parent company only 不声明下一张表的口径。
    # 仅去掉完整括号内的独立主体别名；括号外真实的母公司披露仍须生效。
    text = re.sub(
        r"\([^)]*\bon a standalone basis for the parent company only,\s*"
        r'(?:the\s+)?["“][^"”]+["”]\)',
        "",
        text,
        flags=re.I,
    )
    if (
        _SECTION_PARENT_RE.search(text)
        or _PARENTHETICAL_PARENT_HEADING_RE.fullmatch(text)
        or _is_condensed_entity_title(text)
    ):
        return Scope.PARENT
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


def resolve_scopes(
    tables: Iterable[TableData],
    blocks: Iterable[BlockData],
    *,
    excluded_groups: set[int] | None = None,
) -> dict[int, Scope]:
    """阅读顺序上解析每张表的 scope：`{table.ordinal: Scope}`。

    与 TODO 5.6 单位继承同一套机制（TABLE 块下标 ↔ `TableData.ordinal`）。
    **小节口径往后传**：BABA 的 "Parent company only condensed financial information"
    小节标题之后的所有表都是母公司口径，直到下一个小节标题改变它；
    VIE 引导句（`_VIE_INTRO_RE`）之后进入"非合并实体"状态，连文档级回退都禁用。
    找不到的表**不出现在返回值里**（调用方按缺失处理，不猜）。
    """
    table_list = list(tables)
    blocks = list(blocks)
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

    # 第二趟：阅读顺序上的小节措辞 + 文档级回退，只补第一趟没定的。
    # 状态机与优先级（实测定的，不是想出来的）：
    #   未定 < consolidated(弱:正文提及) < parent(强:披露句式) < VIE(引导句)
    # - 强标记无条件生效，可覆盖低优先级状态；
    # - 弱 consolidated 只在**未定**时生效 —— 否则 jd 的一句
    #   "...disclosed in the consolidated financial statements" 就会把已生效的
    #   母公司/VIE 小节改回合并（实测踩到两次）；
    # - VIE 有界：穿得过页眉家具（集群常跨页），遇到换话题的正文即清零 ——
    #   jpm 的 VIE 附注表就夹在主表后面，无边界状态会把后面的主表全标成非合并。
    section_scope: Scope | None = None
    vie_section = False
    excluded_group_section = False
    table_block_index = 0
    for block in blocks:
        if block.block_type is BlockKind.TABLE:
            ordinal = (
                block.source_table_ordinal
                if block.source_table_ordinal is not None
                else table_block_index
            )
            table_block_index += 1
            if ordinal not in by_ordinal:
                continue
            if excluded_group_section:
                texts = {
                    cell.strip()
                    for row in by_ordinal[ordinal].grid
                    for cell in row
                    if cell and cell.strip()
                }
                if len(texts) == 1 and _is_full_group_statement_heading(next(iter(texts))):
                    excluded_group_section = False
                    section_scope = Scope.CONSOLIDATED
            if excluded_group_section:
                if excluded_groups is not None:
                    excluded_groups.add(ordinal)
                resolved.pop(ordinal, None)
                continue
            if ordinal in resolved:
                continue
            if by_ordinal[ordinal].extractor is not Extractor.HTML_TABLE:
                continue  # PDF 主体只信表自己的标题或合并续表继承，不能跨页沿用正文口径
            chosen = None if vie_section else (section_scope or document_scope)
            if chosen is not None:
                resolved[ordinal] = chosen
            continue
        if block.block_type not in _SCOPE_BLOCKS:
            continue
        # 注册主体的介绍句**不是小节标题**：`The Goldman Sachs Group, Inc.
        # (the parent company) ... together with its consolidated subsidiaries`
        # 既含 parent company 又含 consolidated subsidiaries，`detect_scope` 会按
        # 前者返回 PARENT，于是整份文档的报表都被标成母公司口径（实测踩到）。
        # 这句话的语义由 `detect_document_scope` 单独判定（合并），这里跳过。
        text = (block.text or "").strip()
        if not text:
            continue
        if _EXCLUDED_SUBSIDIARIES_RE.search(text) or _RESTRICTED_FINANCIAL_GROUP_RE.search(text):
            excluded_group_section = True
            section_scope = None
            continue
        if excluded_group_section:
            marker = _detect_section_scope(text)
            if _is_full_group_statement_heading(text):
                excluded_group_section = False
                section_scope = Scope.CONSOLIDATED
                continue
            if marker is not None:
                excluded_group_section = False
                section_scope = marker
                continue
            if _is_page_furniture(text) or _GUARANTEE_GROUP_RE.search(text):
                continue
        # 同一组合的连续表可跨页；换话题的实质正文结束此边界，与 VIE 家具规则一致。
        excluded_group_section = False
        if _REGISTRANT_GROUP_RE.search(text):
            continue
        if _VIE_INTRO_RE.search(text):
            section_scope = None
            vie_section = True
            continue
        if _is_full_group_statement_heading(text):
            # 正式独立合并报表标题结束前文母公司披露，续页沿用新口径。
            section_scope = Scope.CONSOLIDATED
            vie_section = False
            continue
        # 强标记先于家具判据：母公司小节标题本身可能很短（baba [1813] 53 字符），
        # 被当页眉家具跳过的话 VIE 状态就永远盖不掉了。
        marker = _detect_section_scope(text)
        if marker is not None:
            section_scope = marker
            vie_section = False
            continue
        if vie_section and _is_page_furniture(text):
            continue
        if vie_section:
            # 换话题的正文：VIE 小节到此为止。**这段正文自己的合并措辞算新起点** ——
            # 否则 VIE 集群后面的表会因状态清空而全部未解析。
            vie_section = False
            section_scope = None
        if section_scope is None and _SECTION_CONSOLIDATED_RE.search(text):
            section_scope = Scope.CONSOLIDATED
    return resolved


@dataclass(frozen=True)
class ExtractionResult:
    """一张表的抽取结果。`gaps` 记下"为什么没抽出来"，便于按类型统计。

    `gaps` 的元素是 `ExtractionGap`（带表序号，行可空）—— 落 `fact_gaps` 的
    原料，见 F-02 修复（2026-09-23）：抽取层缺口曾经只留在调用方的 `_gaps` 里。
    """

    table_ordinal: int
    statement_kind: str
    candidates: tuple[FactCandidate, ...]
    gaps: tuple[ExtractionGap, ...]


def _value_cells_by_period(
    row: list[str | None],
    periods: dict[int, ColumnPeriod],
    *,
    start_col: int,
    scopes: dict[int, Scope | None],
) -> dict[tuple[ColumnPeriod, Scope | None], tuple[tuple[int, int], Decimal]]:
    """一行里**每个期间组各取第一个**可解析的值格。

    为什么不能只取第一格：三大表的每个数据行都跨多个期间（`Total revenue` 同时有
    FY2025 与 FY2024 两列值），只取第一格等于静默丢掉上一年的数字 ——
    而"同期对比"是尽调最常用的查询。按期间分组取首个，天然排除同一期间内的
    多个数值列（例如 RMB 与 US$ 两组会落在不同期间列组时才都取）。

    `start_col` 从标签列之后开始：标签列是文字，不会命中 `parse_number`，
    显式跳过更省也更不易误判（`$` 单独占一列的排版由 `parse_number` 天然排除）。
    """
    found: dict[tuple[ColumnPeriod, Scope | None], tuple[tuple[int, int], Decimal]] = {}
    for col in range(start_col, len(row)):
        period = periods.get(col)
        key = (period, scopes.get(col)) if period is not None else None
        if key is None or key in found:
            continue
        cell = row[col]
        if cell is None or is_blank(cell):
            continue
        value = parse_number(cell)
        if value is None:
            continue
        found[key] = (0, col), value
    return found


def resolve_column_scopes(table: TableData, scope: Scope | None) -> dict[int, Scope | None]:
    """同表合并/公司列必须按显式列头分开，缺少列头时不套用整表口径。"""
    if not re.search(r"合并及(?:母公司|公司)", table.title or ""):
        return dict.fromkeys(range(table.n_cols), scope)
    result: dict[int, Scope | None] = dict.fromkeys(range(table.n_cols))
    value_cols = sorted(detect_period_columns(table))
    declarations: dict[int, set[Scope]] = {}
    is_pdf = table.extractor in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
    # PDF_TEXT可能低估表头高度；只延伸顶部扫描，遇到首个金额数据行就停止。
    scan_rows = max(table.header_rows, 8) if is_pdf else table.header_rows
    for row_idx, row in enumerate(table.grid[:scan_rows]):
        if (
            is_pdf
            and row_idx >= table.header_rows
            and _row_label(row, table.label_column)
            and any(col < len(row) and parse_number(row[col]) is not None for col in value_cols)
        ):
            break
        for col, raw in enumerate(row):
            cell = (raw or "").strip()
            if cell not in {"合并", "母公司", "公司"}:
                continue
            target = col if col in value_cols else None
            if (
                target is None
                and is_pdf
                and (row_idx, col) in table.cell_bboxes
                and table.numeric_column_edges
            ):
                # 与日期头共享原格几何映射；没有坐标或有歧义时保留缺口。
                target = numeric_column_for_header(table, row_idx, col, value_cols)
            if target is not None:
                declarations.setdefault(target, set()).add(
                    Scope.CONSOLIDATED if cell == "合并" else Scope.PARENT
                )
    for col, declared in declarations.items():
        if len(declared) == 1:
            result[col] = next(iter(declared))
    return result


def _is_primary_html_revenue(table: TableData, row: int, columns: tuple[int, ...]) -> bool:
    """Use an explicit revenue label on the consolidated statement's first amount row."""
    if (
        table.extractor is not Extractor.HTML_TABLE
        or table.statement_kind is not StatementKind.INCOME_STATEMENT
        or table.source_authority != "statement"
        or detect_scope(table.title) is not Scope.CONSOLIDATED
        or canonical_label(_row_label(table.grid[row], table.label_column))
        not in {"revenue", "revenues", "contract revenue", "contract revenues"}
        or table.currency is None
        or any(table.cell_currencies.get((row, col)) != table.currency for col in columns)
    ):
        return False
    first_amount_row = next(
        (
            index
            for index, cells in enumerate(table.grid)
            if canonical_label(_row_label(cells, table.label_column))
            and any(parse_number(c) is not None for c in cells[table.label_column + 1 :])
        ),
        None,
    )
    return row == first_amount_row


def _inline_metric(
    table: TableData, row: int, columns: Iterable[int], label_metric: MetricDef | None
) -> tuple[MetricDef | None, bool]:
    """原格概念是确定性证据；一对多概念仍须标签消歧，不按字典顺序猜。"""
    from app.facts.xbrl import CONCEPT_MAP

    column_numbers = tuple(columns)
    concepts = {
        table.cell_concepts[(row, col)]
        for col in column_numbers
        if (row, col) in table.cell_concepts
    }
    if len(concepts) != 1:
        return label_metric, False
    concept = next(iter(concepts))
    codes = {code for code, names in CONCEPT_MAP.items() if concept in names}
    if label_metric is not None and label_metric.code in codes:
        return label_metric, True
    if len(codes) == 1:
        return by_code(next(iter(codes))), True
    if (
        label_metric is None
        and codes == {"total_revenue", "net_sales"}
        and _is_primary_html_revenue(table, row, column_numbers)
    ):
        # The explicit top-line label supports total revenue when the concept is shared.
        return by_code("total_revenue"), True
    return label_metric, False


def extract_table(table: TableData, *, scope: Scope | None = None) -> ExtractionResult:
    """从单张表抽事实候选。只处理三大表（`other` 返回空 + 一条 gap 说明原因）。"""
    kind = table.statement_kind.value
    if table.context_error:
        return ExtractionResult(
            table.ordinal,
            kind,
            (),
            (ExtractionGap("", table.context_error, table.ordinal),),
        )
    if kind == "other":
        if table.inline_source_evidence and table.inline_source_evidence.scope_context:
            from app.facts.note_semantics import extract_note_table

            return extract_note_table(table)
        return ExtractionResult(
            table.ordinal,
            kind,
            (),
            (ExtractionGap("", "other 表不抽：期间形态未验证", table.ordinal),),
        )

    periods = detect_period_columns(table)
    metric_contexts = source_metric_contexts(table)
    if not periods:
        return ExtractionResult(
            table.ordinal,
            kind,
            (),
            (ExtractionGap("", "未识别出期间列", table.ordinal),),
        )

    # 候选与它的**原始行标签**成对收集：合计行优先的判定要看标签原文
    # （带小节前缀的全标签 `Net sales Total net sales` 不以 total 开头，
    # 会把真合计行全漏判 —— 2026-09-22 评测集 v0 实测踩到）。
    candidates: list[tuple[FactCandidate, str]] = []
    gaps: list[ExtractionGap] = []
    section = ""
    period_type = default_period_type(table.statement_kind)
    column_scopes = resolve_column_scopes(table, scope)
    source_authority = table_authority(table)

    for row_idx, row in enumerate(table.grid):
        label = _row_label(row, pdf_label_column(table, row_idx))
        rest = row[table.label_column + 1 :]
        if all(cell is None or is_blank(cell) for cell in rest):
            # 小节标签行（`Current assets:`）—— 不带数字，往后传
            if len(label) < 40 and not any(ch.isdigit() for ch in label):
                section = label.rstrip(":：")
            continue

        excluded: dict[int, str] = {}
        for col in periods:
            error = context_scope_reason(
                table.cell_concepts.get((row_idx, col), ""),
                table.cell_dimensions.get((row_idx, col), ()),
                column_scopes.get(col),
            )
            if error is not None and col < len(row) and parse_number(row[col]) is not None:
                excluded[col] = error
        for error in set(excluded.values()):
            gaps.append(ExtractionGap(label, error, table.ordinal, row_idx))
        # 先排除子范围，再选每期首格，保证后面的明确集团列仍可成为候选。
        eligible_periods = {col: period for col, period in periods.items() if col not in excluded}
        values = _value_cells_by_period(
            row, eligible_periods, start_col=table.label_column + 1, scopes=column_scopes
        )
        if not values:
            if not excluded:
                gaps.append(
                    ExtractionGap(label, "行内没有可解析且能归属期间的数值", table.ordinal, row_idx)
                )
            continue

        # **裸标签优先，小节前缀兜底**（2026-09-22 P2-1 实测订正）。
        # 拼前缀是为了 `Current assets:` 小节里只有一个 `Total` 的行能命中
        # `current assets total` 别名；但反过来先试前缀会被**小节名里的别名**污染：
        # aapl 利润表 `Operating expenses` 小节下的 `Operating income` 行以
        # "operating expenses" 前缀抢中 total_operating_expenses，`Net income` 行
        # 同理被抢成两条不同指标 —— 都进了 A 类冲突。行自己的标签才是最具体的
        # 口径，拼前缀只在裸标签未匹配且补全后是完整已登记别名时才有资格发言。
        full_label = f"{section} {label}" if section and section not in label else label
        if normalize_label(canonical_label(label)).startswith("total"):
            # 合计行结束当前小节，避免后续独立行（如 Employees）继承旧指标前缀。
            section = ""
        candidate_label = label
        metric: MetricDef | None = match_metric(canonical_label(label))
        if metric is None and is_standalone_pdf_revenue(table, row_idx):
            metric = by_code("total_revenue")
        if metric is not None and metric.code == "net_income" and section:
            # A 股利润表可能把“归属于母公司股东的”单独放在无数值行，下一行只写
            # “净利润”。裸标签仍优先的一般规则会抹掉这个限制口径，错把归母净利润
            # 标成总净利润（真实样本：美的集团 2024 年报）。只有当继承完整标签
            # 明确命中归母指标时才覆盖，其他小节别名仍不能抢裸标签。
            section_metric = match_metric(canonical_label(full_label))
            if (
                section_metric is not None
                and section_metric.code == "net_income_attributable_parent"
            ):
                metric = section_metric
                candidate_label = full_label
        metric, inline_bound = _inline_metric(
            table, row_idx, (cell[0][1] for cell in values.values()), metric
        )
        row_context = metric_contexts.get(str(row_idx), {})
        qualified = qualified_metric_code(metric.code if metric else None, label, row_context)
        if qualified is not None:
            metric = by_code(qualified)
        if (
            metric is None
            and label
            and not any((row_idx, cell[0][1]) in table.cell_concepts for cell in values.values())
        ):
            completed = canonical_label(full_label)
            section_metric = match_metric(completed)
            if section_metric is not None and completed in {
                canonical_label(alias) for alias in section_metric.aliases
            }:
                # 小节名不能独占匹配：Chevron 的销售行曾借 Revenues and Other
                # Income 命中 other_income，先写错值后挡住真正的 Other income。
                # 精确补全保留 Current assets + Total 及跨行科目，不接收包含命中。
                metric = section_metric
                candidate_label = full_label
        if metric is None:
            gaps.append(ExtractionGap(label, "标签未匹配到指标", table.ordinal, row_idx))
            continue
        semantic_errors = {
            reason
            for cell in values.values()
            if (
                reason := metric_source_reason(
                    metric.code,
                    label,
                    table.cell_concepts.get((row_idx, cell[0][1]), ""),
                    row_context,
                )
            )
            is not None
        }
        if semantic_errors:
            for reason in sorted(semantic_errors):
                gaps.append(ExtractionGap(label, reason, table.ordinal, row_idx))
            continue
        # **报表类型门**（P2-1）：指标声明的报表类型必须与表一致。治的是
        # "同一指标名下混着不同计算口径的值"里最大的一类 —— 现金流量表的**变动行**
        # （`Net change in Deposits` / `Operating activities Inventories`）以词面
        # 命中资产负债表科目，与期末余额撞唯一索引（实测：baba 的 Merchant deposits
        # 现金流转出 -560 vs 负债余额 12,737）。排除短语治不了这类：两行的标签
        # 逐字相同，能区分它们的只有"数字出自哪张报表"。
        inline_cash_balance = (
            inline_bound
            and table.statement_kind is StatementKind.CASH_FLOW
            and metric.code == "cash_and_equivalents"
            and all(
                table.cell_periods.get((row_idx, cell[0][1]), ("", "unknown"))[1] is None
                for cell in values.values()
            )
        )
        if metric.statement is not table.statement_kind and not inline_cash_balance:
            gaps.append(
                ExtractionGap(
                    label,
                    f"指标与报表类型不符：表是 {kind}，指标属于 {metric.statement.value}",
                    table.ordinal,
                    row_idx,
                )
            )
            continue
        if metric.is_computed:
            gaps.append(ExtractionGap(label, "可计算指标不直接抽取", table.ordinal, row_idx))
            continue
        if source_reason := fee_statement_source_reason(
            metric.code, table.extractor, source_authority
        ):
            gaps.append(ExtractionGap(label, source_reason, table.ordinal, row_idx))
            continue

        structure_error = pdf_row_error(table, row_idx, metric, set(periods), label=candidate_label)
        if structure_error is not None:
            gaps.append(ExtractionGap(label, structure_error, table.ordinal, row_idx))
            continue

        # F-06：期间精度与单位来源**在这里显式决定**（原来 committer 从
        # confidence<0.8 反推两个字段）。单位没解析出来的表 unit_source 也标记
        # None —— 那种候选本来就因口径不全进 gaps，不猜来源。
        unit_source = _UNIT_SOURCES.get(table.unit_source) if table.unit is not None else None
        # The closing cash row uses the end of the cash-flow column as an instant.
        fact_period_type = (
            metric.period_type
            if inline_bound or metric.code == "cash_at_end_of_period"
            else period_type
        )
        for (period, cell_scope), (cell_at, value) in values.items():
            col = cell_at[1]
            from app.facts.note_durations import expense_source_sign_conflict

            evidence = table.inline_source_evidence
            if evidence is not None and expense_source_sign_conflict(
                metric.code, value, evidence.cells.get((row_idx, col), [])
            ):
                # 拒绝已证明与原绑定相反的主表费用；完整附注仍须独立通过资格门。
                gaps.append(
                    ExtractionGap("", "费用负展示值与原始正绑定冲突", table.ordinal, row_idx)
                )
                continue
            value_error = pdf_value_error(table, row_idx, col)
            if value_error is not None:
                gaps.append(ExtractionGap(label, value_error, table.ordinal, row_idx))
                continue
            cell_period = table.cell_periods.get((row_idx, col)) if inline_bound else None
            if cell_period is not None:
                end, start = cell_period
                period = ColumnPeriod(
                    date.fromisoformat(end),
                    PRECISION_EXACT,
                    date.fromisoformat(start) if start else None,
                )
                if (metric.period_type is PeriodType.POINT_IN_TIME) != (start is None):
                    gaps.append(
                        ExtractionGap(
                            label, "原格 XBRL 期间与指标期间类型不符", table.ordinal, row_idx
                        )
                    )
                    continue
            precision = (
                PeriodPrecision.EXACT
                if period.precision == PRECISION_EXACT
                else PeriodPrecision.YEAR
            )
            candidate = FactCandidate(
                metric_code=metric.code,
                value=value,
                source_table_ordinal=table.ordinal,
                source_cell=(row_idx, col),
                label=candidate_label,
                period_end=period.period_end,
                period_start=None
                if fact_period_type is PeriodType.POINT_IN_TIME
                else period.period_start,
                period_type=fact_period_type,
                period_precision=precision,
                scope=cell_scope,
                unit="per_share" if metric.code in {"basic_eps", "diluted_eps"} else table.unit,
                scale=1 if metric.code in {"basic_eps", "diluted_eps"} else table.scale,
                currency=table.cell_currencies.get((row_idx, col), table.currency),
                source_authority=source_authority,
                source_format=table.extractor.value,
                source_concept=table.cell_concepts.get((row_idx, col)),
                unit_source=unit_source,
                confidence=Decimal("0.9") if period.precision == "exact" else Decimal("0.7"),
            )
            candidates.append((candidate, label))
            # The generic Revenues concept still supports existing revenue lookups.
            # The explicit net-sales row in the consolidated statement proves the narrower metric.
            if (
                candidate.metric_code == "total_revenue"
                and candidate.source_concept == "Revenues"
                and cell_period is not None
                and cell_scope is Scope.CONSOLIDATED
                and source_authority == "statement"
                and canonical_label(label) in {"net sales", "total net sales"}
            ):
                candidates.append((replace(candidate, metric_code="net_sales"), label))

    kept = _prefer_own_total_rows(candidates, gaps, table_ordinal=table.ordinal)
    kept.extend(_annual_comparison_facts(table, periods, kept))
    kept.extend(_annual_opening_balances(table, periods, kept))
    return ExtractionResult(table.ordinal, kind, tuple(kept), tuple(gaps))


def _annual_comparison_facts(
    table: TableData, periods: dict[int, ColumnPeriod], candidates: list[FactCandidate]
) -> list[FactCandidate]:
    """Keep both annual columns of the same line independently of global Fact deduplication."""
    if (
        table.extractor not in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        or table.title not in {"合并资产负债表", "合并利润表", "合并损益表", "合并现金流量表"}
        or table.currency != "CNY"
        or table_authority(table) != "statement"
        or len(set(periods.values())) != 2
    ):
        return []
    prior, current = sorted(set(periods.values()), key=lambda period: period.period_end)
    if current.period_end != date(prior.period_end.year + 1, 12, 31):
        return []
    for period in (prior, current):
        start = (
            None
            if table.statement_kind is StatementKind.BALANCE_SHEET
            else date(period.period_end.year, 1, 1)
        )
        if (
            period.precision != PRECISION_EXACT
            or period.period_start != start
            or period.period_end != date(period.period_end.year, 12, 31)
        ):
            return []

    pairs: dict[tuple[str, int], list[FactCandidate]] = {}
    for fact in candidates:
        if (
            fact.metric_code in ANNUAL_COMPARISON_CODES
            and fact.scope is Scope.CONSOLIDATED
            and fact.period_precision is PeriodPrecision.EXACT
            and fact.currency == "CNY"
            and fact.source_cell is not None
            and fact.is_complete()
        ):
            pairs.setdefault((fact.metric_code, fact.source_cell[0]), []).append(fact)

    supported: list[FactCandidate] = []
    for (metric, row), pair in pairs.items():
        if len(pair) != 2 or {fact.period_end for fact in pair} != {
            prior.period_end,
            current.period_end,
        }:
            continue
        if len(periods) > 2:
            # A ruled amount may span several header fragments. Every extra
            # physical column must be covered by the same year's amount cell.
            covered: set[int] = set()
            for fact in pair:
                if fact.source_cell is None:
                    continue
                col = fact.source_cell[1]
                _, width = table.spans.get(fact.source_cell, (1, 1))
                covered.update(
                    index
                    for index in range(col, min(col + width, len(table.grid[row])))
                    if periods.get(index) == periods.get(col)
                    and (index == col or table.grid[row][index] is None)
                )
            if covered != periods.keys():
                continue
        latest, earlier = pair
        if earlier.period_end == current.period_end:
            latest, earlier = earlier, latest
        if (latest.unit, latest.scale) != (earlier.unit, earlier.scale):
            continue
        current_code, prior_code = ANNUAL_COMPARISON_CODES[metric]
        supported.extend(
            (replace(latest, metric_code=current_code), replace(earlier, metric_code=prior_code))
        )
    return supported


def _annual_opening_balances(
    table: TableData, periods: dict[int, ColumnPeriod], candidates: list[FactCandidate]
) -> list[FactCandidate]:
    """Preserve the comparative balance published in this consolidated annual statement."""
    if (
        table.extractor not in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        or table.title != "合并资产负债表"
        or table.statement_kind is not StatementKind.BALANCE_SHEET
        or table.currency != "CNY"
        or table_authority(table) != "statement"
    ):
        return []
    dates = {p.period_end for p in periods.values() if p.precision == PRECISION_EXACT}
    if len(dates) != 2:
        return []
    opening, closing = sorted(dates)
    if closing != date(opening.year + 1, 12, 31) or opening != date(opening.year, 12, 31):
        return []

    matched: dict[tuple[str, int, str | None, int | None], list[FactCandidate]] = {}
    for fact in candidates:
        if (
            fact.metric_code in OPENING_BALANCE_CODES
            and fact.period_end in dates
            and fact.scope is Scope.CONSOLIDATED
            and fact.period_type is PeriodType.POINT_IN_TIME
            and fact.period_precision is PeriodPrecision.EXACT
            and fact.currency == "CNY"
            and fact.source_cell is not None
            and fact.is_complete()
        ):
            key = (fact.metric_code, fact.source_cell[0], fact.unit, fact.scale)
            matched.setdefault(key, []).append(fact)
    return [
        replace(first, metric_code=OPENING_BALANCE_CODES[first.metric_code])
        for pair in matched.values()
        if len(pair) == 2 and {fact.period_end for fact in pair} == dates
        for first in pair
        if first.period_end == opening
    ]


def _is_own_total_row(label_norm: str, metric: MetricDef) -> bool:
    """原始标签是不是**这个指标自己的**合计行。

    认两种形态：`Total assets`（别名自带 total）与 `Total net sales`
    （total 是行类型、别名是 net sales）；允许脚注标记（jpm 的
    `Total assets(a)`）。**合并行不算**：`Total cash, cash equivalents,
    and short-term investments` 的头部名词是 cash 而不是 short-term
    investments —— 它是现金与短投的合计，哪个单科指标都不是
    （2026-09-22 评测集实测，msft/ko 各 2 例）。

    这是 metric_dict 排除短语之后的**第二道防线**：已测到的合并行都在
    字典层被排除（`cash, cash equivalents` 短语），这里防的是将来出现的
    没有对应排除的新合并行。边界判定（别名后只允许脚注/冒号/结尾）让
    `Total liabilities and equity` 不算 total_liabilities 的合计行。
    """
    if not label_norm.startswith("total"):
        return False
    for alias in metric.aliases:
        for candidate in (alias, f"total {alias}"):
            if label_norm.startswith(candidate):
                tail = label_norm[len(candidate) :]
                # 别名后只允许：结尾 / 复数 s（`Total net revenues`，jd/gs 实测）/
                # 脚注与冒号（jpm `Total assets(a)`）。再跟单词就是合并行或
                # 分部小计（`Total net revenue Treasury and CIO`）—— 不算。
                if not tail or tail == "s" or tail[0] in "(:;,）":
                    return True
    return False


def _prefer_own_total_rows(
    candidates: list[tuple[FactCandidate, str]],
    gaps: list[ExtractionGap],
    *,
    table_ordinal: int,
) -> list[FactCandidate]:
    """同表同指标同期间多行时，该指标自己的合计行胜出（P2-4 判据落地）。

    实测依据（`scripts/p2_eval_set.py`，10 份样本 164 个可判定身份）：
    first-writer-wins 有 21 处选错，其中 15 处是**表内**分部行抢先 ——
    aapl 的 `Net sales Products`(307,003) 排在 `Total net sales`(416,161)
    前面，msft 的 `Cost of revenue Product`(13,501) 排在 `Total cost of
    revenue`(87,831) 前面。分部行不是合计，`query_facts` 返回它等于把
    科目值换成组成部分。

    只治**表内**：跨表冲突（主表 vs MD&A 的 Selected 数据 vs 分部附表）
    是表级排序问题（ADR-0021 §3 的"审计后报表 > 管理层讨论"），留给
    冲突消解那一层 —— 在那里"哪张表更权威"有明确信号，在行级没有。
    """
    from app.facts.metric_dict import by_code, normalize_label

    groups: dict[tuple[object, ...], list[tuple[FactCandidate, str]]] = {}
    for candidate, raw_label in candidates:
        groups.setdefault(candidate.identity, []).append((candidate, raw_label))

    kept: list[FactCandidate] = []
    # 缺口按**行**去重、且跨期间组共享：同一行的分部值在每个期间组里各有一条候选
    # （aapl 表22 的 Products 行 × 3 个期间 = 3 个组各丢一次），按组内去重挡不住
    # 跨组重复 —— 而 fact_gaps 没有列字段，落到库里就是完全相同的 3 行
    # （2026-09-23 F-02 修复实测：121 条缺口里 12 条是这样重复的）。
    # 键含 reason：同一行被两个不同指标合计行丢下时，两条原因都要留。
    dropped_rows: dict[tuple[str, int | None, str], None] = {}
    for group in groups.values():
        if len(group) == 1:
            kept.append(group[0][0])
            continue
        metric = by_code(group[0][0].metric_code)
        own_total = [
            candidate
            for candidate, raw_label in group
            if metric is not None
            and (
                _is_own_total_row(normalize_label(raw_label), metric)
                or _is_blank_inline_total(candidate, raw_label, metric)
            )
        ]
        if not own_total:
            kept.extend(candidate for candidate, _raw in group)
            continue
        winner = own_total[0]
        kept.append(winner)
        for candidate, raw_label in group:
            if candidate is winner:
                continue
            row = candidate.source_cell[0] if candidate.source_cell else None
            dropped_rows.setdefault(
                (
                    raw_label,
                    row,
                    f"同表同指标多行，合计行优先：保留 {winner.label!r} 所在行",
                ),
                None,
            )
    for raw_label, row, reason in dropped_rows:
        gaps.append(ExtractionGap(raw_label, reason, table_ordinal, row))
    return kept


def _is_blank_inline_total(candidate: FactCandidate, raw_label: str, metric: MetricDef) -> bool:
    """无文字合计只能由原格唯一概念证明，不从上一节名称或组成项目推断。"""
    from app.facts.xbrl import CONCEPT_MAP

    codes = {code for code, names in CONCEPT_MAP.items() if candidate.source_concept in names}
    return not raw_label and codes == {metric.code}


def extract_facts(
    tables: list[TableData], blocks: Iterable[BlockData] | None = None
) -> tuple[list[FactCandidate], list[ExtractionGap]]:
    """整份文档的通道 A 抽取。返回 `(candidates, gaps)`。

    `tables` 必须已经跑过 `apply_unit_inheritance`（TODO 5.6）：否则 `unit` / `scale`
    为空的表全部会因口径缺口进 `fact_gaps` —— 那是上一轮的结论，不是本轮的失败。
    `blocks` 给定时才解析 scope（小节措辞 + 文档级回退）。

    `gaps` 是 `ExtractionGap`（带表序号，行可空）而不是裸元组：它是
    `committer.record_extraction_gaps()` 的原料，没有出处的缺口落库也查不回来
    （F-02：曾经这些缺口全部留在调用方的 `_gaps` 里被丢掉）。
    """
    scopes = resolve_scopes(tables, blocks) if blocks is not None else {}
    candidates: list[FactCandidate] = []
    gaps: list[ExtractionGap] = []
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
    "resolve_column_scopes",
    "resolve_scopes",
]
