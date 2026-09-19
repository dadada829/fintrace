"""P1：L1 原始层五张表（documents / pages / blocks / tables / table_cells）。

字段依据：ARCHITECTURE §5.3 的 L1 字段表 + ADR-0012 的 2026-09-19 更新
（P1 前置验证的结论：`data_col_start/end`、`statement_kind`、`extractor`、
`extract_quality`、`norm_text`、`covered` 语义）。ADR-0012 明确写了
"P1 建表时直接按更新后的定义写，不需要写迁移改结构" —— 所以这里一次到位。

三个与 ORM 模型（`app/db/models/ingest.py`）必须保持一致、也**刻意不 import 它**
的点（迁移脚本要能在模型继续演进之后照旧跑起来，这是迁移的基本纪律）：

1. **枚举列一律 VARCHAR + CHECK**（`native_enum=False` + `create_constraint=True`）。
   不用 PG 原生 ENUM：原生类型加成员要 `ALTER TYPE ... ADD VALUE`，而
   `statement_kind` 这类枚举在 P2/P5 会长新成员（如权益变动表）。
2. **主键默认值 `gen_random_uuid()`**（PG13+ 内置）：离线 SQL（`make sql`）
   与实际执行的 DDL 才能完全一致。
3. **`tables` 有 `doc_id` + `ordinal`**：结构化申报源（HTML）没有页，
   `page_no` 为 NULL，靠这两个字段定位"哪份文档的第几张表"。

列注释与 ORM 侧逐字一致（照抄 `app/db/models/ingest.py` 的 `comment=`）：
两处文案不一致时，"哪个才是权威说明"没有答案，最后两边都不可信。

`downgrade` 会删掉五张表（含数据）：这是 P1 的初始建表，没有"保留数据"的回退语义。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260919_1930_p1_l1_tables"
down_revision: str | None = "20250917_1200_p0_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enum(name: str, *values: str) -> sa.Enum:
    """VARCHAR + CHECK 形式的枚举列（与 ORM 侧 `_enum_column` 等价）。"""
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _uuid(name: str, **kwargs: object) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), **kwargs)  # type: ignore[arg-type]


def upgrade() -> None:
    # ------------------------------------------------------------------ documents
    op.create_table(
        "documents",
        _uuid("doc_id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "file_hash",
            sa.String(length=64),
            nullable=False,
            comment="内容 sha256（十六进制）；幂等去重的键，重复上传直接命中已有文档",
        ),
        sa.Column("filename", sa.String(length=300), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "source_kind",
            _enum("source_kind", "html_filing", "native_pdf", "unknown"),
            nullable=False,
            comment="html_filing（主路径）/ native_pdf（回退路径）",
        ),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "extractor",
            _enum("extractor", "html_table", "pdf_lines", "pdf_text"),
            nullable=True,
            comment="该文档实际使用的抽取器；按来源统计质量时需要（ADR-0014）",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
            comment="更正公告等产生新版本",
        ),
        _uuid("supersedes_id", nullable=True, comment="本版本取代的旧版本；构成版本链"),
        sa.Column(
            "parse_warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
            comment="抽取期的降级留痕（ParseResult.warnings）",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["documents.doc_id"],
            name="fk_documents_supersedes_id_documents",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("file_hash", name="uq_documents_file_hash"),
    )

    # ----------------------------------------------------------------------- pages
    op.create_table(
        "pages",
        _uuid("doc_id", primary_key=True, nullable=False),
        sa.Column("page_no", sa.Integer(), primary_key=True, comment="1 起"),
        sa.Column(
            "width",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
            comment="PDF 点；写入方由 float 转 Decimal",
        ),
        sa.Column("height", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column(
            "text_layer_ok",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
            comment="false 表示需要 OCR（扫描件）",
        ),
        sa.Column(
            "render_key",
            sa.String(length=500),
            nullable=True,
            comment="页面渲染图在对象存储里的 key（高亮用）",
        ),
        sa.ForeignKeyConstraint(
            ["doc_id"],
            ["documents.doc_id"],
            name="fk_pages_doc_id_documents",
            ondelete="CASCADE",
        ),
    )

    # ---------------------------------------------------------------------- blocks
    op.create_table(
        "blocks",
        _uuid("block_id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _uuid("doc_id", nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=True, comment="可空：HTML 源无页概念"),
        sa.Column(
            "block_type",
            _enum("block_kind", "title", "para", "table", "figure", "footnote", "header", "footer"),
            nullable=False,
        ),
        sa.Column(
            "bbox",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="[x0,y0,x1,y1]",
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, comment="阅读顺序"),
        _uuid("parent_block_id", nullable=True, comment="标题树的父子关系（切片用）"),
        sa.Column("text", sa.Text(), nullable=True, comment="归一化后的文本"),
        sa.ForeignKeyConstraint(
            ["doc_id"], ["documents.doc_id"], name="fk_blocks_doc_id_documents", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["parent_block_id"],
            ["blocks.block_id"],
            name="fk_blocks_parent_block_id_blocks",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_blocks_doc_id_page_no_order_index", "blocks", ["doc_id", "page_no", "order_index"]
    )

    # ---------------------------------------------------------------------- tables
    op.create_table(
        "tables",
        _uuid("table_id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _uuid("doc_id", nullable=False),
        sa.Column(
            "page_no",
            sa.Integer(),
            nullable=True,
            comment="可空：HTML 源无页概念，定位靠 doc_id + ordinal",
        ),
        sa.Column(
            "ordinal",
            sa.Integer(),
            nullable=False,
            comment="在源文档中的序号（0 起），高亮的寻址键",
        ),
        sa.Column("title", sa.Text(), nullable=True, comment="如“合并资产负债表”"),
        sa.Column("n_rows", sa.Integer(), nullable=False),
        sa.Column("n_cols", sa.Integer(), nullable=False),
        sa.Column(
            "header_rows",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
            comment="0 = 未识别出表头",
        ),
        sa.Column(
            "data_col_start",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
            comment="有效列范围 [start, end)",
        ),
        sa.Column("data_col_end", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "statement_kind",
            _enum("statement_kind", "balance_sheet", "income_statement", "cash_flow", "other"),
            nullable=False,
            server_default=sa.text("'other'"),
        ),
        sa.Column(
            "extractor",
            _enum("extractor", "html_table", "pdf_lines", "pdf_text"),
            nullable=False,
        ),
        sa.Column(
            "extract_quality",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="is_rectangular / numeric_ratio / anchor_hits —— 质量闸门的输出",
        ),
        sa.Column("unit", sa.String(length=50), nullable=True, comment="如 千元 / million"),
        sa.Column("scale", sa.Integer(), nullable=True, comment="如 1000"),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("period_hint", sa.String(length=100), nullable=True),
        sa.Column(
            "spans_pages",
            postgresql.ARRAY(sa.Integer()),
            nullable=False,
            server_default=sa.text("'{}'::int[]"),
            comment="跨页表的页码",
        ),
        sa.Column(
            "source_pages",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="逻辑行 → 原始页码+bbox 的映射（跨页还原关键）",
        ),
        sa.ForeignKeyConstraint(
            ["doc_id"], ["documents.doc_id"], name="fk_tables_doc_id_documents", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_tables_doc_id_statement_kind", "tables", ["doc_id", "statement_kind"])
    op.create_index("ix_tables_doc_id_ordinal", "tables", ["doc_id", "ordinal"])

    # ----------------------------------------------------------------- table_cells
    op.create_table(
        "table_cells",
        _uuid("cell_id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _uuid("table_id", nullable=False),
        sa.Column("row_idx", sa.Integer(), nullable=False),
        sa.Column("col_idx", sa.Integer(), nullable=False),
        sa.Column(
            "row_span",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
            comment="只写在锚点格上",
        ),
        sa.Column("col_span", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "header_path",
            postgresql.ARRAY(sa.Text()),
            nullable=True,
            comment="多级表头路径；未识别出表头时为 NULL（非空数组）",
        ),
        sa.Column("raw_text", sa.Text(), nullable=True, comment="原文，保真"),
        sa.Column(
            "norm_text",
            sa.Text(),
            nullable=True,
            comment="归一化文本（弯引号 → 直引号等），锚点与数值解析都用它",
        ),
        sa.Column(
            "value_num",
            sa.Numeric(precision=28, scale=10),
            nullable=True,
            comment="归一后的数值；括号负数、破折号已处理",
        ),
        sa.Column(
            "value_type",
            _enum("cell_kind", "number", "text", "date", "percent", "empty", "covered"),
            nullable=False,
            server_default=sa.text("'empty'"),
            comment="covered（被合并覆盖）与 empty（源表确实为空）必须区分",
        ),
        sa.Column("is_header", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "bbox",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="被覆盖格取锚点格 bbox，保证任何格都能反查坐标",
        ),
        sa.Column("page_no", sa.Integer(), nullable=True, comment="跨页表中该行所在页"),
        sa.ForeignKeyConstraint(
            ["table_id"],
            ["tables.table_id"],
            name="fk_table_cells_table_id_tables",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "table_id",
            "row_idx",
            "col_idx",
            name="uq_table_cells_table_id_row_idx_col_idx",
        ),
    )
    op.create_index("ix_table_cells_table_id_value_type", "table_cells", ["table_id", "value_type"])


def downgrade() -> None:
    op.drop_index("ix_table_cells_table_id_value_type", table_name="table_cells")
    op.drop_table("table_cells")
    op.drop_index("ix_tables_doc_id_ordinal", table_name="tables")
    op.drop_index("ix_tables_doc_id_statement_kind", table_name="tables")
    op.drop_table("tables")
    op.drop_index("ix_blocks_doc_id_page_no_order_index", table_name="blocks")
    op.drop_table("blocks")
    op.drop_table("pages")
    op.drop_table("documents")
