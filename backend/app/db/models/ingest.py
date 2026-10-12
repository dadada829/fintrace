"""L1 原始层：`documents` / `pages` / `blocks` / `tables` / `table_cells`（P1 落地）。

五张表一起建（ADR-0012）：它们在**同一个事务边界**内写入 —— 一次摄取要么整份
文档落库，要么一份都不落。"半份文档"（有 pages 没有 tables）如果可表达，
下游就必须处理它，而它没有任何业务含义。

## 字段与文档的对应关系（逐条可核对）

- `tables` 的 `data_col_start/end`、`statement_kind`、`extractor`、`extract_quality`
  与 `table_cells` 的 `norm_text` 来自 P1 前置验证的结论
  （ADR-0012 的 2026-09-19 更新、ARCHITECTURE §5.3）
- `table_cells` 存**展开后的矩形矩阵**（`n_rows × n_cols` 行），合并信息放在
  `row_span` / `col_span` 上；被覆盖的格是独立一行，`value_type = covered`
- `header_path` 可空：未识别出表头时是 `NULL` 而不是空数组
  （空数组会被读成"表头为空"）
- `bbox` 一律 jsonb：只在引用高亮时整取，不做范围查询

## 三处文档没写、但实现必须定下来的选择

1. **枚举用 VARCHAR + CHECK（`native_enum=False`）而不是 PG 原生 ENUM**：
   原生类型加成员要 `ALTER TYPE ... ADD VALUE`，而 `statement_kind` 这类枚举
   在 P2/P5 大概率会长出新成员（如权益变动表）。约束力相同，改起来便宜得多。
2. **`tables.doc_id` + `tables.ordinal`**：结构化申报源（HTML）没有页的概念，
   `page_no` 为 `NULL`，没有这两个字段就无法定位"哪份文档的第几张表"。
3. **`documents.parse_warnings`**：`ParseResult.warnings` 的留痕。抽取过程的降级
   （"结构化源里没找到表，已回退 PDF"）必须能事后查，否则"质量为什么低"永远
   查不出来 —— 这是 ADR-0014 反复强调的那条教训。

## 刻意**不**放进 L1 的东西

摄取任务的进度与状态（`pending/parsing/done/failed`、中断续跑的水位）不进
`documents`：L1 的契约是"一次写入、不可变"，而进度是高频可变状态。
它需要一个独立的任务表，属于 P1 摄取编排那一节的范围（尚未定，见 TODO）。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_column
from app.ingest.models import BlockKind, CellKind, Extractor, SourceKind, StatementKind

# 数值列的精度：18 位整数 + 10 位小数。财报里的极端量级（万亿级货币单位）
# 与百分比/比率都能装下，且 `Decimal` ↔ `numeric` 不做隐式转换。
VALUE_NUMERIC = Numeric()


def _uuid_pk() -> Mapped[uuid.UUID]:
    """主键：`gen_random_uuid()`（PG13+ 内置，不需要 pgcrypto 扩展）。

    用数据库侧默认值而不是应用侧 `uuid4()`：`make sql` 打印的离线 SQL
    与实际执行的 DDL 才会完全一致（离线 SQL 里不会出现"应用生成的 id"）。
    """
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


class Document(Base):
    """一份被摄取的文档。L1 的根，其余四张表都挂在它下面。"""

    __tablename__ = "documents"

    doc_id: Mapped[uuid.UUID] = _uuid_pk()
    file_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="内容 sha256（十六进制）；幂等去重的键，重复上传直接命中已有文档",
    )
    filename: Mapped[str | None] = mapped_column(String(300), nullable=True)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    source_kind: Mapped[SourceKind] = mapped_column(
        enum_column(SourceKind, "source_kind"),
        nullable=False,
        comment="html_filing（主路径）/ native_pdf（回退路径）",
    )
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    extractor: Mapped[Extractor | None] = mapped_column(
        enum_column(Extractor, "extractor"),
        nullable=True,
        comment="该文档实际使用的抽取器；按来源统计质量时需要（ADR-0014）",
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("1"), comment="更正公告等产生新版本"
    )
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.doc_id", ondelete="SET NULL"),
        nullable=True,
        comment="本版本取代的旧版本；构成版本链",
    )
    parse_warnings: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=sa.text("'[]'::jsonb"),
        comment="抽取期的降级留痕（ParseResult.warnings）",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Page(Base):
    """一页的版面元数据（PDF 路径才有；HTML 申报不产生页）。"""

    __tablename__ = "pages"

    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.doc_id", ondelete="CASCADE"),
        primary_key=True,
    )
    page_no: Mapped[int] = mapped_column(Integer, primary_key=True, comment="1 起")
    width: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True, comment="PDF 点；写入方由 float 转 Decimal"
    )
    height: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    text_layer_ok: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=sa.text("true"),
        comment="false 表示需要 OCR（扫描件）",
    )
    render_key: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="页面渲染图在对象存储里的 key（高亮用）"
    )


class Block(Base):
    """版面块（P1 的 block 切分产出的单位，也是 chunker 的输入）。"""

    __tablename__ = "blocks"

    block_id: Mapped[uuid.UUID] = _uuid_pk()
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False
    )
    # 可空：HTML 源没有页的概念（与 tables.page_no 同理）
    page_no: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="可空：HTML 源无页概念"
    )
    block_type: Mapped[BlockKind] = mapped_column(
        enum_column(BlockKind, "block_kind"), nullable=False
    )
    bbox: Mapped[list[float] | None] = mapped_column(JSONB, nullable=True, comment="[x0,y0,x1,y1]")
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, comment="阅读顺序")
    source_table_ordinal: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="TABLE 块对应的源表序号；不依赖阅读顺序计数推断"
    )
    parent_block_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("blocks.block_id", ondelete="SET NULL"),
        nullable=True,
        comment="标题树的父子关系（切片用）",
    )
    text: Mapped[str | None] = mapped_column(Text, nullable=True, comment="归一化后的文本")
    source_anchor: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment=(
            "HTML 可重放源锚点（完整元素链+链内发射序号，2026-10-05 ADR-0029 §3）；"
            "PDF 块为 NULL（定位走 page+bbox+引文哈希）；存量 HTML 块未回填（无原始 HTML）"
        ),
    )

    __table_args__ = (
        # 只有唯一索引。(doc_id, order_index) 上再挂一个非唯一索引是纯写放大：
        # blocks 是 L1 写入量最大的表，每次 INSERT/UPDATE 都要多维护一棵**键完全
        # 相同**的 btree，而非唯一索引不提供唯一索引没有的任何查询能力。
        #
        # 注意别说"查询计划永远优先选唯一索引"——实测（explain on 11723 行真实库）
        # planner 会选中这个非唯一索引：两者同键集、同选择性，它当时体积更小。
        # 所以删它的理由**不是**"它不会被用"，而是"用它和用唯一索引是等价的，
        # 而维护两棵等价的树没有意义"。删掉后同一批查询由 uq_blocks_doc_order 承接。
        #
        # 历史：P1 基线是 (doc_id, page_no, order_index)；page_no 可空且大多为
        # NULL（HTML 源无页概念），进索引没有选择性，20261005_1200 把它收敛成
        # (doc_id, order_index)——收敛完就与 uq_blocks_doc_order 逐字相同了。
        # 那一步该直接删掉索引，而不是换个列集留着；名字里的 page_no 也早已不在
        # 列集里，按名做 DROP / EXPLAIN 判断会被带偏。删除迁移见
        # 20261011_0200_p3_drop_dup_idx。
        Index("uq_blocks_doc_order", "doc_id", "order_index", unique=True),
    )


class Table(Base):
    """一张逻辑表（跨页合并后）。

    与 `app.ingest.models.TableData` 一一对应，但**矩阵本身不在这里**：
    单元格在 `table_cells` 里按展开后的矩形存放，本表只存元数据与质量标志。
    """

    __tablename__ = "tables"

    table_id: Mapped[uuid.UUID] = _uuid_pk()
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False
    )
    page_no: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="可空：HTML 源无页概念，定位靠 doc_id + ordinal"
    )
    ordinal: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="在源文档中的序号（0 起），高亮的寻址键"
    )
    title: Mapped[str | None] = mapped_column(Text, nullable=True, comment="如“合并资产负债表”")
    n_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    n_cols: Mapped[int] = mapped_column(Integer, nullable=False)
    header_rows: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("0"), comment="0 = 未识别出表头"
    )
    data_col_start: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("0"), comment="有效列范围 [start, end)"
    )
    data_col_end: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    statement_kind: Mapped[StatementKind] = mapped_column(
        enum_column(StatementKind, "statement_kind"),
        nullable=False,
        server_default=sa.text("'other'"),
    )
    extractor: Mapped[Extractor] = mapped_column(
        enum_column(Extractor, "extractor"), nullable=False
    )
    extract_quality: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=sa.text("'{}'::jsonb"),
        comment="is_rectangular / numeric_ratio / anchor_hits —— 质量闸门的输出",
    )
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="如 千元 / million")
    scale: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="如 1000")
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    period_hint: Mapped[str | None] = mapped_column(String(100), nullable=True)
    spans_pages: Mapped[list[int]] = mapped_column(
        ARRAY(Integer),
        nullable=False,
        server_default=sa.text("'{}'::int[]"),
        comment="跨页表的页码",
    )
    source_pages: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True, comment="逻辑行 → 原始页码+bbox 的映射（跨页还原关键）"
    )

    __table_args__ = (
        Index("ix_tables_doc_id_statement_kind", "doc_id", "statement_kind"),
        Index("ix_tables_doc_id_ordinal", "doc_id", "ordinal", unique=True),
    )


class TableCell(Base):
    """单元格。存**展开后的完整矩形矩阵**（`n_rows × n_cols` 行）。

    为什么不省这一点空间（ADR-0012 的语义澄清第 1 条）：下游最主要的访问模式是
    "逻辑坐标 (row_idx, col_idx) → 取值 / 取 bbox"，展开后是一次索引命中；
    不展开则每次都要做"该坐标是否落在某个 span 内"的范围查询。
    最大观测规模（JPMorgan 单份约 12 万单元格）在 PG 里只有几 MB 量级。
    """

    __tablename__ = "table_cells"

    cell_id: Mapped[uuid.UUID] = _uuid_pk()
    table_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tables.table_id", ondelete="CASCADE"), nullable=False
    )
    row_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    col_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    row_span: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("1"), comment="只写在锚点格上"
    )
    col_span: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("1"))
    header_path: Mapped[list[str] | None] = mapped_column(
        ARRAY(Text), nullable=True, comment="多级表头路径；未识别出表头时为 NULL（非空数组）"
    )
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True, comment="原文，保真")
    norm_text: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="归一化文本（弯引号 → 直引号等），锚点与数值解析都用它"
    )
    value_num: Mapped[Decimal | None] = mapped_column(
        VALUE_NUMERIC, nullable=True, comment="归一后的数值；括号负数、破折号已处理"
    )
    value_type: Mapped[CellKind] = mapped_column(
        enum_column(CellKind, "cell_kind"),
        nullable=False,
        server_default=sa.text("'empty'"),
        comment="covered（被合并覆盖）与 empty（源表确实为空）必须区分",
    )
    is_header: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=sa.text("false")
    )
    bbox: Mapped[list[float] | None] = mapped_column(
        JSONB, nullable=True, comment="被覆盖格取锚点格 bbox，保证任何格都能反查坐标"
    )
    page_no: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="跨页表中该行所在页"
    )

    __table_args__ = (
        UniqueConstraint(
            "table_id", "row_idx", "col_idx", name="uq_table_cells_table_id_row_idx_col_idx"
        ),
        Index("ix_table_cells_table_id_value_type", "table_id", "value_type"),
    )


__all__ = ["Block", "Document", "Page", "Table", "TableCell"]
