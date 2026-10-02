"""表头行探测与 `header_path` 生成。

## 为什么表头深度不能只看行结构（实测结论）

第一版按"连续多少行不含数字"推断表头深度，结果**封面页、目录页被算成
4~6 级表头**：

```text
aapl-10k depth=3 → ['Part I', ...] / ['Item 1.', 'Item 1.', 'Business', ...]   ← 目录页
baba-20f depth=6 → ['(Mark One)', ...] / ['REGISTRATION STATEMENT', ...]        ← 封面页
```

真实财务表的表头深度分布是 1~6 级（实测：depth=1 21.9%、2 34.0%、3 17.3%、
4 14.8%、5 5.2%、6 6.7%），所以"深度大"本身不是错误信号。

因此本模块的策略是：**先由调用方确认"这是已知报表"（`statement_kind != other`），
再在表内探测表头**。未识别出表头时 `header_rows = 0`、`header_path = NULL`
（不是空数组 —— 空数组会被误读成"表头为空"）。

## `header_path` 的语义

对第 `c` 列，取表头各行在该列的文本，自左向右用 ` / ` 连接，例如
`"流动资产 / 应收账款"`（ARCHITECTURE §5 的例子是 `{流动资产,应收账款}`，
这里用同一种"自顶向下"顺序，只是用单字符串承载多级，便于放进 `text[]` 的每一项）。
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.ingest.models import Extractor, TableData
from app.ingest.normalize import is_blank, normalize_text, parse_number
from app.ingest.quality import table_text

# 最多探测多少行作为表头：实测最深 6 级，留一点余量。
MAX_HEADER_ROWS = 8

# 表头行里出现这些词时，"这一行是表头"的置信度很高
_PERIOD_WORDS = (
    "year ended",
    "years ended",
    "period ended",
    "as of",
    "quarter ended",
    "fiscal year",
    "本期",
    "本报告期",
    "期末",
    "年度",
)


def looks_like_header_row(row: list[str | None]) -> bool:
    """判断某一行是否像表头行。

    三条独立判据（满足其一即可），都来自实测：
    1. **不含数字**：表头基本是文字（期间、单位、科目维度）；
       这是主判据，但单独使用会把"封面页/目录页"也算进来（见模块 docstring）。
    2. **含期间词**：`Year Ended June 30,` / `期末` 这类，是强信号。
    3. **数字全为年份**（ADR-0016 第二/四轮实测补丁）：行内**所有数字**都是
       1900~2100 的整数即可——文本碎片允许（JPM 把 `December 31,` 与 `2025`
       分在两个格；AAPL/BABA 的裸年份 `2025` 行）。年份被 `parse_number`
       当成数字后骗过判据 1（与 TODO 5.3 的裸年份粒度同根）；
       页码是 1~999，与年份区间不相交，目录签名不受影响。

    注意第 1 条的反面不成立：数据行里也有纯文字行（分部名称、科目名），
    所以本函数只用于"从第 0 行往下连续探测"，不能独立成判据。
    """
    texts = [c for c in row if c is not None and not is_blank(c)]
    if not texts:
        return False
    if any(word in normalize_text(" ".join(texts)).lower() for word in _PERIOD_WORDS):
        return True
    # "不含数字"：用 parse_number 而不是正则，保证与数值解析口径一致
    if all(parse_number(c) is None for c in texts):
        return True
    values = [parse_number(c) for c in texts]
    return all(
        value is None
        or (value == value.to_integral_value() and Decimal(1900) <= value <= Decimal(2100))
        for value in values
    )


def detect_header_rows(table: TableData, *, max_rows: int = MAX_HEADER_ROWS) -> int:
    """探测表头行数（0 表示判定为"没有表头"）。

    规则：**跳过前导空行后**，连续计数 `looks_like_header_row` 的行；
    但**必须紧接着出现数据行**才认为前面那些是表头 —— 否则整张表都是文字
    （封面页、目录页、分部名称表），此时返回 0。

    为什么必须先跳过前导空行：真实申报的三大表第 0 行**整行为空**
    （实测 aapl-10k 的 62 张表里 54 张、msft-10k 的 83 张里 80 张如此），
    不跳过则深度直接停在 0，`header_path` 永远是 NULL ——
    而"表头还原没做"和"这张表没有表头"在结果上无法区分。

    返回值按**下标语义**给出（含被跳过的空行）：`header_rows = N` 的含义是
    "前 N 行属于表头"，下游据此标 `is_header`，所以空行也要算进去。
    """
    rows = table.grid[:max_rows]
    start = 0
    while start < len(rows) and all(is_blank(cell) for cell in rows[start]):
        start += 1
    depth = 0
    for row in rows[start:]:
        # DOM 空白是排版；PDF provider 的空行是原行边界，续表裁剪依赖它。
        html_spacer = table.extractor == Extractor.HTML_TABLE and all(
            is_blank(cell) for cell in row
        )
        if html_spacer or looks_like_header_row(row):
            depth += 1
            continue
        break
    if depth == 0 or start + depth >= len(table.grid):
        return 0
    # 表头之后必须真的有数据行（含数字），否则不是财务表结构
    has_data_after = any(
        parse_number(cell) is not None
        for row in table.grid[start + depth : start + depth + 5]
        for cell in row
        if not is_blank(cell)
    )
    return start + depth if has_data_after else 0


def _colspan_covered_texts(table: TableData, *, header_rows: int) -> dict[tuple[int, int], str]:
    """表头区内"被 colspan 覆盖的格"→ 锚点格文本的稀疏映射。

    `spans` 只登记锚点格；横向继承需要的是**反查**：覆盖格 (r, c) 的文本在哪。
    锚点文本为空的（比如第 0 行整行是 colspan 占位空白）不传播 —— 空白不是标签。
    """
    covered: dict[tuple[int, int], str] = {}
    for (anchor_row, anchor_col), (_row_span, col_span) in table.spans.items():
        if anchor_row >= header_rows or col_span <= 1:
            continue
        row = table.grid[anchor_row] if anchor_row < len(table.grid) else []
        anchor_cell = row[anchor_col] if anchor_col < len(row) else None
        if anchor_cell is None:
            continue
        text = normalize_text(anchor_cell) or None
        if text is None:
            continue
        for col in range(anchor_col + 1, min(anchor_col + col_span, table.n_cols)):
            covered[(anchor_row, col)] = text
    return covered


def header_path_levels(table: TableData) -> dict[int, list[str]]:
    """为每一列生成 `header_path` 的**分级**形式：`{col_idx: [层1, 层2, ...]}`。

    落库用分级形式（`table_cells.header_path` 是 `text[]`，ARCHITECTURE §5 的例子是
    `{流动资产,应收账款}`）—— 不存拼接后的字符串再切回来，因为某一级本身就可能含
    `" / "`，切分会引入歧义。需要一整串展示时用 `build_header_paths`。

    对被合并覆盖的格（`None`）按两个方向还原文本，缺一不可：

    - **横向（colspan）**：同行覆盖它的锚点格文本直接继承 —— `["2024", None, None]`
      表示"2024 覆盖了这三列"，所以三列的 path 都应含 2024。只做纵向的话，
      合并单元格右侧的列会丢掉自己的期间标签（SEC 申报的期间行/主体行经常横跨
      多列，如 BABA 20-F 的 Company/Parent）。
    - **纵向（rowspan）**：解析时 rowspan 的文本已写进锚点列的下一行；但**跨列
      rowspan 锚点**的被覆盖列在下一行是 `None`，此时沿用本列上一行的解析结果。
      横向解析出的文本也要回填进来，组合情形才能继续向下传。

    无表头（`header_rows == 0`）时返回空 dict —— 对应落库 `header_path = NULL`
    （不是空数组，空数组会被读成"表头为空"）。
    """
    if table.header_rows <= 0:
        return {}
    n_header = min(table.header_rows, len(table.grid))
    colspan_texts = _colspan_covered_texts(table, header_rows=n_header)
    levels: dict[int, list[str]] = {}
    for col in range(table.n_cols):
        parts: list[str] = []
        last_text: str | None = None
        for row_idx in range(n_header):
            row = table.grid[row_idx]
            cell = row[col] if col < len(row) else None
            if cell is None:
                # 被合并覆盖：先横向取同行 colspan 锚点的文本，取不到再纵向沿用
                text = colspan_texts.get((row_idx, col)) or last_text
                if text is not None:
                    last_text = text
            else:
                text = normalize_text(cell) or None
                last_text = text
            if text and text not in parts:
                parts.append(text)
        if parts:
            levels[col] = parts
    for col, label in table.period_labels.items():
        levels[col] = [label]
    return levels


def build_header_paths(table: TableData) -> dict[int, str]:
    """`header_path` 的字符串形式（如 `"流动资产 / 应收账款"`），供展示与切片文本使用。"""
    return {col: " / ".join(parts) for col, parts in header_path_levels(table).items()}


def annotate_headers(table: TableData) -> TableData:
    """就地写入 `header_rows`（`header_path` 由 `build_header_paths` 按需生成）。"""
    table.header_rows = detect_header_rows(table)
    return table


# ---------------------------------------------------------------------------
# 弱路径（ADR-0016）：other 表的表头探测
# ---------------------------------------------------------------------------

LOOSE_MAX_HEADER_ROWS = 7
_TOC_WINDOW = 8  # 目录签名检查的窗口行数
_TOC_MIN_MATCHES = 3  # 窗口内至少多少行命中"页码签名"
_COVER_SIGNATURES = (  # 封面页的监管标准措辞（table_text 已归一化为小写）
    "state or other jurisdiction",
    "commission file number",
)
_ROMAN_NUMERAL_RE = re.compile(r"[ivxlcdm]{1,8}")
_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def _is_small_page_number(value: Decimal) -> bool:
    return value == value.to_integral_value() and Decimal(1) <= value <= Decimal(999)


def _roman_page_value(text: str) -> int | None:
    """前置目录的罗马数字页码（'ii' / 'iv' / 'vi'…，实测 BABA 20-F）。

    罗马数字被 parse_number 判为文字，整数页码签名看不到它们；
    这里单独识别，让目录签名覆盖前置目录形态。限 8 字符防误伤单词。
    """
    lowered = text.strip().lower()
    if not lowered or _ROMAN_NUMERAL_RE.fullmatch(lowered) is None:
        return None
    total = 0
    for ch in lowered:
        total += _ROMAN_VALUES[ch]
    return total if total > 0 else None


def _looks_like_toc(table: TableData, header_rows: int) -> bool:
    """目录 / exhibit index 签名（ADR-0016）。

    目录页的形态：标签列 + 一列**页码**（1~999 小整数、无千分位、位于行末、
    随行号单调递增；前置目录用罗马数字 `ii` / `iv` / `vi`——被 parse_number
    判为文字，需单独识别）。真实财务表的数字要么带千分位（4 位以上），要么
    多列并存——与签名不重叠。窗口内命中 ≥ 3 行即判目录。

    为什么不用总行数门槛：实测 MSFT 目录 64 行、而短目录只有 4 行——
    "≥3 行命中"本身与行数无关。
    """
    matches_int: list[tuple[int, Decimal]] = []
    matches_roman: list[tuple[int, Decimal]] = []
    for row in table.grid[header_rows : header_rows + _TOC_WINDOW]:
        cells = [(c, x) for c, x in enumerate(row) if x is not None and not is_blank(x)]
        if not cells:
            continue
        nums: list[tuple[int, Decimal]] = []
        for col, cell in cells:
            value = parse_number(cell)
            if value is not None:
                nums.append((col, value))
        last_col, last_cell = cells[-1]
        last_text = last_cell or ""
        if len(nums) == 1 and nums[0][0] == last_col and _is_small_page_number(nums[0][1]):
            matches_int.append((last_col, nums[0][1]))
        elif len(nums) == 0:
            roman = _roman_page_value(last_text)
            if roman is not None:
                matches_roman.append((last_col, Decimal(roman)))

    def _same_col_monotonic(ms: list[tuple[int, Decimal]]) -> bool:
        if len(ms) < _TOC_MIN_MATCHES or len({col for col, _ in ms}) != 1:
            return False
        values = [value for _, value in ms]
        return all(values[i] <= values[i + 1] for i in range(len(values) - 1))

    # 罗马页码（ii, iv, v）之后接阿拉伯页码（1, 3）会打破全局单调——
    # 两种页码各自单调即可。
    return _same_col_monotonic(matches_int) or _same_col_monotonic(matches_roman)


def _looks_like_cover(table: TableData) -> bool:
    """封面页签名：监管标准措辞（实测 aapl/jpm 封面靠股本数骗过强判据）。"""
    text = table_text(table)
    return any(signature in text for signature in _COVER_SIGNATURES)


def detect_header_rows_loose(table: TableData) -> int:
    """other 表的弱路径表头探测（ADR-0016）：强判据 + 目录/封面否决 + 深度上限。

    强路径（statement_kind != other）的语义门控把实测 938/994（94%）的表挡在
    表头还原之外，而附注/分部表的行切片同样需要 header_path。本函数复用强判据，
    外加三道只有弱路径才需要的防线（全部来自 5 份真实样本的实测误报形态）：

    1. **目录签名**：`_looks_like_toc`——页码列能骗过"表头后必须跟数据行"
       （实测 7 张，含 MSFT 64 行目录的穿插 `PART I` 形态与 BABA 前置目录的
       罗马数字页码 `ii`/`iv`）；
    2. **封面签名**：封面表带股本数等数字，会骗出 3 级"表头"（aapl/jpm 各 1 张）；
    3. **深度上限 7**：实测深度 5~7 多为真实深表头（JPM 三个月/HQLA 表、
       BABA 双语表、JD F-page 的 Notes/ASSETS 层级），8 多为索引/稀疏噪声——
       超过即**整体放弃**（不截断：截断会把数据行错标成表头，比没有表头更糟）。

    已知残留（接受，见 ADR-0016 §实测）：exhibit index / 高管名录这类纯文字
    数据行会让表头过延（实测 28 张），但第一级列头仍正确，内容价值低。
    """
    raw = detect_header_rows(table)
    if raw == 0:
        return 0
    if _looks_like_toc(table, raw) or _looks_like_cover(table):
        return 0
    # 这里限制的是内容层级；源表的排版空行不会增加表头层级。
    content_depth = (
        sum(not all(is_blank(cell) for cell in row) for row in table.grid[:raw])
        if table.extractor == Extractor.HTML_TABLE
        else raw
    )
    if content_depth > LOOSE_MAX_HEADER_ROWS:
        return 0
    return raw


__all__ = [
    "LOOSE_MAX_HEADER_ROWS",
    "MAX_HEADER_ROWS",
    "annotate_headers",
    "build_header_paths",
    "detect_header_rows",
    "detect_header_rows_loose",
    "header_path_levels",
    "looks_like_header_row",
]
