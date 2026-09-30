"""TODO 5.6 单位继承：表格的单位不只来自自己的网格。

## 要解决的问题

`_enrich_table` 只从**表内 hint 行**（`grid[:header_rows+2]`）识别单位，而真实申报里
单位声明经常**不在那张表的网格里**。2026-09-22 在 10 份真实 SEC 申报（1862 张表 /
102 张三大表）上实测：现状只覆盖 547/1862（29%）与三大表 68/102（67%）——
Apple 三大表全缺，因为 `(In millions, except number of shares ...)` 写在
文档别处的段落里。这件事在 P2 是硬伤：`facts.unit` / `scale` 是 NOT NULL，
单位识别率直接决定多少数字能进事实层。

## 采用的规则（实测依据见 `docs/reviews/2026-09-22-unit-inherit-rule-decision.md`）

三级 + 两道闸门：

1. **表自有单位优先且永不被覆盖**（表头里的声明比空口白话更具体）；
2. 否则取阅读顺序上**向前最近**的单位声明。来源两类，等价参与：
   标题/段落块（`detect_unit_declaration`，自带两道闸门）与前一张表自己识别到的单位
   —— 后者让 section 换量级自动往后传（jpm 一份申报里 billion ↔ million 切 25 次）；
3. 仍无则保持 `None`。**绝不默认 `scale=1`** —— 那就是猜。

明确**不做**的两件事（都不是懒，是被实测否掉的）：

- **不做"文档级默认单位"**：覆盖率看着最高（1836/1862 vs 本规则的 1772），但它会把
  **256 张本来有正确自有单位的表**盖成文档首个声明（`TableData.unit` 是权威证据，
  被段落里一句 `in millions` 覆盖 = 引入 1000 倍错误）。
- **不继承币种（`currency`）**：币种误判的后果与量级不同且更难看，且实测里
  "只有币种没有单位"的声明并不少，需要单独一轮实测后再定。

## 阅读顺序与"第 k 个 TABLE 块 = 第 k 张表"为什么是错的

`blocks` 对每个 `<table>` 都发一个 `BlockKind.TABLE` 块（`layout.py`），而
`tables_from` 会把不满 `MIN_ROWS` / `MIN_COLS` 的表**过滤掉** ——
jd-20f 实测 **618 个 TABLE 块 / 102 张表**（baba 85/84、msft 85/83 也都对不齐）。
所以对齐键必须是 `TableData.ordinal`：它是**过滤前**的原始 `<table>` 序号，
与 TABLE 块的下标一一对应。PDF 路径同样成立（`pdf_tables.extract_pages` 的
`ordinal` 是文档级连续序号，表格区域与表格按同一迭代顺序产出）。
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from app.ingest.models import BlockData, BlockKind, TableData
from app.ingest.normalize import detect_unit_declaration

# 只有这两类块能当"单位声明"的来源。TABLE 块的 text 为空（内容在 table_cells），
# FIGURE / FOOTNOTE / HEADER 是页眉页脚与图注噪声：页眉里的单位字样会污染整页。
_DECLARATION_BLOCKS = frozenset({BlockKind.TITLE, BlockKind.PARA})


def apply_unit_inheritance(tables: Sequence[TableData], blocks: Iterable[BlockData]) -> int:
    """在阅读顺序上向前传播单位；就地改写缺失单位的表，返回被补上的表数。

    同时给被补单位的表打 `unit_source = "inherited"`（F-06）—— 表自有的保持
    `"table"`。这个标记一路带到 `facts.unit_source`，是冲突消解给继承单位
    降权的依据。

    调用时机：**必须在 `_enrich_table` 之后**（表自有单位要先算出来，它既参与
    "永不覆盖"也参与"往后传"）。HTML 与 PDF 两条路径都适用 —— 对齐靠 `ordinal`
    契约，与来源无关。

    幂等：第二次调用时所有表都已有单位或仍是 None，结果不变。
    """
    by_ordinal: dict[int, TableData] = {table.ordinal: table for table in tables}
    if not by_ordinal:
        return 0
    # 最近一次"权威单位"（文本声明或某张表自有）。None = 还没遇到任何声明。
    current_unit: str | None = None
    current_scale: int | None = None
    inherited = 0
    table_block_index = 0

    for block in blocks:
        if block.block_type is BlockKind.TABLE:
            # TABLE 块下标 == 过滤前的 <table> 序号 == 该表的 ordinal。
            # 取不到说明那张表被 MIN_ROWS/MIN_COLS 过滤掉了：它不是声明来源，
            # 也**不重置** current（它只是没内容，不是"单位声明到此结束"）。
            ordinal = (
                block.source_table_ordinal
                if block.source_table_ordinal is not None
                else table_block_index
            )
            table = by_ordinal.get(ordinal)
            table_block_index += 1
            if table is None:
                continue
            if table.unit is not None:
                # 表自有单位最具体：往前传，压过更早的文本声明。
                current_unit, current_scale = table.unit, table.scale
            elif current_unit is not None:
                table.unit = current_unit
                table.scale = current_scale
                # F-06：继承来的单位打标。抽取层据此填 FactCandidate.unit_source，
                # 落库后 conflicts 消解可以给 inherited 降权 —— 此前这个区分是
                # committer 用 confidence<0.8 反推的（与"只写年份"的月份兜底
                # 混为一个数），表自有单位 + year 精度的表会被错标成 inherited。
                table.unit_source = "inherited"
                inherited += 1
            continue

        if block.block_type in _DECLARATION_BLOCKS:
            label, scale, kind = detect_unit_declaration(block.text)
            if label is not None and kind == "declaration":
                current_unit, current_scale = label, scale

    return inherited


__all__ = ["apply_unit_inheritance"]
