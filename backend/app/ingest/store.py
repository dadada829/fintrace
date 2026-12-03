"""把一次解析结果落库到 L1 五张表 + L2 chunks。

分工：解析层（`app/ingest/*`）不依赖 db 层，落库是**这一层**的职责 ——
ADR-0008 的可替换接口约定与 `TableData.iter_cells` 的注释都写明了这一点。

## 四条设计约定

1. **幂等**：`file_hash`（内容 sha256）是去重的键。命中已有文档时**不重复写入**，
   直接返回已有的 `doc_id`（P1 要求"重复上传直接命中已有文档"）。并发上传同一份
   内容时的竞态由插入处的 SAVEPOINT 兜底：输掉 IntegrityError 的一方重查后
   改判为幂等命中（见 `store_document` 内注释）。
2. **事务由调用方给**：本模块不自建事务、不 commit —— 用 `session_scope()`
   （正常退出 commit、异常 rollback）。理由：L1 五张表与 chunks 必须在**同一个**
   事务里写（切片与 L1 原始数据来自同一次解析，半份切片没有业务含义），而
   "到底哪一层提交的"如果同时在两处存在，出问题时无法推理。
3. **单元格/切片批量插入**：用 `session.execute(insert(TableCell), rows)` 走
   SQLAlchemy 的 insertmanyvalues 批量路径，而不是 12 万次 `session.add()` ——
   真实规模（JPMorgan 单份 5873 张表）下这是几秒与几分钟的差别。
4. **id 的生成方式分两种**：`documents` 用数据库默认值（`gen_random_uuid()`）+
   `RETURNING`；`tables` 用应用侧 `uuid4()` —— 因为单元格行必须先拿到 `table_id`
   才能一起批量写，而多行 `INSERT ... RETURNING` 的返回顺序不保证。

版面块通过 `build_block_rows` 同事务写入；PDF 续表保守合并后，
`source_pages` 保存每个逻辑行的原始页码、单元格 bbox 与原始表/行列映射。

chunks（L2）与 L1 同事务写入但它本身是**可重建层**——切片模板变化可整表删除
重建（ADR-0017"模板即契约"）；embedding / FTS 属 P3，另行落库。
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from decimal import Decimal

from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.tables import ChunkType, chunk_table
from app.chunking.text import TextChunk, text_chunks
from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.facts.authority import table_authority
from app.facts.source_semantics import source_metric_contexts, source_row_label
from app.ingest.header import header_path_levels
from app.ingest.models import BlockData, BlockKind, Extractor, ParseResult, StatementKind, TableData
from app.ingest.normalize import classify_cell, parse_number
from app.ingest.periods import source_column_roles
from app.observability.logging import get_logger

_logger = get_logger("fintrace.ingest")


@dataclass(frozen=True)
class StoreOutcome:
    """落库结果。`created=False` 表示命中了幂等去重（没有重复写入）。"""

    doc_id: uuid.UUID
    created: bool
    n_pages: int = 0
    n_tables: int = 0
    n_cells: int = 0
    n_chunks: int = 0
    n_blocks: int = 0


def content_hash(data: bytes) -> str:
    """文档内容哈希（`documents.file_hash` 的值，十六进制 sha256）。"""
    return hashlib.sha256(data).hexdigest()


def _inline_evidence_metadata(table: TableData) -> dict[str, object]:
    if table.inline_source_evidence is None:
        return {}
    evidence = asdict(table.inline_source_evidence)
    evidence["cells"] = {f"{r},{c}": bindings for (r, c), bindings in evidence["cells"].items()}
    return {
        "inline_source_evidence": json.loads(json.dumps(evidence, allow_nan=False)),
        "note_unit_source": table.unit_source,
        "note_origin_authority": table.source_authority,
    }


def build_table_row(
    table: TableData, *, table_id: uuid.UUID, doc_id: uuid.UUID
) -> dict[str, object]:
    """`TableData` → `tables` 的一行（纯函数：不碰数据库，便于单测）。"""
    col_start, col_end = table.data_col_range()
    return {
        "table_id": table_id,
        "doc_id": doc_id,
        "page_no": table.page_no,
        "ordinal": table.ordinal,
        "title": table.title,
        "n_rows": table.n_rows,
        "n_cols": table.n_cols,
        "header_rows": table.header_rows,
        "data_col_start": col_start,
        "data_col_end": col_end,
        "statement_kind": table.statement_kind,
        "extractor": table.extractor,
        "extract_quality": {
            **_inline_evidence_metadata(table),
            **table.quality.as_dict(),
            **(
                {"fee_statement_authority": table_authority(table)}
                if table.extractor is Extractor.HTML_TABLE
                and table.statement_kind is StatementKind.INCOME_STATEMENT
                else {}
            ),
            "source_row_labels": {
                str(row): label
                for row in range(table.n_rows)
                if (label := source_row_label(table, row))
            },
            "source_metric_contexts": source_metric_contexts(table),
            "source_column_roles": source_column_roles(table),
            **(
                {"preceding_statement_page": table.preceding_statement_page}
                if table.preceding_statement_page is not None
                else {}
            ),
            **(
                {"clipped_label_rows": sorted(table.clipped_label_rows)}
                if table.clipped_label_rows
                else {}
            ),
            **(
                {"numeric_cell_repairs": table.numeric_cell_repairs}
                if table.numeric_cell_repairs
                else {}
            ),
            **(
                {
                    "period_labels": {
                        str(col): label for col, label in table.period_labels.items()
                    },
                    "label_column": table.label_column,
                }
                if table.period_labels
                else {}
            ),
            **(
                {"filing_period_end": table.filing_period_end.isoformat()}
                if table.filing_period_end is not None
                else {}
            ),
            **(
                {
                    "inline_scope_contexts": {
                        f"{row},{col}": {
                            "concept": table.cell_concepts.get((row, col), ""),
                            "dimensions": [
                                list(pair) for pair in table.cell_dimensions.get((row, col), ())
                            ],
                        }
                        for row, col in table.cell_concepts.keys() | table.cell_dimensions.keys()
                    }
                }
                if table.cell_concepts or table.cell_dimensions
                else {}
            ),
        },
        "unit": table.unit,
        "scale": table.scale,
        "currency": table.currency,
        "period_hint": table.period_hint,
        # `source_pages` 是逻辑行到原始页和 bbox 的稳定映射。旧数据没有
        # row_pages 时仍按单页表推导，保证现有调用方兼容。
        "spans_pages": list(table.pages),
        "source_pages": _source_pages(table),
    }


def _source_pages(table: TableData) -> dict[str, object] | None:
    """Serialize row-level source locations for the JSONB `source_pages` column."""
    row_pages = table.row_pages
    if not row_pages and table.pages and table.grid:
        # Compatibility for callers that construct the pre-mapping TableData shape.
        row_pages = [[table.pages[0]] for _ in table.grid]
    if not row_pages:
        return None
    rows: dict[str, dict[str, object]] = {}
    for row_idx, pages in enumerate(row_pages):
        if not pages:
            continue
        bboxes = (
            table.row_bboxes[row_idx]
            if row_idx < len(table.row_bboxes)
            else [None] * len(table.grid[row_idx])
        )
        rows[str(row_idx)] = {
            "pages": list(dict.fromkeys(pages)),
            "bboxes": [bbox.as_list() if bbox is not None else None for bbox in bboxes],
            **({"origin": table.row_origins[row_idx]} if row_idx < len(table.row_origins) else {}),
        }
    return {"rows": rows} if rows else None


def build_cell_rows(table: TableData, *, table_id: uuid.UUID) -> list[dict[str, object]]:
    """`TableData` 的展开矩阵 → `table_cells` 的行（纯函数）。

    三态语义由 `iter_cells()` 给出（`None` = covered、`""` = empty），
    这里只负责映射到列：`value_type` 用 `classify_cell`，`header_path` 用
    **分级**形式（`text[]`），`raw_text` 取自 `raw_overrides`（原文保真）。
    """
    levels = header_path_levels(table)
    rows: list[dict[str, object]] = []
    for row_idx, col_idx, text, row_span, col_span, bbox in table.iter_cells():
        rows.append(
            {
                "table_id": table_id,
                "row_idx": row_idx,
                "col_idx": col_idx,
                "row_span": row_span,
                "col_span": col_span,
                "header_path": levels.get(col_idx),
                "raw_text": table.raw_text_at(row_idx, col_idx),
                "norm_text": text,
                "value_num": parse_number(text),
                "value_type": classify_cell(text),
                "is_header": row_idx < table.header_rows,
                "bbox": bbox.as_list() if bbox is not None else None,
                "page_no": table.row_pages[row_idx][0]
                if row_idx < len(table.row_pages) and table.row_pages[row_idx]
                else table.page_no,
            }
        )
    return rows


def build_chunk_rows(
    table: TableData, *, table_id: uuid.UUID, doc_id: uuid.UUID
) -> list[dict[str, object]]:
    """`TableData` → `chunks` 表的行（纯函数，ADR-0017 row_qi 配方）。

    与 `build_cell_rows` 同一模式：切片逻辑在 `app/chunking/`（不依赖 db 层），
    这里只负责映射到列。`chunk_id` 由数据库默认值生成——当前没有需要提前
    拿到 id 的引用方（chunk_embeddings 在 P3 另行落库时可按 table_id 查）。
    """
    return [
        {
            "doc_id": doc_id,
            "table_id": table_id,
            "chunk_type": chunk.chunk_type,
            "text": chunk.text,
            "row_idx": chunk.row_idx,
            "has_header_path": chunk.has_header_path,
        }
        for chunk in chunk_table(table)
    ]


def build_text_chunk_rows(
    chunks: Sequence[TextChunk], *, doc_id: uuid.UUID
) -> list[dict[str, object]]:
    """`TextChunk` 列表 → `chunks` 表的 text 片行（纯函数，ADR-0017）。

    与 `build_chunk_rows` 同一模式：切片逻辑在 `app/chunking/`，这里只映射到列。

    `table_id` / `block_id` 均为 NULL：一个 text 片跨多个版面块，单值 FK
    表达不了范围 —— 块跨度走 `min_block_order` / `max_block_order`
    （2026-09-21 R-15 落库；此前 first/last 只活在 chunking 层，函数返回即
    释放，P3/P4 的 small-to-big 与相邻块扩展将无材料可用）。
    """
    return [
        {
            "doc_id": doc_id,
            "table_id": None,
            "block_id": None,
            "chunk_type": ChunkType.TEXT,
            "text": chunk.text,
            "row_idx": None,
            "has_header_path": bool(chunk.section_path),
            "min_block_order": chunk.first_block,
            "max_block_order": chunk.last_block,
        }
        for chunk in chunks
    ]


def build_block_rows(blocks: list[BlockData], *, doc_id: uuid.UUID) -> list[dict[str, object]]:
    """`BlockData` 列表 → `blocks` 表的行（纯函数）。

    `parent_block_id` 标题树在这里推导：维护一个 (层级, block_id) 栈——
    标题块弹出所有 ≥ 自身层级的栈项后挂在栈顶之下并压栈；非标题块挂当前
    栈顶（最近的标题）。`block_id` 用应用侧 `uuid4()`（父引用在建行时就要）。
    """
    rows: list[dict[str, object]] = []
    stack: list[tuple[int, uuid.UUID]] = []
    for order_index, block in enumerate(blocks):
        block_id = uuid.uuid4()
        parent_id: uuid.UUID | None = None
        if block.block_type is BlockKind.TITLE and block.heading_level is not None:
            level = block.heading_level
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent_id = stack[-1][1] if stack else None
            stack.append((level, block_id))
        elif stack:
            parent_id = stack[-1][1]
        rows.append(
            {
                "block_id": block_id,
                "doc_id": doc_id,
                "page_no": block.page_no,
                "block_type": block.block_type,
                "bbox": block.bbox.as_list() if block.bbox else None,
                "order_index": order_index,
                "source_table_ordinal": block.source_table_ordinal,
                "source_anchor": block.source_anchor,
                "parent_block_id": parent_id,
                "text": block.text or None,
            }
        )
    return rows


async def store_document(
    session: AsyncSession,
    *,
    data: bytes,
    result: ParseResult,
    filename: str | None = None,
    supersedes_id: uuid.UUID | None = None,
) -> StoreOutcome:
    """把 `ParseResult` 写进 L1 五张表与 L2 chunks。

    `supersedes_id` 非空时表示这是某份文档的新版本（更正公告场景）：
    `version` 在旧版本基础上 +1，并记下取代关系。
    """
    file_hash = content_hash(data)

    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
    if existing is not None:
        _logger.info(
            "document_deduplicated",
            extra={"doc_id": str(existing), "file_hash": file_hash},
        )
        return StoreOutcome(doc_id=existing, created=False)

    version = 1
    if supersedes_id is not None:
        old_version = await session.scalar(
            select(Document.version).where(Document.doc_id == supersedes_id)
        )
        if old_version is None:
            raise ValueError(f"supersedes_id={supersedes_id} 指向的文档不存在")
        version = old_version + 1

    # HTML 源没有页的概念：解析器给的是 page_no=0 的占位页，不落库
    pdf_pages = [page for page in result.pages if page.page_no > 0]

    doc_id: uuid.UUID
    # SAVEPOINT 包住插入：并发上传同一份内容时，两个事务都可能通过上方的
    # 查重（各自快照里都没有对方），输掉的一方会在 file_hash 的 UNIQUE 约束上
    # 报 IntegrityError——用嵌套保存点回退本事务的插入，再改判为"命中已有
    # 文档"（与幂等路径同语义），而不是让调用方吃 500。
    try:
        async with session.begin_nested():
            doc_id = (
                await session.execute(
                    insert(Document)
                    .values(
                        file_hash=file_hash,
                        filename=filename,
                        byte_size=len(data),
                        source_kind=result.source_kind,
                        page_count=len(pdf_pages),
                        extractor=result.extractor,
                        version=version,
                        supersedes_id=supersedes_id,
                        parse_warnings=result.warnings,
                    )
                    .returning(Document.doc_id)
                )
            ).scalar_one()
    except IntegrityError:
        # READ COMMITTED 下重查能看到赢家已提交的行；查不到说明是别的约束问题，
        # 原样上抛（不能把真故障吞成"幂等命中"）
        existing = await session.scalar(
            select(Document.doc_id).where(Document.file_hash == file_hash)
        )
        if existing is None:
            raise
        _logger.info(
            "document_deduplicated_race",
            extra={"doc_id": str(existing), "file_hash": file_hash},
        )
        return StoreOutcome(doc_id=existing, created=False)

    if pdf_pages:
        await session.execute(
            insert(Page),
            [
                {
                    "doc_id": doc_id,
                    "page_no": page.page_no,
                    # float → Decimal 显式转换：列是 numeric(12,2)，不依赖驱动的隐式转换
                    "width": Decimal(str(page.width)),
                    "height": Decimal(str(page.height)),
                    "text_layer_ok": page.text_layer_ok,
                    "render_key": None,
                }
                for page in pdf_pages
            ],
        )

    table_rows: list[dict[str, object]] = []
    cell_rows: list[dict[str, object]] = []
    chunk_rows: list[dict[str, object]] = []
    for table in result.tables:
        # 应用侧生成：单元格行要引用它，而多行 INSERT ... RETURNING 的顺序不保证
        table_id = uuid.uuid4()
        table_rows.append(build_table_row(table, table_id=table_id, doc_id=doc_id))
        cell_rows.extend(build_cell_rows(table, table_id=table_id))
        chunk_rows.extend(build_chunk_rows(table, table_id=table_id, doc_id=doc_id))

    # text 片：版面段落（PDF 有页码；HTML 无），table_id/block_id 均为 NULL；
    # 块跨度（first/last_block）落 min/max_block_order，见 build_text_chunk_rows
    chunk_rows.extend(build_text_chunk_rows(text_chunks(result.blocks), doc_id=doc_id))

    if table_rows:
        await session.execute(insert(Table), table_rows)
    if cell_rows:
        await session.execute(insert(TableCell), cell_rows)
    if chunk_rows:
        await session.execute(insert(Chunk), chunk_rows)

    block_rows = build_block_rows(result.blocks, doc_id=doc_id)
    if block_rows:
        await session.execute(insert(Block), block_rows)

    _logger.info(
        "document_stored",
        extra={
            "doc_id": str(doc_id),
            "source_kind": str(result.source_kind),
            "n_pages": len(pdf_pages),
            "n_tables": len(table_rows),
            "n_cells": len(cell_rows),
            "n_chunks": len(chunk_rows),
            "n_blocks": len(block_rows),
        },
    )
    return StoreOutcome(
        doc_id=doc_id,
        created=True,
        n_pages=len(pdf_pages),
        n_tables=len(table_rows),
        n_cells=len(cell_rows),
        n_chunks=len(chunk_rows),
        n_blocks=len(block_rows),
    )


async def find_document_id(session: AsyncSession, data: bytes) -> uuid.UUID | None:
    """按内容哈希查已有文档（不写库）。上传接口在写入前先判重时用。"""
    # 显式标注：`session.scalar()` 的静态类型是 Any，靠标注把它收回契约里的类型
    found: uuid.UUID | None = await session.scalar(
        select(Document.doc_id).where(Document.file_hash == content_hash(data))
    )
    return found


__all__ = [
    "StoreOutcome",
    "build_block_rows",
    "build_cell_rows",
    "build_chunk_rows",
    "build_table_row",
    "build_text_chunk_rows",
    "content_hash",
    "find_document_id",
    "store_document",
]
