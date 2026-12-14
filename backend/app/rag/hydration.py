"""P3 Evidence Hydration（v1.3 方案 §十四 / ADR-0029 §3 / F-01 / F-05）。

检索排名链上的 chunk ID 与结构化探针的 fact 都还不是"证据"——FinTrace 的
证据必须能定位回原文。本模块把四类候选统一解析为**带原文引文与多定位符的
hydrated evidence**，并在这里做范围与保真的最后一道复核：

```text
Narrative chunk: chunk → min/max_block_order → blocks → page / bbox / HTML 源锚点
Table row chunk: chunk → table_id + row_idx → table_cells → 行标签 / 数值格 / bbox / 页码
Table intro:     chunk → table_id → 表头格（期间列头原文）
Fact / Calc 输入: fact → source_cell → table_cells → 表/行/列坐标 + 文档 hash
```

三条硬纪律（红线，全部有测试兜底）：

1. **quote 只能来自原 block/cell 或摘要核对后的原 PDF 字层**。检索侧的 section prefix（`H1 / H2：`）
   与 row_qi 模板（`常见问法：…是多少？`）不得伪装成原文引文——quote 由
   块/格文本重新组装，并对 chunk 文本做后缀/包含校验，漂移即失败；
2. **source scope 复核**：item 的 doc 必须属于 `allowed_doc_ids`；fact 的
   文档 hash 必须与探针读到的一致（F-01 跨文档污染硬门的最后一环）；
3. **失败受控、不静默**：定位符缺失 / hash 不符 / 源已删除 / 范围违规 /
   引文与来源不一致 / 重复引文无法消歧 → `hydration_failed` + 明确缺口。
   失败 item 不进数值槽与最终交付；补足只沿同次保留的 Top-10 排名向后取
   （ADR-0029 §4），不额外检索"补好成绩"。

批量装载：一次请求所需的 chunks / blocks / cells / tables / documents 各
**一轮查询**（`load_hydration_snapshot`），纯函数层在快照上判定——测试
不连库即可覆盖全部分支。
"""

from __future__ import annotations

import hashlib
import re
import uuid
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, and_, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Block, Document, Table, TableCell
from app.facts.metric_dict import ANNUAL_COMPARISON_BASE, by_code, normalize_label
from app.facts.pdf_guard import strip_statement_label_number
from app.ingest.normalize import (
    chinese_amount_declaration,
    detect_report_currencies,
    normalize_text,
    parse_number,
)
from app.ingest.periods import is_note_reference_heading
from app.ingest.statements import chinese_scoped_statement_title, consolidated_statement_heading
from app.rag.a_share_statement import LOOKBACK_PAGES, prove_statement_row
from app.rag.a_share_statement import TITLES as REBIND_TITLES
from app.rag.eps import (
    EPS_PARENT_LABELS,
    eps_metric_for_label,
    has_other_eps_unit,
    is_eps_unit_exception,
    short_eps_metric,
)
from app.rag.facts_scope import ScopedFactView
from app.rag.original_html import OriginalHtmlRegion, read_html_regions
from app.rag.original_pdf import (
    ASharePresentation,
    OriginalPdfPageCache,
    OriginalPdfRegion,
    read_pdf_a_share_presentation,
    read_pdf_regions,
    read_pdf_usd_presentation,
)
from app.rag.original_source import OriginalSourceDigestError
from app.rag.pdf_revenue import (
    RECONCILABLE_REVENUE_LABELS,
    RevenueReconciliation,
    read_revenue_reconciliations,
)
from app.rag.rerank_stage import DELIVER_TOP_N, RankedItem, RankingChain

# 引文归一化与定位符规则版本（F-05：gold 与运行时绑定同一版本）。规则变化
# = 新版本号 + golden；改行为不改版本号会让旧快照的引文哈希静默漂移。
QUOTE_NORMALIZATION_VERSION = "quote-norm-v1"
LOCATOR_VERSION = "locator-v1"

# ADR-0029 §6 的 reason_codes 词汇：hydration 阶段的缺口统一记这一个码，
# 具体缺口在 drops / gaps 里逐条展开。
HYDRATION_FAILED_REASON = "hydration_failed"

# 期间列的判据：含 4 位年份（与 chunking/tables.py 的 ADR-0017 层级启发式
# 同一把尺子；刻意各留一份——hydration 只借它选展示上下文，不参与切片契约，
# 跨模块 import 私有符号反而会把切片契约绑到读侧）。
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_FISCAL_WEEK_MENTION = r"(52|53)[[:space:]]+weeks"
_FISCAL_NOTE_PAGE_LIMIT = 8

T = TypeVar("T")
InlineConceptIdentity = tuple[str, str, str, str]


class HydrationFailure(StrEnum):
    """hydration 受控失败的原因码（ADR-0029 §3 的四类 + 范围/保真两类）。"""

    LOCATOR_MISSING = "locator_missing"  # 定位符缺失（跨度/table_id/cell_id 为空）
    HASH_MISMATCH = "hash_mismatch"  # 文档 hash 与探针读到的不一致
    SOURCE_DELETED = "source_deleted"  # 源行（块/格/表/文档）已不存在
    SCOPE_VIOLATION = "scope_violation"  # 来源文档不属于允许集合
    STATEMENT_BOUNDARY = "statement_boundary"  # 原页标题证实本行属于其他报表
    CLIPPED_ROW_LABEL = "clipped_row_label"  # 已证实抽表行名被截断
    QUOTE_MISMATCH = "quote_mismatch"  # 引文无法从原块/格组装（chunk 与源漂移）
    DUPLICATE_QUOTE_AMBIGUOUS = "duplicate_quote_ambiguous"  # 重复引文无稳定锚点可消歧


@dataclass(frozen=True, slots=True)
class HydrationContext:
    """hydration 的版本绑定与允许文档集（F-01/F-05 的复核输入）。

    `parser_version` 由调用方（摄取/评测管线）钉死：`documents` 表不存
    解析器版本，快照身份由 manifest 绑定（方案 §二十一）。**不允许留空**——
    拼一个假版本比没有版本更危险，`__post_init__` 直接拒绝。
    """

    allowed_doc_ids: frozenset[uuid.UUID]
    parser_version: str
    quote_normalization_version: str = QUOTE_NORMALIZATION_VERSION
    locator_version: str = LOCATOR_VERSION
    a_share_table_proof: bool = False
    a_share_metric_code: str | None = None

    def __post_init__(self) -> None:
        if not self.allowed_doc_ids:
            raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
        if not self.parser_version.strip():
            raise ValueError("parser_version 不能为空：未钉解析版本的身份不可复核（F-05）")


@dataclass(frozen=True, slots=True)
class SourceLocator:
    """一处原文坐标（ADR-0029 §3 多 locator 的单项）。

    三类来源按可用字段取值，各自保真、不互相编造：

    - PDF 正文/表格格：`page_no` + `bbox`；
    - HTML 源：`source_anchor`（完整元素链 + 链内发射序号），`page_no` /
      `bbox` 保持 NULL——**不编页码**；
    - 表格格：`table_ordinal` + `row_idx` + `col_idx`（跨重建稳定寻址）。

    `block_order` 只是 hydration 辅助（运行期块号，随 layout 重构漂移），
    不作为跨重建身份（§十八）。
    """

    page_no: int | None = None
    bbox: list[float] | None = None
    table_ordinal: int | None = None
    row_idx: int | None = None
    col_idx: int | None = None
    block_order: int | None = None
    source_anchor: str | None = None


@dataclass(frozen=True, slots=True)
class SourceFragment:
    """一个来源片段：原文 quote + 版本绑定 + 多 locator（ADR-0029 §2）。

    `quote` 保留**未归一化原文**供审计；`quote_normalized` 与 `quote_hash`
    是覆盖判定函数的输入（§十八：hash 不能代替原文复核，两者都给）。
    """

    doc_id: uuid.UUID
    document_hash: str
    source_version: int
    parser_version: str
    locator_version: str
    quote_normalization_version: str
    quote: str
    quote_normalized: str
    quote_hash: str
    locators: tuple[SourceLocator, ...]

    @property
    def report_version(self) -> tuple[uuid.UUID, str, int]:
        return self.doc_id, self.document_hash, self.source_version


@dataclass(frozen=True, slots=True)
class NumericCell:
    """table 行证据引用的一个数值源格（ADR-0029 §2 table 数值槽的地基）。

    带完整口径（表级 unit/scale/currency 在 `HydratedTable` 上）与确切
    cell 定位符——**不给具体 cell 坐标的数值不成为合法 table_cell 载体**
    （§五 数值载体不变量）。
    """

    cell_id: uuid.UUID
    row_idx: int
    col_idx: int
    value: Decimal | None
    raw_text: str | None
    header_path: tuple[str, ...]
    locator: SourceLocator
    inline_period: tuple[date | None, date] | None = None
    inline_concept: InlineConceptIdentity | None = None


@dataclass(frozen=True, slots=True)
class HydratedNarrative:
    """narrative 证据（chunk → blocks 回原文，多 locator = 各覆盖块）。"""

    chunk_id: uuid.UUID
    text: str  # 检索文本（含 section prefix；**不得当引文**，仅溯源对照）
    fragment: SourceFragment
    pre_rerank_rank: int
    final_rank: int
    rrf_score: float
    rerank_score: float | None
    scoring_source: str
    channel_ranks: Mapping[str, int] = field(default_factory=dict)
    channel_scores: Mapping[str, float] = field(default_factory=dict)
    context_fragments: tuple[SourceFragment, ...] = ()


@dataclass(frozen=True, slots=True)
class HydratedTable:
    """table 证据（row 片或 intro 片回原文）。

    row 片带行标签、期间列头与**所引用数值 cell 的定位符**（§十四）；
    intro 片没有答案数值槽（ADR-0029 §2），只作表概况上下文。
    `source_row_pages/bboxes/origin` 是 `tables.source_pages` 的原始坐标，
    跨页表按它还原（cell 级 page_no 是第一落页，不等于全部原始页）。
    """

    kind: str  # "row" | "intro"
    chunk_id: uuid.UUID
    text: str  # 检索文本（row_qi 模板；**不得当引文**，仅溯源对照）
    fragment: SourceFragment
    table_ordinal: int
    table_anchor: str | None  # HTML 表的源锚点（TABLE 块）；PDF 为 None
    row_label: str | None
    numeric_cells: tuple[NumericCell, ...]
    period_headers: tuple[str, ...]
    unit: str | None
    scale: int | None
    currency: str | None
    source_row_pages: tuple[int, ...]
    source_row_bboxes: tuple[list[float] | None, ...]
    source_row_origin: Mapping[str, object] | None
    pre_rerank_rank: int
    final_rank: int
    rrf_score: float
    rerank_score: float | None
    scoring_source: str
    channel_ranks: Mapping[str, int] = field(default_factory=dict)
    channel_scores: Mapping[str, float] = field(default_factory=dict)
    context_fragments: tuple[SourceFragment, ...] = ()
    table_title: str | None = None
    statement_kind: str | None = None
    statement_cells: tuple[NumericCell, ...] | None = None
    pdf_heading_fragments: tuple[SourceFragment, ...] = ()
    pdf_fiscal_note_blocks: tuple[tuple[SourceFragment, ...], ...] = ()
    eps_metric: str | None = None
    eps_unit_proven: bool = False
    total_revenue_proven: bool = False
    source_entity_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class HydratedFact:
    """committed fact 回原文（fact → source_cell → table_cells）。

    Calc 的每个输入 fact 各自水合：Calc 可涉及多个文档，不能用一个虚构的
    单来源覆盖全部输入（ADR-0029 §2）。
    """

    fact: ScopedFactView
    fragment: SourceFragment
    context_fragments: tuple[SourceFragment, ...] = ()
    source_row_label: str | None = None
    inline_concept: InlineConceptIdentity | None = None


@dataclass(frozen=True, slots=True)
class HydrationDrop:
    """一条被剔除的候选：原因码 + 缺口（失败不得静默）。"""

    key: str  # chunk_id / fact_id（字符串化，便于日志与 JSON）
    source_type: str  # "narrative" | "table" | "fact" | "unknown"
    failure: HydrationFailure
    detail: str


@dataclass(frozen=True, slots=True)
class RankingHydration:
    """排名链 hydration 的交付结果。

    `items` 是沿同次 Top-10 排名、经 hydration 仍有效的前 `deliver_n`
    条——剔除失败条目后只向后沿原排名补足，保持原始名次；不足则不填充
    （候选不足不造证据，§十）。
    """

    items: tuple[HydratedNarrative | HydratedTable, ...]
    dropped: tuple[HydrationDrop, ...]
    requested: int  # 送入 hydration 的条目数（reranked 数）
    refilled: bool  # 是否有条目来自原 delivered 集之外（因剔除而补足）
    context_warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StructuredHydration:
    """结构化侧 hydration（Facts / Calc 全部输入）。"""

    items: tuple[HydratedFact, ...]
    dropped: tuple[HydrationDrop, ...]
    requested: int
    context_warnings: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# 批量装载的行快照（与 ORM 解耦：纯函数层只看这些，测试直接构造）
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LoadedChunk:
    chunk_id: uuid.UUID
    doc_id: uuid.UUID
    table_id: uuid.UUID | None
    chunk_type: str  # "row" | "intro" | "text"
    text: str
    row_idx: int | None
    min_block_order: int | None
    max_block_order: int | None


@dataclass(frozen=True, slots=True)
class LoadedBlock:
    doc_id: uuid.UUID
    order_index: int
    block_type: str
    text: str | None
    page_no: int | None
    bbox: list[float] | None
    source_anchor: str | None


@dataclass(frozen=True, slots=True)
class LoadedCell:
    cell_id: uuid.UUID
    table_id: uuid.UUID
    row_idx: int
    col_idx: int
    raw_text: str | None
    norm_text: str | None
    value_num: Decimal | None
    header_path: tuple[str, ...]
    bbox: list[float] | None
    page_no: int | None
    is_header: bool


@dataclass(frozen=True, slots=True)
class LoadedTable:
    table_id: uuid.UUID
    doc_id: uuid.UUID
    ordinal: int
    title: str | None
    unit: str | None
    scale: int | None
    currency: str | None
    page_no: int | None
    source_pages: Mapping[str, object] | None
    statement_kind: str | None = None
    extraction_metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class LoadedDocument:
    doc_id: uuid.UUID
    file_hash: str
    version: int
    entity_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class HydrationSnapshot:
    """一次 hydration 所需的全部行快照（由 `load_hydration_snapshot` 装）。"""

    chunks: Mapping[uuid.UUID, LoadedChunk]
    blocks: tuple[LoadedBlock, ...]
    cells: tuple[LoadedCell, ...]
    tables: Mapping[uuid.UUID, LoadedTable]
    documents: Mapping[uuid.UUID, LoadedDocument]
    # (doc_id, table ordinal) → HTML 源锚点（TABLE 块）；PDF 表不在此列
    table_anchors: Mapping[tuple[uuid.UUID, int], str]
    original_pages: Mapping[tuple[uuid.UUID, int], tuple[OriginalPdfRegion, ...]] = field(
        default_factory=dict
    )
    context_warnings: tuple[str, ...] = ()
    original_html_cells: Mapping[tuple[uuid.UUID, int, int, int], OriginalHtmlRegion] = field(
        default_factory=dict
    )
    original_html_blocks: Mapping[tuple[uuid.UUID, str], OriginalHtmlRegion] = field(
        default_factory=dict
    )
    fiscal_note_pages: Mapping[uuid.UUID, tuple[int, ...]] = field(default_factory=dict)
    original_failures: Mapping[uuid.UUID, HydrationFailure] = field(default_factory=dict)
    original_pdf_currencies: Mapping[uuid.UUID, OriginalPdfRegion] = field(default_factory=dict)
    original_a_share_presentation: Mapping[uuid.UUID, ASharePresentation] = field(
        default_factory=dict
    )
    original_pdf_revenues: Mapping[uuid.UUID, tuple[RevenueReconciliation, ...]] = field(
        default_factory=dict
    )

    def cell_by_id(self, cell_id: uuid.UUID) -> LoadedCell | None:
        for cell in self.cells:
            if cell.cell_id == cell_id:
                return cell
        return None

    def row_cells(self, table_id: uuid.UUID, row_idx: int) -> list[LoadedCell]:
        return sorted(
            (cell for cell in self.cells if cell.table_id == table_id and cell.row_idx == row_idx),
            key=lambda cell: cell.col_idx,
        )

    def header_cells(self, table_id: uuid.UUID) -> list[LoadedCell]:
        """表头格（intro 片的原文来源），按 (行, 列) 排序。

        判据是装载时就带出来的 `is_header`（`table_cells.is_header`，
        写入语义 = `row_idx < header_rows`），不在这里用文本猜。
        """
        return sorted(
            (cell for cell in self.cells if cell.table_id == table_id and cell.is_header),
            key=lambda cell: (cell.row_idx, cell.col_idx),
        )


OriginalSourceLoader = Callable[[uuid.UUID, str], Awaitable[bytes | None]]


async def attach_original_pdf_context(
    snapshot: HydrationSnapshot,
    loader: OriginalSourceLoader | None,
    allowed_doc_ids: Collection[uuid.UUID],
    *,
    a_share_table_proof: bool = False,
    a_share_native_rebind: bool = False,
    pdf_pages: OriginalPdfPageCache | None = None,
) -> HydrationSnapshot:
    """回读已定位的 PDF 页及 HTML 格/块；摘要或原件不可用时保留缺口。"""
    if loader is None:
        return snapshot
    wanted: dict[uuid.UUID, set[int]] = {}
    for block in snapshot.blocks:
        if block.doc_id in allowed_doc_ids and (block.page_no or block.source_anchor):
            pages = wanted.setdefault(block.doc_id, set())
            if block.page_no:
                pages.add(block.page_no)
    for cell in snapshot.cells:
        table = snapshot.tables.get(cell.table_id)
        if table and table.doc_id in allowed_doc_ids:
            pages = wanted.setdefault(table.doc_id, set())
            if cell.page_no:
                pages.add(cell.page_no)
                if a_share_native_rebind and cell.value_num is not None and not cell.is_header:
                    pages.update(range(max(1, cell.page_no - LOOKBACK_PAGES), cell.page_no))
                if (
                    a_share_table_proof
                    and not table.title
                    and table.page_no == cell.page_no
                    and cell.page_no > 1
                    and cell.value_num is not None
                    and cell.bbox
                ):
                    pages.add(cell.page_no - 1)
                if (
                    table.page_no
                    and cell.value_num is not None
                    and cell.bbox
                    and chinese_scoped_statement_title(table.title or "")
                ):
                    # A statement can change on an intervening page with no top-ranked row.
                    pages.update(
                        range(_preceding_statement_page(table) or table.page_no, cell.page_no)
                    )
    for doc_id, pages in wanted.items():
        pages.update(snapshot.fiscal_note_pages.get(doc_id, ()))
    originals: dict[tuple[uuid.UUID, int], tuple[OriginalPdfRegion, ...]] = {}
    pdf_currencies: dict[uuid.UUID, OriginalPdfRegion] = {}
    a_share_presentations: dict[uuid.UUID, ASharePresentation] = {}
    pdf_revenues: dict[uuid.UUID, tuple[RevenueReconciliation, ...]] = {}
    revenue_docs = {
        table.doc_id
        for cell in snapshot.cells
        if normalize_label(cell.norm_text or "") in RECONCILABLE_REVENUE_LABELS
        and (table := snapshot.tables.get(cell.table_id)) is not None
        and consolidated_statement_heading(table.title or "") == "income"
    }
    currency_docs = {
        table.doc_id
        for table in snapshot.tables.values()
        if table.currency is None
        and table.statement_kind is not None
        and "consolidated" in (table.title or "").casefold()
    }
    html_cells: dict[tuple[uuid.UUID, int, int, int], OriginalHtmlRegion] = {}
    html_blocks: dict[tuple[uuid.UUID, str], OriginalHtmlRegion] = {}
    warnings = list(snapshot.context_warnings)
    failures = dict(snapshot.original_failures)
    for doc_id, pages in wanted.items():
        doc = snapshot.documents.get(doc_id)
        if doc is None:
            warnings.append(f"original_pdf_context_document_missing:{doc_id}")
            continue
        raw = await loader(doc_id, doc.file_hash)
        if raw is None:
            failures[doc_id] = HydrationFailure.SOURCE_DELETED
            warnings.append(f"original_pdf_context_source_missing:{doc_id}")
            continue
        try:
            if not raw.startswith(b"%PDF-"):
                html = read_html_regions(raw, source_sha256=doc.file_hash)
                selected_cells = {
                    (table.ordinal, c.row_idx, c.col_idx)
                    for c in snapshot.cells
                    if (table := snapshot.tables.get(c.table_id)) and table.doc_id == doc_id
                }
                selected_blocks = {b.source_anchor for b in snapshot.blocks if b.doc_id == doc_id}
                for region in html:
                    if region.source_anchor in selected_blocks and region.source_anchor:
                        html_blocks[doc_id, region.source_anchor] = region
                    if (
                        region.table_ordinal is not None
                        and region.row_idx is not None
                        and region.col_idx is not None
                    ):
                        for row in range(region.row_idx, region.row_idx + region.row_span):
                            for col in range(region.col_idx, region.col_idx + region.col_span):
                                if (region.table_ordinal, row, col) in selected_cells:
                                    html_cells[doc_id, region.table_ordinal, row, col] = region
                continue
            # 字层回读按事件循环顺序执行，避免两个请求在线程中并发调用 MuPDF。
            # 只处理已定位的少数页，重复原件/页集合复用不可变缓存。
            read_regions = pdf_pages.read if pdf_pages is not None else read_pdf_regions
            regions = read_regions(raw, source_sha256=doc.file_hash, pages=frozenset(pages))
            if doc_id in currency_docs:
                currency_proof = read_pdf_usd_presentation(raw, source_sha256=doc.file_hash)
                if currency_proof is not None:
                    pdf_currencies[doc_id] = currency_proof
            if a_share_table_proof:
                presentation = read_pdf_a_share_presentation(raw, source_sha256=doc.file_hash)
                if presentation is not None:
                    a_share_presentations[doc_id] = presentation
                    if presentation.currency is not None:
                        pdf_currencies[doc_id] = presentation.currency
            if doc_id in revenue_docs:
                pdf_revenues[doc_id] = read_revenue_reconciliations(
                    raw, source_sha256=doc.file_hash
                )
        except OriginalSourceDigestError:
            failures[doc_id] = HydrationFailure.HASH_MISMATCH
            warnings.append(f"original_pdf_context_integrity_failed:{doc_id}")
            continue
        except (ValueError, RuntimeError):
            # 完整性失败不附带原始异常信息，也不使用错原件补引用。
            warnings.append(f"original_pdf_context_integrity_failed:{doc_id}")
            continue
        for page_no in pages:
            selected = tuple(r for r in regions if r.page_no == page_no)
            if not selected:
                warnings.append(f"original_pdf_context_page_text_missing:{doc_id}:{page_no}")
            originals[doc_id, page_no] = selected
    return replace(
        snapshot,
        original_pages=originals,
        original_pdf_currencies=pdf_currencies,
        original_a_share_presentation=a_share_presentations,
        original_pdf_revenues=pdf_revenues,
        original_html_cells=html_cells,
        original_html_blocks=html_blocks,
        context_warnings=tuple(warnings),
        original_failures=failures,
    )


# ---------------------------------------------------------------------------
# 纯函数层
# ---------------------------------------------------------------------------


def normalize_quote(text: str) -> str:
    """引文归一化（版本 `quote-norm-v1`，方案 §十八）。

    只做**显式定义的等价替换**：弯引号/破折号/各类窄空格 → ASCII、连续
    空白折叠、首尾去空白。**不**做大小写变换，**不**删标点——负号、小数
    点、百分号、括号与关键比较符承载财务含义，归一化不得抹掉它们。

    复用 `ingest/normalize.normalize_text` 的显式字符映射表（一张表就是
    一份"这些字符在财报里等价"的声明）；等价表若扩充，必须连带 bump
    `QUOTE_NORMALIZATION_VERSION` 并更新 golden——本模块的 golden 测试
    钉的就是这条边界。
    """
    return normalize_text(text)


def quote_hash(quote_normalized: str) -> str:
    """归一化引文的 sha256（十六进制）。gold 与运行时用同一把尺子。"""
    return hashlib.sha256(quote_normalized.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class HydrationResult(Generic[T]):
    """一次 hydration 的结果：成功带 item，失败带原因码与缺口。

    不用异常承载**预期内**失败：源被删、定位符缺失是数据状态，要走受控
    降级路径并逐条留痕，不是程序错误。
    """

    item: T | None = None
    failure: HydrationFailure | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.item is not None


def _ok(item: T) -> HydrationResult[T]:
    return HydrationResult(item=item)


def _fail(reason: HydrationFailure, detail: str) -> HydrationResult[T]:
    return HydrationResult(failure=reason, detail=detail)


def _fragment(
    document: LoadedDocument,
    context: HydrationContext,
    *,
    quote: str,
    locators: tuple[SourceLocator, ...],
) -> SourceFragment:
    normalized = normalize_quote(quote)
    return SourceFragment(
        doc_id=document.doc_id,
        document_hash=document.file_hash,
        source_version=document.version,
        parser_version=context.parser_version,
        locator_version=context.locator_version,
        quote_normalization_version=context.quote_normalization_version,
        quote=quote,
        quote_normalized=normalized,
        quote_hash=quote_hash(normalized),
        locators=locators,
    )


def _stable_anchor(block: LoadedBlock) -> bool:
    """块是否带**跨重建稳定**的位置锚点（PDF 页码 / HTML 源锚点）。

    只有运行期 `order_index` 不够：layout 重构后它就会漂移，重复引文
    将无法确定出处（ADR-0029 §3）。
    """
    return block.page_no is not None or bool((block.source_anchor or "").strip())


def _original_context_fragments(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    locations: Sequence[SourceLocator],
) -> tuple[SourceFragment, ...]:
    """原页作为定位来源的上下文；字形行只取相交来源及真实期间文字。

    页片段的 locator 是原页整体范围；行片段使用原生字层行 bbox。
    不把模板、数据库推断期间或外部问句写进任何 quote。
    """
    fragments = []
    seen_html = set()
    for loc in locations:
        original = None
        if loc.table_ordinal is not None and loc.row_idx is not None and loc.col_idx is not None:
            original = snapshot.original_html_cells.get(
                (document.doc_id, loc.table_ordinal, loc.row_idx, loc.col_idx)
            )
        elif loc.source_anchor:
            original = snapshot.original_html_blocks.get((document.doc_id, loc.source_anchor))
        if original is not None and original not in seen_html:
            seen_html.add(original)
            fragments.append(
                _fragment(
                    document,
                    context,
                    quote=original.quote,
                    locators=(
                        SourceLocator(
                            source_anchor=original.source_anchor or loc.source_anchor,
                            table_ordinal=original.table_ordinal,
                            row_idx=original.row_idx,
                            col_idx=original.col_idx,
                        ),
                    ),
                )
            )
    pages = {loc.page_no for loc in locations if loc.page_no is not None}
    for page_no in sorted(pages):
        for region in snapshot.original_pages.get((document.doc_id, page_no), ()):
            if (
                region.kind == "line"
                and not _YEAR_RE.search(region.quote)
                and not any(
                    loc.page_no == page_no
                    and loc.bbox
                    and max(loc.bbox[0], region.bbox[0]) < min(loc.bbox[2], region.bbox[2])
                    and max(loc.bbox[1], region.bbox[1]) < min(loc.bbox[3], region.bbox[3])
                    for loc in locations
                )
            ):
                continue
            fragments.append(
                _fragment(
                    document,
                    context,
                    quote=region.quote,
                    locators=(SourceLocator(page_no=page_no, bbox=list(region.bbox)),),
                )
            )
    return tuple(fragments)


def _pdf_heading_fragments(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    headers: Sequence[LoadedCell],
    cells: Sequence[NumericCell],
    *,
    bare_years_only: bool = True,
) -> tuple[SourceFragment, ...]:
    """Collect native lines in the header region of the same physical page."""
    if not cells or (
        bare_years_only
        and not all(re.fullmatch(r"(?:19|20)\d{2}", " ".join(c.header_path)) for c in cells)
    ):
        return ()
    page = cells[0].locator.page_no
    if page is None or any(c.locator.page_no != page or not c.locator.bbox for c in cells):
        return ()
    header_tops = [h.bbox[1] for h in headers if h.page_no == page and h.bbox]
    if not header_tops:
        return ()
    first_header = min(header_tops)
    row_top = min(c.locator.bbox[1] for c in cells if c.locator.bbox)
    return tuple(
        _fragment(
            document,
            context,
            quote=region.quote,
            locators=(SourceLocator(page_no=page, bbox=list(region.bbox)),),
        )
        for region in snapshot.original_pages.get((document.doc_id, page), ())
        if region.kind == "line"
        and first_header - 50 <= region.bbox[1]
        and region.bbox[3] <= min(first_header + 84, row_top)
    )


def _pdf_eps_parent(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    label: SourceLocator,
    headers: Sequence[LoadedCell],
    numeric_cells: Sequence[NumericCell],
    metric_code: str,
) -> tuple[SourceFragment, ...]:
    """Read the immediate label hierarchy from the same physical PDF page."""
    page, bbox = label.page_no, label.bbox
    if page is None or not bbox:
        return ()
    header_bottoms = [cell.bbox[3] for cell in headers if cell.page_no == page and cell.bbox]
    if not header_bottoms:
        return ()
    header_bottom = max(header_bottoms)
    leftmost_number = min(
        (c.locator.bbox[0] for c in numeric_cells if c.locator.page_no == page and c.locator.bbox),
        default=bbox[2],
    )
    previous = sorted(
        (
            region
            for region in snapshot.original_pages.get((document.doc_id, page), ())
            if region.kind == "line"
            and bbox[0] - 32 <= region.bbox[0] <= bbox[0] + 12
            and region.bbox[2] < leftmost_number
            and region.bbox[1] >= header_bottom
            and bbox[1] - 48 <= region.bbox[3] <= bbox[1] + 1
            and region.bbox[1] < bbox[1] - 2
        ),
        key=lambda region: (region.bbox[3], region.bbox[0]),
        reverse=True,
    )
    if (
        previous
        and metric_code == "diluted_eps"
        and short_eps_metric(previous[0].quote) == "basic_eps"
    ):
        previous = previous[1:]
    if not previous:
        return ()
    if normalize_label(previous[0].quote) in EPS_PARENT_LABELS:
        parent = previous[:1]
    elif (
        len(previous) >= 2
        and normalize_label(previous[0].quote) == "common shareholders"
        and re.fullmatch(
            r"(?:net )?(?:income|earnings) per share attributable to .+",
            normalize_label(previous[1].quote),
        )
        and 0 <= previous[0].bbox[1] - previous[1].bbox[3] <= 6
    ):
        parent = previous[1::-1]
    else:
        return ()
    return tuple(
        _fragment(
            document,
            context,
            quote=source.quote,
            locators=(SourceLocator(page_no=page, bbox=list(source.bbox)),),
        )
        for source in parent
    )


def _native_numeric_bbox(
    cell: NumericCell, original: Sequence[OriginalPdfRegion], *, allow_contained: bool = False
) -> tuple[float, float, float, float] | None:
    locator = cell.locator
    bbox = locator.bbox
    text = normalize_quote(cell.raw_text or "")
    if not bbox or not text:
        return None
    matches = [
        line
        for line in original
        if line.kind in {"word", "line"}
        and normalize_quote(line.quote) == text
        and bbox[0] <= (line.bbox[0] + line.bbox[2]) / 2 < bbox[2]
        and line.bbox[2] <= bbox[2] + 2
        and bbox[1] <= (line.bbox[1] + line.bbox[3]) / 2 < bbox[3]
        and (
            abs((line.bbox[1] + line.bbox[3] - bbox[1] - bbox[3]) / 2) <= 2
            or (
                allow_contained
                and bbox[0] <= line.bbox[0]
                and bbox[1] <= line.bbox[1]
                and line.bbox[2] <= bbox[2]
                and line.bbox[3] <= bbox[3]
            )
        )
    ]
    bounds = {line.bbox for line in matches}
    if len(bounds) == 1:
        return bounds.pop()
    words = {line.bbox for line in matches if line.kind == "word"}
    if len(words) != 1:
        return None
    word = words.pop()
    leading = {line.bbox for line in matches if line.kind == "line" and line.leading_space}
    trailing = {line.bbox for line in matches if line.kind == "line" and line.trailing_space}
    height = word[3] - word[1]
    # A line ending in padded spaces may have a taller glyph box than the same
    # numeric word. Keep the line's vertical extent within one token.
    vertical_padding = max(0.5, height * 0.15)
    if all(
        -0.5 <= word[0] - other[0] <= (height if other in leading else 0.5)
        and abs(other[1] - word[1])
        <= (vertical_padding if other in leading or other in trailing else 0.5)
        and -0.5 <= other[2] - word[2] <= max(3, height * (1.5 if other in trailing else 0.3))
        and abs(other[3] - word[3])
        <= (vertical_padding if other in leading or other in trailing else 0.5)
        for other in bounds
    ):
        return word
    return None


def _pdf_numeric_value_locator(
    cell: NumericCell, original: Sequence[OriginalPdfRegion]
) -> SourceLocator:
    """Prefer the exact native glyph line inside the same persisted cell."""
    bbox = _native_numeric_bbox(cell, original)
    return replace(cell.locator, bbox=list(bbox)) if bbox is not None else cell.locator


_CNY_STATEMENT_TITLES = {"合并资产负债表", "合并利润表", "合并损益表", "合并现金流量表"}
_CNY_UNITS = {1: "元", 1000: "千元", 10000: "万元", 100000000: "亿元"}
_CN_CALENDAR_CAPTION = re.compile(r"((?:19|20)\d{2})年1月?[—–－\-至~～]12月")
_CN_NOTE_NUMBER = re.compile(r"[一二三四五六七八九十]+、\d{1,3}(?:[（(]\d{1,3}[）)])?")
_MIXED_CELL_AMOUNT = re.compile(r"-?\d[\d,]*(?:\.\d+)?|\(\d[\d,]*(?:\.\d+)?\)")


def _a_share_note_amount(
    cell: LoadedCell, locator: SourceLocator, native: Sequence[OriginalPdfRegion]
) -> NumericCell | None:
    """Prove the two separate original lines behind a fused note/amount grid cell."""
    parts = (cell.raw_text or "").split()
    if not locator.bbox or len(parts) != 2:
        return None
    note, amount = parts
    if not _CN_NOTE_NUMBER.fullmatch(note) or not _MIXED_CELL_AMOUNT.fullmatch(amount):
        return None
    value = parse_number(amount)
    if value is None:
        return None
    candidate = NumericCell(
        cell.cell_id, cell.row_idx, cell.col_idx, value, amount, cell.header_path, locator
    )
    bbox = _native_numeric_bbox(candidate, native)
    if bbox is None:
        return None
    left = locator.bbox[0]
    amounts = {
        region.text_block
        for region in native
        if region.kind == "line"
        and region.quote.strip() == amount
        and abs(region.bbox[0] - bbox[0]) <= 0.5
        and abs(region.bbox[1] - bbox[1]) <= 0.5
    }
    notes = [
        region
        for region in native
        if region.kind == "line"
        and region.quote.strip() == note
        and region.text_block is not None
        and region.text_block in amounts
        and left <= region.bbox[0] < region.bbox[2] <= bbox[0]
        and abs((region.bbox[1] + region.bbox[3] - bbox[1] - bbox[3]) / 2) <= 4
    ]
    return candidate if len(notes) == 1 else None


def _a_share_cash_label(
    text: str, locator: SourceLocator, native: Sequence[OriginalPdfRegion]
) -> str:
    """Unfuse a cash-flow label and its separately printed note reference."""
    label, sep, note = text.rpartition(" ")
    bbox = locator.bbox
    if not sep or not bbox or not _CN_NOTE_NUMBER.fullmatch(note):
        return text
    regions = [
        region
        for region in native
        if region.kind == "line"
        and bbox[0] - 1 <= region.bbox[0] < region.bbox[2] <= bbox[2] + 1
        and bbox[1] <= (region.bbox[1] + region.bbox[3]) / 2 < bbox[3]
    ]
    labels = [
        region for region in regions if normalize_label(region.quote) == normalize_label(label)
    ]
    notes = [region for region in regions if normalize_label(region.quote) == normalize_label(note)]
    if len(labels) == len(notes) == 1 and labels[0].bbox[2] < notes[0].bbox[0]:
        return label
    return text


def _a_share_calendar_cells(
    cells: Sequence[NumericCell],
    lines: Sequence[SourceFragment],
    statement: SourceFragment,
) -> tuple[tuple[NumericCell, ...], tuple[SourceFragment, ...]]:
    """Prove the current Jan–Dec column from the visible caption and year header."""
    anchor = statement.locators[0]
    if anchor.bbox is None:
        return tuple(cells), ()
    local = [
        (line, loc.bbox)
        for line in lines
        for loc in line.locators
        if loc.page_no == anchor.page_no and loc.bbox and loc.bbox[1] >= anchor.bbox[3]
    ]
    captions = [
        (line, bbox, match[1])
        for line, bbox in local
        if (match := _CN_CALENDAR_CAPTION.fullmatch("".join(line.quote.split())))
    ]
    if len(captions) != 1:
        return tuple(cells), ()
    caption, caption_box, year = captions[0]
    year_label = f"{year}年度"
    matches = []
    for cell in cells:
        locator = cell.locator
        if (
            cell.inline_period is not None
            or "".join("".join(cell.header_path).split()) != year_label
            or locator.page_no != anchor.page_no
            or not locator.bbox
        ):
            continue
        left, top, right, _ = locator.bbox
        headers = [
            line
            for line, bbox in local
            if "".join(line.quote.split()) == year_label
            and caption_box[3] <= bbox[1] < bbox[3] <= top
            and left <= (bbox[0] + bbox[2]) / 2 < right
        ]
        if len(headers) == 1:
            matches.append((cell, headers[0]))
    if len(matches) != 1:
        return tuple(cells), ()
    cell, header = matches[0]
    derived = (f"{year}年1月1日至{year}年12月31日",)
    return (
        tuple(replace(item, header_path=derived) if item is cell else item for item in cells),
        (caption, header),
    )


def _cash_continuation_witnesses(
    previous: Sequence[OriginalPdfRegion],
    current: Sequence[OriginalPdfRegion],
    year: str,
    row_top: float,
) -> tuple[OriginalPdfRegion, ...]:
    """Prove a financing section continues the preceding consolidated statement."""
    previous = [region for region in previous if region.kind == "line"]
    current = [region for region in current if region.kind == "line" and region.bbox[3] <= row_top]
    headings = [region for region in previous if chinese_scoped_statement_title(region.quote)]
    anchor = max(headings, key=lambda region: region.bbox[3], default=None)
    if (
        anchor is None
        or chinese_scoped_statement_title(anchor.quote) != "合并现金流量表"
        or any(chinese_scoped_statement_title(region.quote) for region in current)
    ):
        return ()
    investing = [
        region
        for region in previous
        if region.bbox[1] > anchor.bbox[3]
        and re.fullmatch(r"投资活动(?:使用|产生)的现金流量净额", "".join(region.quote.split()))
    ]
    financing = [
        region
        for region in current
        if re.fullmatch(
            r"(?:[一二三四五六]+、)?筹资活动产生的现金流量[:：]", "".join(region.quote.split())
        )
    ]
    footers = [
        region
        for region in previous
        if "".join(region.quote.split()).rstrip("。") == "后附财务报表附注为本财务报表的组成部分"
    ]
    if (
        len(investing) != 1
        or len(financing) != 1
        or len(footers) != 1
        or investing[0].bbox[3] > footers[0].bbox[1]
    ):
        return ()
    edges = []
    for page_lines, top, bottom in (
        (previous, anchor.bbox[3], min(anchor.bbox[3] + 110, investing[0].bbox[1])),
        (current, 0, min(150, financing[0].bbox[1])),
    ):
        pair = []
        for label in (f"{year}年", f"{int(year) - 1}年"):
            matches = [
                region
                for region in page_lines
                if top <= region.bbox[1]
                and region.bbox[3] <= bottom
                and "".join(region.quote.split()) == label
            ]
            if len(matches) != 1:
                return ()
            pair.append(matches[0])
        if abs(pair[0].bbox[1] - pair[1].bbox[1]) > 3 or pair[0].bbox[2] >= pair[1].bbox[0]:
            return ()
        edges.append(pair)
    if any(abs(a.bbox[2] - b.bbox[2]) > 12 for a, b in zip(*edges, strict=True)):
        return ()
    return (anchor, *edges[0], investing[0], footers[0], *edges[1], financing[0])


def _a_share_amount_proof(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    table: LoadedTable,
    headers: Sequence[LoadedCell],
    cells: Sequence[NumericCell],
) -> tuple[str, int, tuple[SourceFragment, ...]] | None:
    title = chinese_scoped_statement_title(table.title or "")
    preceding = _preceding_statement_page(table)
    page = preceding or table.page_no
    if page is None or not cells:
        return None
    row_pages = {cell.locator.page_no for cell in cells}
    if None in row_pages or any(not cell.locator.bbox for cell in cells):
        return None
    pages = {number for number in row_pages if number is not None}
    continuation_witnesses: tuple[OriginalPdfRegion, ...] = ()
    if not table.title and page > 1 and pages == {page}:
        presentation = snapshot.original_a_share_presentation.get(document.doc_id)
        if presentation and presentation.report_period and presentation.calendar:
            continuation_witnesses = _cash_continuation_witnesses(
                snapshot.original_pages.get((document.doc_id, page - 1), ()),
                snapshot.original_pages.get((document.doc_id, page), ()),
                presentation.report_period[0],
                min(cell.locator.bbox[1] for cell in cells if cell.locator.bbox),
            )
            if continuation_witnesses:
                title = "合并现金流量表"
                page -= 1
    if title not in _CNY_STATEMENT_TITLES:
        return None
    if (
        not pages
        or min(pages) < page
        or any(
            not snapshot.original_pages.get((document.doc_id, number))
            for number in range(page, max(pages) + 1)
        )
    ):
        return None
    top = [cell.bbox[1] for cell in headers if cell.page_no == page and cell.bbox] + [
        cell.locator.bbox[1] for cell in cells if cell.locator.page_no == page and cell.locator.bbox
    ]
    if continuation_witnesses:
        top.append(continuation_witnesses[0].bbox[3])
    if preceding is not None:
        top.extend(
            region.bbox[3]
            for region in snapshot.original_pages[(document.doc_id, preceding)]
            if region.kind == "page"
        )
    if not top:
        return None
    start = min(top)
    native = snapshot.original_pages[(document.doc_id, page)]
    headings = [
        region
        for region in native
        if region.kind == "line"
        and region.bbox[3] <= start
        and chinese_scoped_statement_title(region.quote)
    ]
    anchor = max(headings, key=lambda region: region.bbox[3], default=None)
    if anchor is None or chinese_scoped_statement_title(anchor.quote) != title:
        return None
    scoped_bottom = min(
        [start + 70]
        + [
            cell.locator.bbox[1]
            for cell in cells
            if cell.locator.page_no == page and cell.locator.bbox
        ]
        + [
            region.bbox[1]
            for region in native
            if region.kind == "line"
            and region.bbox[1] >= start
            and chinese_scoped_statement_title(region.quote)
        ]
    )
    lines = [
        region
        for region in native
        if region.kind == "line"
        and anchor.bbox[3] <= region.bbox[1]
        and region.bbox[3] <= scoped_bottom
    ]
    for number in range(page + 1, max(pages) + 1):
        row_top = min(
            (
                cell.locator.bbox[1]
                for cell in cells
                if cell.locator.page_no == number and cell.locator.bbox
            ),
            default=float("inf"),
        )
        continuation = [
            region
            for region in snapshot.original_pages[(document.doc_id, number)]
            if region.kind == "line" and region.bbox[3] <= row_top
        ]
        if any(
            (heading := chinese_scoped_statement_title(region.quote)) and heading != title
            for region in continuation
        ):
            return None
        lines.extend(continuation)
    declarations = [
        (region, parsed)
        for region in lines
        if (parsed := chinese_amount_declaration(region.quote)) is not None
    ]
    currencies = set().union(*(parsed[0] for _, parsed in declarations))
    scales = set().union(*(parsed[1] for _, parsed in declarations))
    if len(scales) > 1 or currencies - {"CNY"} or table.currency not in {None, "CNY"}:
        return None
    sources = [anchor, *continuation_witnesses[1:], *(region for region, _ in declarations)]
    if not scales:
        presentation = snapshot.original_a_share_presentation.get(document.doc_id)
        if presentation is None or presentation.scale is None:
            return None
        report_scale, witness = presentation.scale
        if table.scale != report_scale or any(
            re.match(r"^[（(]?(?:金额)?单位[:：]", "".join(region.quote.split()))
            and chinese_amount_declaration(region.quote) is None
            for region in lines
        ):
            return None
        scales.add(report_scale)
        sources.append(witness)
        currencies.add("CNY")  # scale witness explicitly states CNY
    if not currencies:
        report = snapshot.original_pdf_currencies.get(document.doc_id)
        presentation = snapshot.original_a_share_presentation.get(document.doc_id)
        if (
            presentation
            and report is not None
            and report == presentation.currency
            and presentation.currency_support
        ):
            sources.extend((report, *presentation.currency_support))
        elif report is not None and detect_report_currencies(report.quote) == {"CNY"}:
            sources.append(report)
        elif report is None and presentation and presentation.glossary_currency:
            glossary = presentation.glossary_currency
            units = re.split(
                r"[、，,/；;（()）]", "".join(glossary.quote.split()).partition("指")[0]
            )
            if _CNY_UNITS.get(next(iter(scales))) not in units:
                return None
            sources.append(glossary)
        elif report is None and presentation and scales == {1}:
            witnesses = {
                "合并利润表": presentation.income_currency,
                "合并现金流量表": presentation.cash_currency,
            }.get(title)
            if (
                not witnesses
                or witnesses[0].page_no != page
                or abs(witnesses[0].bbox[1] - anchor.bbox[1]) > 2
            ):
                return None
            sources.extend(witnesses)
        else:
            return None
    scale = scales.pop()
    if scale not in _CNY_UNITS:
        return None
    return (
        _CNY_UNITS[scale],
        scale,
        tuple(
            _fragment(
                document,
                context,
                quote=source.quote,
                locators=(SourceLocator(page_no=source.page_no, bbox=list(source.bbox)),),
            )
            for source in sources
        ),
    )


def _a_share_native_annual_cells(
    cells: tuple[NumericCell, ...],
    lines: Sequence[SourceFragment],
    statement: SourceFragment,
    report_year: str | None = None,
    *,
    column_cells: tuple[NumericCell, ...] | None = None,
    continuation_page: int | None = None,
) -> tuple[tuple[NumericCell, ...], tuple[SourceFragment, ...]]:
    """Bind a printed calendar year to the same-page column when grid headers are absent."""
    anchor = statement.locators[0]
    columns_for_alignment = column_cells or cells
    if not anchor.bbox or len(columns_for_alignment) != 2:
        return cells, ()
    page = continuation_page or anchor.page_no
    top = 0 if continuation_page else anchor.bbox[3]
    bottom = 150 if continuation_page else top + 110
    balance = chinese_scoped_statement_title(statement.quote) == "合并资产负债表"
    suffix = "年12月31日" if balance else "年度"
    local = [
        (line, loc.bbox, "".join(line.quote.split()))
        for line in lines
        for loc in line.locators
        if loc.page_no == page and loc.bbox and top <= loc.bbox[1] <= bottom
    ]
    captions = [
        (line, box, text[:4])
        for line, box, text in local
        if re.fullmatch(rf"(?:19|20)\d{{2}}{suffix}", text)
    ]
    if len(captions) == 1:
        caption, box, year = captions[0]
        lower = box[3]
    elif (
        not captions
        and report_year is not None
        and not balance
        and not any(re.match(r"(?:19|20)\d{2}年.+", text) for _, _, text in local)
    ):
        caption, year = None, report_year
        lower = top
    else:
        return cells, ()
    columns = {}
    for label in (f"{year}年", f"{int(year) - 1}年"):
        hits = [
            (line, bounds) for line, bounds, text in local if text == label and lower <= bounds[1]
        ]
        if len(hits) != 1:
            return cells, ()
        header, bounds = hits[0]
        aligned = [
            cell
            for cell in columns_for_alignment
            if cell.locator.page_no == page
            and (bbox := cell.locator.bbox)
            and bbox[0] <= (bounds[0] + bounds[2]) / 2 < bbox[2]
            and bounds[3] <= bbox[1]
        ]
        if len(aligned) != 1:
            return cells, ()
        columns[label] = (aligned[0], header, bounds)
    (current, header, current_box), (prior, prior_header, prior_box) = columns.values()
    stored_header = "".join("".join(current.header_path).split())
    consistent_headers = {"", year, f"{year}年"}
    if not balance:
        consistent_headers.add(f"{year}年度")
    if (
        current is prior
        or not any(cell.cell_id == current.cell_id for cell in cells)
        or abs(current_box[1] - prior_box[1]) > 3
        or stored_header not in consistent_headers
    ):
        return cells, ()
    derived = (f"{year}年12月31日" if balance else f"{year}年1月1日至{year}年12月31日",)
    return (
        tuple(
            replace(cell, header_path=derived) if cell.cell_id == current.cell_id else cell
            for cell in cells
        ),
        (caption, header, prior_header) if caption else (header, prior_header),
    )


def _pdf_statement_currency(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    table: LoadedTable,
    headers: Sequence[LoadedCell],
    cells: Sequence[NumericCell],
) -> SourceFragment | None:
    proof = snapshot.original_pdf_currencies.get(document.doc_id)
    if (
        proof is None
        or table.currency is not None
        or table.statement_kind is None
        or "consolidated" not in (table.title or "").casefold()
        or not cells
    ):
        return None
    page = cells[0].locator.page_no
    boxes = [
        cell.locator.bbox for cell in cells if cell.locator.page_no == page and cell.locator.bbox
    ]
    header_bottoms = [cell.bbox[3] for cell in headers if cell.page_no == page and cell.bbox]
    if page is None or len(boxes) != len(cells) or not header_bottoms:
        return None
    start = max(header_bottoms)
    left, right = min(box[0] for box in boxes), max(box[2] for box in boxes)
    # Require a dollar marker inside the numeric columns near the start of the
    # same statement. The document declaration supplies the country of origin.
    if not any(
        region.kind == "word"
        and region.quote == "$"
        and left - 25 <= region.bbox[0] <= right
        and start - 2 <= region.bbox[1] <= start + 70
        for region in snapshot.original_pages.get((document.doc_id, page), ())
    ):
        return None
    return _fragment(
        document,
        context,
        quote=proof.quote,
        locators=(SourceLocator(page_no=proof.page_no, bbox=list(proof.bbox)),),
    )


def _pdf_total_revenue_proof(
    document: LoadedDocument,
    context: HydrationContext,
    table: LoadedTable,
    row_label: str,
    cells: Sequence[NumericCell],
    reconciliations: Sequence[RevenueReconciliation],
) -> SourceFragment | None:
    if (
        normalize_label(row_label) not in RECONCILABLE_REVENUE_LABELS
        or consolidated_statement_heading(table.title or "") != "income"
        or table.currency != "USD"
        or (table.unit, table.scale) != ("million", 1_000_000)
        or not 2 <= len(cells) <= 4
    ):
        return None
    values: dict[int, Decimal] = {}
    for cell in cells:
        years = set(re.findall(r"\b(?:19|20)\d{2}\b", " ".join(cell.header_path)))
        if len(years) != 1 or cell.value is None or cell.locator.page_no is None:
            return None
        year = int(years.pop())
        if year in values:
            return None
        values[year] = cell.value
    # Require a complete matching series, with no conflicting total for a
    # comparable year in any other recognized note in the same report.
    if any(
        value != values[year]
        for note in reconciliations
        for year, value in note.values
        if year in values
    ):
        return None
    for reconciliation in reconciliations:
        if dict(reconciliation.values) != values:
            continue
        proof = reconciliation.source
        return _fragment(
            document,
            context,
            quote=proof.quote,
            locators=(SourceLocator(page_no=proof.page_no, bbox=list(proof.bbox)),),
        )
    return None


def _pdf_fiscal_note_blocks(
    snapshot: HydrationSnapshot, document: LoadedDocument, context: HydrationContext
) -> tuple[tuple[SourceFragment, ...], ...]:
    """Preserve native text-block boundaries when reading fiscal calendar notes."""
    blocks: dict[tuple[int, int], list[OriginalPdfRegion]] = {}
    for page in snapshot.fiscal_note_pages.get(document.doc_id, ()):
        for region in snapshot.original_pages.get((document.doc_id, page), ()):
            if region.text_block is not None:
                blocks.setdefault((page, region.text_block), []).append(region)
    return tuple(
        tuple(
            _fragment(
                document,
                context,
                quote=region.quote,
                locators=(SourceLocator(page_no=region.page_no, bbox=list(region.bbox)),),
            )
            for region in lines
        )
        for lines in blocks.values()
        if any(re.search(r"\b(?:52|53)\s+weeks\b", line.quote, re.IGNORECASE) for line in lines)
    )


def _duplicate_quote_gap(blocks: Sequence[LoadedBlock]) -> str | None:
    """重复引文消歧检查（§十四 / ADR-0029 §3）。

    同一引文在块跨度内多处出现时，**每一处**都必须带稳定锚点才能确定
    出处；缺一处的返回缺口描述（不能任选第一处）。可消歧返回 None。
    """
    first_seen: dict[str, LoadedBlock] = {}
    for block in blocks:
        key = normalize_quote(block.text or "")
        if not key:
            continue
        previous = first_seen.get(key)
        if previous is None:
            first_seen[key] = block
            continue
        if not (_stable_anchor(previous) and _stable_anchor(block)):
            return (
                f"引文 {key[:40]!r} 在块跨度内重复（block_order="
                f"{previous.order_index}/{block.order_index}）且缺稳定锚点"
            )
    return None


def _para_blocks(
    snapshot: HydrationSnapshot, doc_id: uuid.UUID, low: int, high: int
) -> list[LoadedBlock]:
    """块跨度内的 para 块（按阅读序）。

    只取 para：text 片的正文来自 PARA 块（`chunking/text.py` 规则 1），
    title 是边界与上下文、table/figure/header/footer 各有归属，都不进
    text 片的正文。
    """
    return sorted(
        (
            block
            for block in snapshot.blocks
            if block.doc_id == doc_id
            and block.block_type == "para"
            and (block.text or "").strip()
            and low <= block.order_index <= high
        ),
        key=lambda block: block.order_index,
    )


def hydrate_narrative_chunk(
    chunk: LoadedChunk,
    ranked: RankedItem,
    snapshot: HydrationSnapshot,
    context: HydrationContext,
) -> HydrationResult[HydratedNarrative]:
    """narrative 片回原文：quote 由块文本重组，多 locator 逐块给坐标。"""
    if chunk.doc_id not in context.allowed_doc_ids:
        return _fail(
            HydrationFailure.SCOPE_VIOLATION,
            f"chunk {chunk.chunk_id} 属于文档 {chunk.doc_id}，不在允许范围",
        )
    document = snapshot.documents.get(chunk.doc_id)
    if document is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"documents 行缺失：{chunk.doc_id}")
    if (failure := snapshot.original_failures.get(document.doc_id)) is not None:
        return _fail(failure, f"原件校验失败 {failure.value}，文档 {document.doc_id}")
    if chunk.min_block_order is None or chunk.max_block_order is None:
        return _fail(
            HydrationFailure.LOCATOR_MISSING,
            "text 片缺 block 跨度（min/max_block_order 为空），无法回原文",
        )
    blocks = _para_blocks(snapshot, chunk.doc_id, chunk.min_block_order, chunk.max_block_order)
    if not blocks:
        return _fail(
            HydrationFailure.SOURCE_DELETED,
            f"块跨度 [{chunk.min_block_order}, {chunk.max_block_order}] 内没有 para 块",
        )
    gap = _duplicate_quote_gap(blocks)
    if gap is not None:
        return _fail(HydrationFailure.DUPLICATE_QUOTE_AMBIGUOUS, gap)
    # 保真校验：块文本拼接必须是检索文本的**后缀**——text 片 = section
    # prefix + 块拼接，prefix 不进口径。不等 = chunk 与 blocks 漂移
    # （重建/改版未同步），宁失败不把模板文本当引文交付。
    joined = " ".join(block.text or "" for block in blocks).strip()
    normalized_joined = normalize_quote(joined)
    normalized_chunk = normalize_quote(chunk.text)
    if not normalized_joined or not normalized_chunk.endswith(normalized_joined):
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"块文本无法复现检索文本后缀（chunk={chunk.chunk_id}）：块引用与 chunk 不同步",
        )
    fragment = _fragment(
        document,
        context,
        quote=joined,
        locators=tuple(
            SourceLocator(
                page_no=block.page_no,
                bbox=block.bbox,
                block_order=block.order_index,
                source_anchor=block.source_anchor,
            )
            for block in blocks
        ),
    )
    return _ok(
        HydratedNarrative(
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            fragment=fragment,
            pre_rerank_rank=ranked.pre_rerank_rank,
            final_rank=ranked.final_rank,
            rrf_score=ranked.rrf_score,
            rerank_score=ranked.rerank_score,
            scoring_source=ranked.scoring_source,
            channel_ranks=dict(ranked.channel_ranks),
            channel_scores=dict(ranked.channel_scores),
            context_fragments=_original_context_fragments(
                snapshot, document, context, fragment.locators
            ),
        )
    )


def _period_headers(cells: Sequence[LoadedCell]) -> tuple[str, ...]:
    """数值格的期间列头（含年份的 header_path 层级，去重保序）。

    给"这一列是哪一期"的上文；§十四 要求 table 行证据带期间列头。
    """
    headers: list[str] = []
    for cell in cells:
        for level in cell.header_path:
            if _YEAR_RE.search(level) and level not in headers:
                headers.append(level)
    return tuple(headers)


def _num_list(value: object) -> list[float] | None:
    """JSONB 里的 bbox → `[float]`；不是数字列表返回 None（不猜）。"""
    if not isinstance(value, list):
        return None
    numbers: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return None
        numbers.append(float(item))
    return numbers


def _row_source_mapping(
    table: LoadedTable, row_idx: int
) -> tuple[tuple[int, ...], tuple[list[float] | None, ...], Mapping[str, object] | None]:
    """`tables.source_pages` 里该逻辑行的原始坐标（跨页还原，§十四）。

    结构：`{"rows": {"<row_idx>": {"pages": [...], "bboxes": [...],
    "origin": {...}}}}`（`ingest/store.py::_source_pages`）。解析 defensive：
    字段缺失/类型不符时返回空，不猜。
    """
    payload = table.source_pages
    if not isinstance(payload, Mapping):
        return (), (), None
    rows = payload.get("rows")
    if not isinstance(rows, Mapping):
        return (), (), None
    entry = rows.get(str(row_idx))
    if not isinstance(entry, Mapping):
        return (), (), None
    raw_pages = entry.get("pages", [])
    pages = tuple(p for p in raw_pages if isinstance(p, int)) if isinstance(raw_pages, list) else ()
    raw_bboxes = entry.get("bboxes", [])
    bboxes: tuple[list[float] | None, ...] = (
        tuple(_num_list(bbox) for bbox in raw_bboxes) if isinstance(raw_bboxes, list) else ()
    )
    origin = entry.get("origin")
    return pages, bboxes, origin if isinstance(origin, Mapping) else None


def _cell_locator(
    cell: LoadedCell, table: LoadedTable, *, table_anchor: str | None = None
) -> SourceLocator:
    """表格格定位符：页码/bbox + 表序号 + 原始行列（跨重建稳定）。"""
    page_no = cell.page_no if cell.page_no is not None else table.page_no
    return SourceLocator(
        page_no=page_no,
        bbox=cell.bbox,
        table_ordinal=table.ordinal,
        row_idx=cell.row_idx,
        col_idx=cell.col_idx,
        source_anchor=table_anchor if page_no is None and cell.bbox is None else None,
    )


def _preceding_statement_page(table: LoadedTable) -> int | None:
    page = table.extraction_metadata.get("preceding_statement_page")
    if type(page) is int and page > 0 and table.page_no == page + 1:
        return page
    return None


def _crosses_pdf_statement_boundary(
    snapshot: HydrationSnapshot, table: LoadedTable, locator: SourceLocator
) -> bool:
    title = chinese_scoped_statement_title(table.title or "")
    if not title or table.page_no is None or locator.page_no is None or not locator.bbox:
        return False
    preceding = _preceding_statement_page(table)
    for page in range(locator.page_no, (preceding or table.page_no) - 1, -1):
        regions = snapshot.original_pages.get((table.doc_id, page), ())
        headings = [
            (region.bbox[3], heading)
            for region in regions
            if region.kind == "line"
            and (page != locator.page_no or region.bbox[3] <= locator.bbox[1])
            and (heading := chinese_scoped_statement_title(region.quote))
        ]
        if headings:
            last_y = max(y for y, _ in headings)
            return {heading for y, heading in headings if abs(y - last_y) <= 1} != {title}
    return preceding is not None


def _cell_context_fragments(
    cells: Sequence[LoadedCell],
    document: LoadedDocument,
    table: LoadedTable,
    context: HydrationContext,
    *,
    table_anchor: str | None = None,
) -> tuple[SourceFragment, ...]:
    """逐格交付真实上下文；不把 fact.label/header_path 元数据冒充原文。

    每格独立携带自己的坐标，避免把行标签的引文绑定到答案数字格。
    缺失或空白的原格不从检索模板或元数据补写。
    """
    fragments = []
    seen: set[uuid.UUID] = set()
    for cell in cells:
        quote = (cell.raw_text or cell.norm_text or "").strip()
        if cell.table_id != table.table_id or cell.cell_id in seen or not quote:
            continue
        seen.add(cell.cell_id)
        locator = _cell_locator(cell, table, table_anchor=table_anchor)
        fragments.append(_fragment(document, context, quote=quote, locators=(locator,)))
    return tuple(fragments)


def _row_chunk_quote(cells: Sequence[LoadedCell]) -> str:
    """行原文引文：行内非空格子的原文按列序拼接。

    用 `raw_text`（保真）而不是 `norm_text`，更不是 row_qi 模板。
    """
    return " | ".join(
        (cell.raw_text or cell.norm_text or "").strip()
        for cell in cells
        if (cell.norm_text or "").strip()
    )


def _inline_cell_period(
    evidence: Mapping[str, Any], row: int, col: int
) -> tuple[date | None, date] | None:
    bindings = evidence.get("cells", {}).get(f"{row},{col}", [])
    if len(bindings) != 1 or bindings[0].get("hidden"):
        return None
    attrs = dict(bindings[0]["attributes"])
    contexts = evidence.get("contexts", {}).get(attrs.get("contextref"), [])
    if len(contexts) != 1:
        return None
    namespace = "http://www.xbrl.org/2003/instance"
    periods = [
        node
        for node in contexts[0].get("children", [])
        if node["namespace"] == namespace and node["tag"].rsplit(":", 1)[-1] == "period"
    ]
    if len(periods) != 1:
        return None
    children = periods[0]["children"]
    try:
        dates = {
            node["tag"].rsplit(":", 1)[-1]: date.fromisoformat(node["text"].strip())
            for node in children
            if node["namespace"] == namespace
        }
    except ValueError:
        return None
    if len(children) == 1 and "instant" in dates:
        return None, dates["instant"]
    if len(children) == 2 and dates.keys() == {"startdate", "enddate"}:
        return dates["startdate"], dates["enddate"]
    return None


def _inline_cell_concept(
    evidence: Mapping[str, Any], row: int, col: int
) -> InlineConceptIdentity | None:
    bindings = evidence.get("cells", {}).get(f"{row},{col}", [])
    if len(bindings) != 1 or bindings[0].get("hidden"):
        return None
    binding = bindings[0]
    attributes = dict(binding["attributes"])
    prefix, _, local = (attributes.get("name") or "").partition(":")
    namespace = binding["namespaces"].get(prefix)
    contexts = evidence.get("contexts", {}).get(attributes.get("contextref"), [])
    if not namespace or not local or len(contexts) != 1:
        return None
    # A dimension or scenario can refer to a different population even within one filing.
    if any(
        child["tag"].rsplit(":", 1)[-1] in {"segment", "scenario"}
        for node in contexts[0].get("children", [])
        for child in (node, *node.get("children", []))
    ):
        return None
    identifiers = [
        child
        for node in contexts[0].get("children", [])
        if node["tag"].rsplit(":", 1)[-1] == "entity"
        for child in node.get("children", [])
        if child["tag"].rsplit(":", 1)[-1] == "identifier"
        and child["namespace"] == "http://www.xbrl.org/2003/instance"
    ]
    if len(identifiers) != 1:
        return None
    identifier = identifiers[0]
    scheme = dict(identifier["attributes"]).get("scheme")
    entity = identifier["text"].strip()
    return (namespace, local, scheme, entity) if scheme and entity else None


def _rebind_statement_row(
    snapshot: HydrationSnapshot,
    document: LoadedDocument,
    context: HydrationContext,
    table: LoadedTable,
    label_cell: LoadedCell,
    numeric_cells: tuple[NumericCell, ...],
) -> tuple[str, str, str, int, tuple[NumericCell, ...], tuple[SourceFragment, ...]] | None:
    metric = by_code(context.a_share_metric_code or "")
    if (
        metric is None
        or metric.statement not in REBIND_TITLES
        or label_cell.page_no is None
        or not label_cell.bbox
        or not label_cell.norm_text
    ):
        return None
    income = metric.statement == "income_statement"
    if income and (
        table.statement_kind != metric.statement
        or chinese_scoped_statement_title(table.title or "") != REBIND_TITLES[metric.statement]
        or table.page_no != label_cell.page_no - 1
    ):
        return None
    # No amount is inferred from neighboring text; bind two independently
    # verified glyph boxes to the existing cells in this exact persisted row.
    page = label_cell.page_no
    original = snapshot.original_pages.get((document.doc_id, page), ())
    cells = []
    for cell in numeric_cells:
        if cell.locator.page_no != page or parse_number(cell.raw_text) != cell.value:
            continue
        box = cell.locator.bbox
        if not box:
            continue
        # A padded line region can describe the same glyphs as a word. For this
        # path require a unique whole native word, not a clipped substring.
        hits = {
            region.bbox
            for region in original
            if region.kind == "word"
            and normalize_quote(region.quote) == normalize_quote(cell.raw_text or "")
            and box[0] - 1 <= region.bbox[0]
            and region.bbox[2] <= box[2] + 1
            and box[1] <= (region.bbox[1] + region.bbox[3]) / 2 <= box[3]
        }
        if len(hits) == 1:
            cells.append((hits.pop(), cell))
    if len(cells) != 2:
        return None
    (left, current), (right, prior) = sorted(cells, key=lambda pair: pair[0][0])
    if left[2] >= right[0] or abs(left[1] - right[1]) > 3:
        return None
    raw_label = "".join(normalize_text(label_cell.norm_text).split())
    label = strip_statement_label_number(raw_label)
    # The metric is only a filter. The printed label is checked again when the
    # resulting row is bound to the user request by qualify_table_item.
    bbox = label_cell.bbox
    proof = prove_statement_row(
        {
            n: regions
            for (doc, n), regions in snapshot.original_pages.items()
            if doc == document.doc_id
        },
        kind=metric.statement,
        page=page,
        boxes=(left, right),
        labels=frozenset({raw_label, label}),
        presentation=snapshot.original_a_share_presentation.get(document.doc_id),
        wrapped_label_bbox=(bbox[0], bbox[1], bbox[2], bbox[3]) if income else None,
    )
    if proof is None:
        return None
    if not all(
        bbox[0] - 2 <= (b[0] + b[2]) / 2 <= bbox[2] + 2 and bbox[1] <= (b[1] + b[3]) / 2 <= bbox[3]
        for b in (part.bbox for part in proof.label)
    ):
        return None
    qualified = tuple(
        replace(cell, header_path=(header,), locator=replace(cell.locator, bbox=list(bbox)))
        for cell, bbox, header in zip((current, prior), (left, right), proof.headers, strict=True)
    )
    fragments = tuple(
        _fragment(
            document,
            context,
            quote=region.quote,
            locators=(SourceLocator(page_no=region.page_no, bbox=list(region.bbox)),),
        )
        for region in (*proof.witnesses, *proof.label)
    )
    printed_label = " ".join(part.quote for part in proof.label)
    return metric.statement, printed_label, proof.unit, proof.scale, qualified, fragments


def _hydrate_table_row(
    chunk: LoadedChunk,
    ranked: RankedItem,
    document: LoadedDocument,
    table: LoadedTable,
    table_anchor: str | None,
    snapshot: HydrationSnapshot,
    context: HydrationContext,
) -> HydrationResult[HydratedTable]:
    if context.a_share_metric_code and document.entity_id is None:
        return _fail(HydrationFailure.SCOPE_VIOLATION, "原件无唯一的已验证发行人绑定")
    if chunk.row_idx is None:
        return _fail(HydrationFailure.LOCATOR_MISSING, "row 片缺 row_idx，无法定位源行")
    if chunk.row_idx in table.extraction_metadata.get("clipped_label_rows", ()):
        return _fail(HydrationFailure.CLIPPED_ROW_LABEL, "原页同一行证实 PDF 标签左侧被截断")
    cells = snapshot.row_cells(table.table_id, chunk.row_idx)
    if not cells:
        return _fail(
            HydrationFailure.SOURCE_DELETED,
            f"表 {table.ordinal} 第 {chunk.row_idx} 行的单元格缺失（源可能已删）",
        )
    label_cell = next((cell for cell in cells if (cell.norm_text or "").strip()), None)
    if label_cell is None:
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"表 {table.ordinal} 第 {chunk.row_idx} 行没有可作引文的标签格",
        )
    # 保真校验：行标签必须原样出现在检索文本里（row_qi 模板含 {label}）。
    # 不在 = chunk 与 cells 漂移（表被重建而行片没同步），不交付。
    normalized_label = normalize_quote(label_cell.norm_text or "")
    if normalized_label not in normalize_quote(chunk.text):
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"行标签 {normalized_label[:40]!r} 未出现在检索文本中（chunk 与 cells 不同步）",
        )
    quote = _row_chunk_quote(cells)
    if not quote.strip():
        return _fail(HydrationFailure.QUOTE_MISMATCH, "行原文为空，无法组装引文")
    numeric_cells = tuple(
        NumericCell(
            cell_id=cell.cell_id,
            row_idx=cell.row_idx,
            col_idx=cell.col_idx,
            value=cell.value_num,
            raw_text=cell.raw_text,
            header_path=cell.header_path,
            locator=_cell_locator(cell, table, table_anchor=table_anchor),
        )
        for cell in cells
        if cell.value_num is not None
    )
    roles = table.extraction_metadata.get("source_column_roles", {})
    contexts = table.extraction_metadata.get("inline_scope_contexts", {})
    inline = table.extraction_metadata.get("inline_source_evidence", {})
    if inline.get("source_sha256") != document.file_hash:
        inline = {}
    statement_cells = tuple(
        replace(
            cell,
            inline_period=_inline_cell_period(inline, cell.row_idx, cell.col_idx),
            inline_concept=_inline_cell_concept(inline, cell.row_idx, cell.col_idx),
        )
        for cell in numeric_cells
        if roles.get(str(cell.col_idx)) not in {"note_reference", "entity_subset"}
        and not (
            context.a_share_table_proof
            and any(is_note_reference_heading(part) for part in cell.header_path)
            and not any(_YEAR_RE.search(part) for part in cell.header_path)
        )
        and not contexts.get(f"{cell.row_idx},{cell.col_idx}", {}).get("dimensions")
    )
    column_cells = statement_cells
    rebound = (
        _rebind_statement_row(snapshot, document, context, table, label_cell, numeric_cells)
        if context.a_share_metric_code
        and table.extraction_metadata.get("note_origin_authority") != "mda"
        else None
    )
    if rebound is None and any(
        _crosses_pdf_statement_boundary(snapshot, table, cell.locator) for cell in statement_cells
    ):
        return _fail(HydrationFailure.STATEMENT_BOUNDARY, "原件报表标题与逻辑表行的口径不符")
    headers = snapshot.header_cells(table.table_id)
    a_share_proof = None
    recovered: tuple[NumericCell, ...] = ()
    if rebound is not None:
        rebound_kind, rebound_label, unit, scale, statement_cells, witnesses = rebound
        a_share_proof = unit, scale, witnesses
        headers = []  # The persisted view may contain a different report heading.
    elif context.a_share_table_proof:
        a_share_proof = _a_share_amount_proof(
            snapshot,
            document,
            context,
            table,
            headers,
            statement_cells,
        )
        native_cells = []
        for cell in statement_cells:
            native = snapshot.original_pages.get((document.doc_id, cell.locator.page_no or 0), ())
            if parse_number(cell.raw_text) == cell.value and _native_numeric_bbox(cell, native):
                native_cells.append(cell)
        if a_share_proof is None or not native_cells:
            return _fail(
                HydrationFailure.QUOTE_MISMATCH, "A 股原表缺合并标题、人民币单位或原生金额"
            )
        statement_cells = tuple(native_cells)
        if chinese_scoped_statement_title(table.title or "") == "合并资产负债表":
            recovered = tuple(
                candidate
                for cell in cells
                if cell is not label_cell
                and cell.value_num is None
                and roles.get(str(cell.col_idx)) not in {"note_reference", "entity_subset"}
                and (
                    candidate := _a_share_note_amount(
                        cell,
                        _cell_locator(cell, table, table_anchor=table_anchor),
                        snapshot.original_pages.get((document.doc_id, cell.page_no or 0), ()),
                    )
                )
                is not None
                and not _crosses_pdf_statement_boundary(snapshot, table, candidate.locator)
            )
            statement_cells += recovered
    currency_proof = _pdf_statement_currency(
        snapshot, document, context, table, headers, statement_cells
    )
    heading_fragments = _pdf_heading_fragments(
        snapshot, document, context, headers, statement_cells
    )
    continued_cash = rebound is None and a_share_proof is not None and not table.title
    statement_title = "合并现金流量表" if continued_cash else table.title
    statement_kind = "cash_flow" if continued_cash else table.statement_kind
    if rebound is not None:
        statement_kind = rebound_kind
        statement_title = REBIND_TITLES[statement_kind]
    if continued_cash and re.fullmatch(r"[一二三四五六七八九十]+、", normalized_label):
        following = next((cell for cell in cells if cell.col_idx == label_cell.col_idx + 1), None)
        cash_balance = by_code("cash_at_end_of_period")
        if (
            following
            and cash_balance
            and normalize_label(following.norm_text or "") in cash_balance.aliases
        ):
            locator = _cell_locator(following, table, table_anchor=table_anchor)
            bbox = locator.bbox
            native = snapshot.original_pages.get((document.doc_id, locator.page_no or 0), ())
            if bbox and any(
                region.kind == "line"
                and normalize_label(region.quote) == normalize_label(following.norm_text or "")
                and bbox[0] <= (region.bbox[0] + region.bbox[2]) / 2 < bbox[2]
                and bbox[1] <= (region.bbox[1] + region.bbox[3]) / 2 < bbox[3]
                for region in native
            ):
                # The older row chunk indexed the standalone list number as its label.
                label_cell = following
    calendar_fragments: tuple[SourceFragment, ...] = ()
    if (
        rebound is None
        and a_share_proof
        and not continued_cash
        and statement_kind in {"income_statement", "cash_flow"}
    ):
        statement_cells, calendar_fragments = _a_share_calendar_cells(
            statement_cells,
            _pdf_heading_fragments(
                snapshot, document, context, headers, statement_cells, bare_years_only=False
            ),
            a_share_proof[2][0],
        )
    if (
        a_share_proof
        and not calendar_fragments
        and any(
            re.fullmatch(
                r"(?:(?:19|20)\d{2}(?:年度?)?)?", "".join("".join(cell.header_path).split())
            )
            for cell in statement_cells
        )
    ):
        anchor = a_share_proof[2][0]
        page_no = table.page_no if continued_cash else anchor.locators[0].page_no
        native_fragments = tuple(
            _fragment(
                document,
                context,
                quote=region.quote,
                locators=(SourceLocator(page_no=region.page_no, bbox=list(region.bbox)),),
            )
            for region in snapshot.original_pages.get((document.doc_id, page_no or 0), ())
            if region.kind == "line"
        )
        presentation = snapshot.original_a_share_presentation.get(document.doc_id)
        report_year = None
        report_witnesses: tuple[OriginalPdfRegion, ...] = ()
        if presentation and presentation.calendar and presentation.report_period:
            report_year, period_region = presentation.report_period
            report_witnesses = (period_region, presentation.calendar)
        statement_cells, calendar_fragments = _a_share_native_annual_cells(
            statement_cells,
            native_fragments,
            anchor,
            report_year,
            column_cells=column_cells if len(statement_cells) == 1 else None,
            continuation_page=page_no if continued_cash else None,
        )
        if len(calendar_fragments) == 2:
            calendar_fragments += tuple(
                _fragment(
                    document,
                    context,
                    quote=region.quote,
                    locators=(SourceLocator(page_no=region.page_no, bbox=list(region.bbox)),),
                )
                for region in report_witnesses
            )
    label = rebound_label if rebound is not None else label_cell.norm_text or ""
    if rebound is None and a_share_proof and statement_kind == "cash_flow":
        locator = _cell_locator(label_cell, table, table_anchor=table_anchor)
        label = _a_share_cash_label(
            label, locator, snapshot.original_pages.get((document.doc_id, locator.page_no or 0), ())
        )
    revenue_proof = _pdf_total_revenue_proof(
        document,
        context,
        table,
        label,
        statement_cells,
        snapshot.original_pdf_revenues.get(document.doc_id, ()),
    )
    eps_metric = eps_metric_for_label(label)
    parent: tuple[SourceFragment, ...] = ()
    if eps_metric is None and (short_metric := short_eps_metric(label)):
        parent = _pdf_eps_parent(
            snapshot,
            document,
            context,
            _cell_locator(label_cell, table),
            headers,
            statement_cells,
            short_metric,
        )
        if parent:
            eps_metric = short_metric
    eps_units: tuple[SourceFragment, ...] = ()
    if eps_metric is not None:
        eps_headings = heading_fragments or _pdf_heading_fragments(
            snapshot, document, context, headers, statement_cells, bare_years_only=False
        )
        if not any(
            has_other_eps_unit(source.quote) for source in eps_headings
        ) and not has_other_eps_unit(label):
            eps_units = tuple(
                source for source in eps_headings if is_eps_unit_exception(source.quote)
            )
    native_locators = {
        cell.col_idx: _pdf_numeric_value_locator(
            cell, snapshot.original_pages.get((document.doc_id, cell.locator.page_no), ())
        )
        for cell in statement_cells
        if cell.locator.page_no is not None
        and (
            a_share_proof
            or eps_units
            or consolidated_statement_heading(table.title or "")
            in {"income", "balance", "cash_flow"}
        )
    }
    # Column-period alignment uses the persisted cell bounds. The glyph bounds
    # only affect the preferred highlight for the already qualified source cell.
    pages, bboxes, origin = _row_source_mapping(table, chunk.row_idx)
    fragment = _fragment(
        document,
        context,
        quote=quote,
        locators=tuple(
            (native_locators.get(cell.col_idx) if cell.value_num is not None else None)
            or _cell_locator(cell, table, table_anchor=table_anchor)
            for cell in cells
            if (cell.norm_text or "").strip()
        ),
    )
    return _ok(
        HydratedTable(
            kind="row",
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            fragment=fragment,
            table_ordinal=table.ordinal,
            table_anchor=table_anchor,
            row_label=label,
            table_title=statement_title,
            statement_kind=statement_kind,
            statement_cells=statement_cells,
            pdf_heading_fragments=heading_fragments,
            pdf_fiscal_note_blocks=_pdf_fiscal_note_blocks(snapshot, document, context),
            eps_metric=eps_metric,
            eps_unit_proven=bool(eps_units),
            total_revenue_proven=revenue_proof is not None,
            source_entity_id=document.entity_id,
            numeric_cells=numeric_cells,
            period_headers=_period_headers([c for c in cells if c.value_num is not None]),
            unit=a_share_proof[0] if a_share_proof else table.unit,
            scale=a_share_proof[1] if a_share_proof else table.scale,
            currency="CNY" if a_share_proof else "USD" if currency_proof else table.currency,
            source_row_pages=pages,
            source_row_bboxes=bboxes,
            source_row_origin=origin,
            pre_rerank_rank=ranked.pre_rerank_rank,
            final_rank=ranked.final_rank,
            rrf_score=ranked.rrf_score,
            rerank_score=ranked.rerank_score,
            scoring_source=ranked.scoring_source,
            channel_ranks=dict(ranked.channel_ranks),
            channel_scores=dict(ranked.channel_scores),
            context_fragments=_cell_context_fragments(
                [c for c in headers if c.row_idx != chunk.row_idx],
                document,
                table,
                context,
                table_anchor=table_anchor,
            )
            + parent
            + eps_units
            + ((currency_proof,) if currency_proof else ())
            + (a_share_proof[2] if a_share_proof else ())
            + calendar_fragments
            + tuple(
                _fragment(
                    document,
                    context,
                    quote=cell.raw_text or "",
                    locators=(native_locators[cell.col_idx],),
                )
                for cell in recovered
            )
            + ((revenue_proof,) if revenue_proof else ())
            + _original_context_fragments(
                snapshot,
                document,
                context,
                fragment.locators
                + tuple(_cell_locator(c, table, table_anchor=table_anchor) for c in headers),
            ),
        )
    )


def _hydrate_table_intro(
    chunk: LoadedChunk,
    ranked: RankedItem,
    document: LoadedDocument,
    table: LoadedTable,
    table_anchor: str | None,
    snapshot: HydrationSnapshot,
    context: HydrationContext,
) -> HydrationResult[HydratedTable]:
    header_cells = snapshot.header_cells(table.table_id)
    texts = [
        (cell.raw_text or cell.norm_text or "").strip()
        for cell in header_cells
        if (cell.norm_text or "").strip()
    ]
    if not texts:
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"表 {table.ordinal} 没有表头格：intro 片的期间上下文无原文可引",
        )
    fragment = _fragment(
        document,
        context,
        quote=" | ".join(texts),
        locators=tuple(
            _cell_locator(cell, table, table_anchor=table_anchor) for cell in header_cells
        ),
    )
    return _ok(
        HydratedTable(
            kind="intro",
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            fragment=fragment,
            table_ordinal=table.ordinal,
            table_anchor=table_anchor,
            row_label=table.title,
            # intro 片没有答案数值槽（ADR-0029 §2）
            numeric_cells=(),
            period_headers=_period_headers(header_cells),
            unit=table.unit,
            scale=table.scale,
            currency=table.currency,
            source_row_pages=(),
            source_row_bboxes=(),
            source_row_origin=None,
            pre_rerank_rank=ranked.pre_rerank_rank,
            final_rank=ranked.final_rank,
            rrf_score=ranked.rrf_score,
            rerank_score=ranked.rerank_score,
            scoring_source=ranked.scoring_source,
            channel_ranks=dict(ranked.channel_ranks),
            channel_scores=dict(ranked.channel_scores),
        )
    )


def hydrate_table_chunk(
    chunk: LoadedChunk,
    ranked: RankedItem,
    snapshot: HydrationSnapshot,
    context: HydrationContext,
) -> HydrationResult[HydratedTable]:
    """table 片（row/intro）回原文：行标签、期间列头、数值格定位符。"""
    if chunk.doc_id not in context.allowed_doc_ids:
        return _fail(
            HydrationFailure.SCOPE_VIOLATION,
            f"chunk {chunk.chunk_id} 属于文档 {chunk.doc_id}，不在允许范围",
        )
    document = snapshot.documents.get(chunk.doc_id)
    if document is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"documents 行缺失：{chunk.doc_id}")
    if (failure := snapshot.original_failures.get(document.doc_id)) is not None:
        return _fail(failure, f"原件校验失败 {failure.value}，文档 {document.doc_id}")
    if chunk.table_id is None:
        return _fail(HydrationFailure.LOCATOR_MISSING, "表格片缺 table_id，无法定位源表")
    table = snapshot.tables.get(chunk.table_id)
    if table is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"tables 行缺失：{chunk.table_id}")
    if table.doc_id != chunk.doc_id:
        return _fail(
            HydrationFailure.SCOPE_VIOLATION,
            f"chunk 与 table 分属不同文档（chunk doc={chunk.doc_id}, table doc={table.doc_id}）",
        )
    table_anchor = snapshot.table_anchors.get((chunk.doc_id, table.ordinal))
    if chunk.chunk_type == "row":
        return _hydrate_table_row(chunk, ranked, document, table, table_anchor, snapshot, context)
    if chunk.chunk_type == "intro":
        return _hydrate_table_intro(chunk, ranked, document, table, table_anchor, snapshot, context)
    return _fail(
        HydrationFailure.LOCATOR_MISSING,
        f"表格片类型 {chunk.chunk_type!r} 不在 row/intro（text 片走 narrative 路径）",
    )


def hydrate_fact(
    fact: ScopedFactView, snapshot: HydrationSnapshot, context: HydrationContext
) -> HydrationResult[HydratedFact]:
    """committed fact 回原文：source_cell → table_cells 坐标 + hash 复核。

    复核顺序有意为之：**先范围、再 hash、后定位**。范围与 hash 是硬门
    （F-01），定位失败只是这条 fact 不可交付，不影响其他 fact。
    """
    if fact.doc_id not in context.allowed_doc_ids:
        return _fail(
            HydrationFailure.SCOPE_VIOLATION,
            f"fact {fact.fact_id} 的来源文档 {fact.doc_id} 不在允许范围",
        )
    document = snapshot.documents.get(fact.doc_id)
    if document is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"documents 行缺失：{fact.doc_id}")
    if document.file_hash != fact.file_hash:
        return _fail(
            HydrationFailure.HASH_MISMATCH,
            f"文档 hash 不符：探针读到 {fact.file_hash[:12]}…，现值 "
            f"{document.file_hash[:12]}…（文档在请求内被替换？）",
        )
    if fact.source_version is not None and document.version != fact.source_version:
        return _fail(
            HydrationFailure.HASH_MISMATCH,
            f"文档修订版本不符：探针 {fact.source_version}，现值 {document.version}",
        )
    if (failure := snapshot.original_failures.get(document.doc_id)) is not None:
        return _fail(failure, f"原件校验失败 {failure.value}，文档 {document.doc_id}")
    source = fact.fact.source
    if source.cell_id is None:
        return _fail(
            HydrationFailure.LOCATOR_MISSING,
            f"fact {fact.fact_id} 无 source_cell_id（未回填的旧行无法定位回原文）",
        )
    cell = snapshot.cell_by_id(source.cell_id)
    if cell is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"源格 {source.cell_id} 已不存在")
    table = snapshot.tables.get(cell.table_id)
    if table is None:
        return _fail(HydrationFailure.SOURCE_DELETED, f"源格所属表 {cell.table_id} 已不存在")
    if table.doc_id != fact.doc_id:
        return _fail(
            HydrationFailure.SCOPE_VIOLATION,
            f"fact {fact.fact_id} 的来源格属于文档 {table.doc_id}，与事实文档 {fact.doc_id} 不一致",
        )
    if cell.row_idx != source.row or cell.col_idx != source.col:
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"源格坐标不一致：cell=({cell.row_idx},{cell.col_idx}) vs "
            f"fact=({source.row},{source.col})——引文将与事实不是同一格",
        )
    if cell.row_idx in table.extraction_metadata.get("clipped_label_rows", ()):
        return _fail(HydrationFailure.CLIPPED_ROW_LABEL, "事实源格所在行的 PDF 标签左侧被截断")
    if table.ordinal != source.table_ordinal:
        return _fail(
            HydrationFailure.QUOTE_MISMATCH,
            f"源表序号不一致：table={table.ordinal} vs fact={source.table_ordinal}",
        )
    locator = _cell_locator(cell, table)
    if _crosses_pdf_statement_boundary(snapshot, table, locator):
        return _fail(HydrationFailure.STATEMENT_BOUNDARY, "原件报表标题与事实源格的口径不符")
    quote = (cell.raw_text or cell.norm_text or "").strip()
    if not quote:
        return _fail(HydrationFailure.QUOTE_MISMATCH, f"源格 {cell.cell_id} 无原文可引")
    comparison_context: tuple[SourceFragment, ...] = ()
    if fact.metric_code in ANNUAL_COMPARISON_BASE:
        numeric = NumericCell(
            cell_id=cell.cell_id,
            row_idx=cell.row_idx,
            col_idx=cell.col_idx,
            value=fact.value,
            raw_text=quote,
            header_path=cell.header_path,
            locator=locator,
        )
        native = snapshot.original_pages.get((document.doc_id, locator.page_no or 0), ())
        bbox = _native_numeric_bbox(numeric, native, allow_contained=True)
        proof = _a_share_amount_proof(
            snapshot, document, context, table, snapshot.header_cells(table.table_id), (numeric,)
        )
        if (
            bbox is None
            or parse_number(quote) != fact.value
            or cell.value_num != fact.value
            or proof is None
            or proof[1] != fact.scale
            or fact.currency != "CNY"
        ):
            return _fail(HydrationFailure.QUOTE_MISMATCH, "年度同比原格缺可核对的人民币金额")
        locator = replace(locator, bbox=list(bbox))
        comparison_context = proof[2]
    fragment = _fragment(
        document,
        context,
        quote=quote,
        locators=(locator,),
    )
    row_cells = snapshot.row_cells(table.table_id, cell.row_idx)
    label = next((one.norm_text for one in row_cells if (one.norm_text or "").strip()), None)
    inline = table.extraction_metadata.get("inline_source_evidence", {})
    concept = (
        _inline_cell_concept(inline, cell.row_idx, cell.col_idx)
        if inline.get("source_sha256") == document.file_hash
        else None
    )
    context_cells = [
        other
        for other in row_cells + snapshot.header_cells(table.table_id)
        if other.cell_id != cell.cell_id
    ]
    heading_fragments: tuple[SourceFragment, ...] = ()
    if (preceding := _preceding_statement_page(table)) is not None:
        native = snapshot.original_pages.get((document.doc_id, preceding), ())
        anchor = max(
            (
                region
                for region in native
                if region.kind == "line"
                and chinese_scoped_statement_title(region.quote) == table.title
            ),
            key=lambda region: region.bbox[1],
            default=None,
        )
        if anchor is not None:
            declarations = (
                region
                for region in native
                if region.kind == "line"
                and region.bbox[1] >= anchor.bbox[3]
                and chinese_amount_declaration(region.quote) is not None
            )
            heading_fragments = tuple(
                _fragment(
                    document,
                    context,
                    quote=region.quote,
                    locators=(SourceLocator(page_no=preceding, bbox=list(region.bbox)),),
                )
                for region in (anchor, *declarations)
            )
    return _ok(
        HydratedFact(
            fact=fact,
            fragment=fragment,
            source_row_label=label,
            inline_concept=concept,
            context_fragments=comparison_context
            + heading_fragments
            + _cell_context_fragments(context_cells, document, table, context)
            + _original_context_fragments(
                snapshot,
                document,
                context,
                fragment.locators + tuple(_cell_locator(c, table) for c in context_cells),
            ),
        )
    )


def _as_uuid(value: object) -> uuid.UUID | None:
    return value if isinstance(value, uuid.UUID) else None


def _drop_for(key: uuid.UUID, source_type: str, result: HydrationResult[Any]) -> HydrationDrop:
    """失败结果 → drop 记录。item 与 failure 同时缺失 = 内部构造错误，
    显式炸掉而不是吞掉（红线：静默失效）。"""
    if result.failure is None:
        raise ValueError(f"hydration 结果既无 item 也无 failure（key={key}）：内部构造错误")
    return HydrationDrop(
        key=str(key),
        source_type=source_type,
        failure=result.failure,
        detail=result.detail,
    )


def hydrate_ranking_chain(
    snapshot: HydrationSnapshot,
    chain: RankingChain,
    context: HydrationContext,
    *,
    deliver_n: int = DELIVER_TOP_N,
) -> RankingHydration:
    """排名链 hydration：逐条回原文，沿同次 Top-10 排名补足交付。

    对**全部** `chain.effective_top` 条目（≤10：rerank 同次 Top-10，或
    降级时的原 RRF 前十——F-02 降级链不回退就丢证据）做 hydration 并
    记录每条成败——评测要看到完整 Top-10 的水合状态，不能只存成功的。
    交付取水合有效的前 `deliver_n` 条；失败条目剔除并沿原排名向后补足，
    保持原始名次；补不足不填充（§十）。
    """
    if deliver_n < 1:
        raise ValueError("deliver_n 必须为正整数")
    items: list[HydratedNarrative | HydratedTable] = []
    dropped: list[HydrationDrop] = []
    disclosure_context: HydratedNarrative | HydratedTable | None = None
    delivered_set = set(chain.delivered_ids)
    effective = chain.effective_top
    for ranked in effective:
        chunk_id = _as_uuid(ranked.chunk_id)
        chunk = snapshot.chunks.get(chunk_id) if chunk_id is not None else None
        if chunk is None:
            dropped.append(
                HydrationDrop(
                    key=str(ranked.chunk_id),
                    source_type="unknown",
                    failure=HydrationFailure.SOURCE_DELETED,
                    detail="chunks 行缺失（切片已删或快照未装载该候选）",
                )
            )
            continue
        if chunk.chunk_type == "text":
            result: HydrationResult[Any] = hydrate_narrative_chunk(chunk, ranked, snapshot, context)
            source_type = "narrative"
        else:
            result = hydrate_table_chunk(chunk, ranked, snapshot, context)
            source_type = "table"
        item = result.item
        if item is None:
            dropped.append(_drop_for(chunk.chunk_id, source_type, result))
            continue
        if item.chunk_id == chain.disclosure_context_id:
            disclosure_context = item
            continue
        if len(items) < deliver_n:
            items.append(item)
    if disclosure_context is not None:
        items = [*items[: deliver_n - 1], disclosure_context]
    refilled = any(item.chunk_id not in delivered_set for item in items)
    return RankingHydration(
        items=tuple(items),
        dropped=tuple(dropped),
        requested=len(effective),
        refilled=refilled,
        context_warnings=snapshot.context_warnings,
    )


def hydrate_structured_facts(
    snapshot: HydrationSnapshot,
    facts: Sequence[ScopedFactView],
    context: HydrationContext,
) -> StructuredHydration:
    """Facts / Calc 全部输入的 hydration（逐条独立成败，不静默）。"""
    items: list[HydratedFact] = []
    dropped: list[HydrationDrop] = []
    for fact in facts:
        result = hydrate_fact(fact, snapshot, context)
        item = result.item
        if item is None:
            dropped.append(_drop_for(fact.fact_id, "fact", result))
            continue
        items.append(item)
    return StructuredHydration(
        items=tuple(items),
        dropped=tuple(dropped),
        requested=len(facts),
        context_warnings=snapshot.context_warnings,
    )


# ---------------------------------------------------------------------------
# 批量装载（DB 层）：每类来源一轮查询
# ---------------------------------------------------------------------------


def _loaded_chunk(row: Any) -> LoadedChunk:
    return LoadedChunk(
        chunk_id=row.chunk_id,
        doc_id=row.doc_id,
        table_id=row.table_id,
        chunk_type=str(row.chunk_type),
        text=row.text,
        row_idx=row.row_idx,
        min_block_order=row.min_block_order,
        max_block_order=row.max_block_order,
    )


async def load_hydration_snapshot(
    session: AsyncSession,
    *,
    chunk_ids: Collection[uuid.UUID],
    fact_cell_ids: Collection[uuid.UUID] = (),
    doc_ids: Collection[uuid.UUID] = (),
    include_fiscal_notes: bool = False,
    include_source_entity: bool = False,
) -> HydrationSnapshot:
    """一次请求的 hydration 批量装载（chunks/cells/tables/blocks/documents）。

    `chunk_ids` 要覆盖**全部**待 hydration 的排名链候选——传
    `chain.effective_top` 的全部 `chunk_id` 最省心（补足来源也在里面）；
    `fact_cell_ids` 是 Facts/Calc 输入的 `source_cell_id`；`doc_ids` 是
    允许文档集（块查询按它圈定范围，避免把范围外文档的块也装进来）。

    装载顺序（F-01）：chunks → **cells** → tables → documents → blocks。
    cells 必须先于 tables：`fact_cell_ids` 的所属 `table_id` 只有装完
    源格才知道——只从 chunk 推 `table_ids` 时，纯事实/计算请求
    （`chunk_ids=()`）会一张表都装不到，`hydrate_fact` 把合法来源误判成
    `source_deleted`。

    装载失败不在这里兜底成空快照：DB 错误应该让调用方看到异常
    （静默返回"没有源"会把故障伪装成证据缺失）。
    """
    chunk_rows: list[LoadedChunk] = []
    if chunk_ids:
        result = await session.execute(
            select(
                Chunk.chunk_id,
                Chunk.doc_id,
                Chunk.table_id,
                Chunk.chunk_type,
                Chunk.text,
                Chunk.row_idx,
                Chunk.min_block_order,
                Chunk.max_block_order,
            ).where(Chunk.chunk_id.in_(list(chunk_ids)))
        )
        chunk_rows = [_loaded_chunk(row) for row in result.all()]

    # cells：row 片要该 table+row_idx 的全部格（行内 row_idx 会跨表碰撞，
    # SQL 按 (table_id, row_idx) 精确配对，不取两个集合的笛卡尔积）；intro 片
    # 要表头格；facts 要 source_cell_id 的原格、同行格及表头格。
    # 事实所属表/行在同一轮 SQL 中解析，纯事实请求也交付上下文。
    row_pairs = {
        (chunk.table_id, chunk.row_idx)
        for chunk in chunk_rows
        if chunk.chunk_type == "row" and chunk.table_id is not None and chunk.row_idx is not None
    }
    header_table_ids = {
        chunk.table_id
        for chunk in chunk_rows
        if chunk.chunk_type in ("intro", "row") and chunk.table_id is not None
    }
    fact_cells = set(fact_cell_ids)
    clauses: list[ColumnElement[bool]] = []
    if row_pairs:
        clauses.append(tuple_(TableCell.table_id, TableCell.row_idx).in_(list(row_pairs)))
    if header_table_ids:
        clauses.append(
            and_(
                TableCell.table_id.in_(list(header_table_ids)),
                TableCell.is_header.is_(True),
            )
        )
    cells: list[LoadedCell] = []
    if clauses or fact_cells:
        columns = select(
            TableCell.cell_id,
            TableCell.table_id,
            TableCell.row_idx,
            TableCell.col_idx,
            TableCell.raw_text,
            TableCell.norm_text,
            TableCell.value_num,
            TableCell.header_path,
            TableCell.bbox,
            TableCell.page_no,
            TableCell.is_header,
        )
        if fact_cells:
            # Resolve source cells by primary key before expanding each source table.
            # Keep this separate from chunk predicates so a hashed OR subplan cannot
            # turn a single Fact lookup into a scan of every stored cell.
            source_rows = (
                select(TableCell.table_id, TableCell.row_idx)
                .where(TableCell.cell_id.in_(list(fact_cells)))
                .cte("fact_source_rows")
            )
            fact_related = select(TableCell.cell_id).join(
                source_rows,
                and_(
                    TableCell.table_id == source_rows.c.table_id,
                    or_(TableCell.row_idx == source_rows.c.row_idx, TableCell.is_header.is_(True)),
                ),
            )
            ids = (
                select(TableCell.cell_id).where(or_(*clauses)).union(fact_related)
                if clauses
                else fact_related
            )
            cell_query = columns.where(TableCell.cell_id.in_(ids))
        else:
            cell_query = columns.where(or_(*clauses))
        cell_rows = (await session.execute(cell_query)).all()
        fact_row_pairs = {
            (row.table_id, row.row_idx) for row in cell_rows if row.cell_id in fact_cells
        }
        header_table_ids |= {table_id for table_id, _ in fact_row_pairs}
        cells = [
            LoadedCell(
                cell_id=row.cell_id,
                table_id=row.table_id,
                row_idx=row.row_idx,
                col_idx=row.col_idx,
                raw_text=row.raw_text,
                norm_text=row.norm_text,
                value_num=row.value_num,
                header_path=tuple(row.header_path or ()),
                bbox=row.bbox,
                page_no=row.page_no,
                is_header=bool(row.is_header),
            )
            for row in cell_rows
            if (
                row.cell_id in fact_cells
                or (row.table_id, row.row_idx) in row_pairs | fact_row_pairs
                or (row.is_header and row.table_id in header_table_ids)
            )
        ]

    # tables：chunk 直属的表 ∪ fact 源格所属表（F-01：纯事实/计算请求没有
    # chunk，所属表只能从源格回推）。facts 的表同时决定 TABLE 块查询范围，
    # HTML 表的源锚点随该轮一起装上。
    table_ids = {chunk.table_id for chunk in chunk_rows if chunk.table_id is not None}
    table_ids |= {cell.table_id for cell in cells if cell.cell_id in fact_cells}
    tables: dict[uuid.UUID, LoadedTable] = {}
    if table_ids:
        table_rows = (
            await session.execute(
                select(
                    Table.table_id,
                    Table.doc_id,
                    Table.ordinal,
                    Table.title,
                    Table.statement_kind,
                    Table.extract_quality,
                    Table.unit,
                    Table.scale,
                    Table.currency,
                    Table.page_no,
                    Table.source_pages,
                ).where(Table.table_id.in_(list(table_ids)))
            )
        ).all()
        tables = {
            row.table_id: LoadedTable(
                table_id=row.table_id,
                doc_id=row.doc_id,
                ordinal=row.ordinal,
                title=row.title,
                statement_kind=row.statement_kind,
                extraction_metadata=row.extract_quality or {},
                unit=row.unit,
                scale=row.scale,
                currency=row.currency,
                page_no=row.page_no,
                source_pages=row.source_pages,
            )
            for row in table_rows
        }

    docs: set[uuid.UUID] = set(doc_ids)
    docs.update(chunk.doc_id for chunk in chunk_rows)
    documents: dict[uuid.UUID, LoadedDocument] = {}
    if docs:
        doc_rows = (
            await session.execute(
                select(Document.doc_id, Document.file_hash, Document.version).where(
                    Document.doc_id.in_(list(docs))
                )
            )
        ).all()
        documents = {
            row.doc_id: LoadedDocument(
                doc_id=row.doc_id, file_hash=row.file_hash, version=row.version
            )
            for row in doc_rows
        }

    if include_source_entity and documents:
        # Same provenance contract as the A-share profile: issuer attested for
        # this immutable PDF, not copied from the question or a comparable Fact.
        bindings = (
            await session.execute(
                select(FactProductionJob.doc_id, FactProductionJob.entity_id)
                .join(Document, Document.doc_id == FactProductionJob.doc_id)
                .where(
                    FactProductionJob.doc_id.in_(doc_ids),
                    FactProductionJob.source_file_sha256 == Document.file_hash,
                    FactProductionJob.status == "succeeded",
                    FactProductionJob.entity_id.is_not(None),
                )
                .distinct()
            )
        ).all()
        for doc_id, document in documents.items():
            entities = {entity for doc, entity in bindings if doc == doc_id}
            if len(entities) == 1:
                documents[doc_id] = replace(document, entity_id=entities.pop())

    # blocks：narrative 片按块跨度查（每 doc 一个跨度子句）；HTML 表的
    # TABLE 块给 table_anchor（source_table_ordinal → 源锚点）。
    spans: dict[uuid.UUID, tuple[int, int]] = {}
    for chunk in chunk_rows:
        if (
            chunk.chunk_type == "text"
            and chunk.min_block_order is not None
            and chunk.max_block_order is not None
        ):
            low, high = spans.get(chunk.doc_id, (chunk.min_block_order, chunk.max_block_order))
            spans[chunk.doc_id] = (
                min(low, chunk.min_block_order),
                max(high, chunk.max_block_order),
            )
    block_clauses = [
        and_(Block.doc_id == doc_id, Block.order_index >= low, Block.order_index <= high)
        for doc_id, (low, high) in spans.items()
    ]
    # TABLE 块锚点只服务 chunk 侧 table 片（row/intro 的 table_anchor）；
    # fact 源格所属表（F-01 补装）不消费锚点，收窄查询范围——纯事实/
    # 计算请求因此不必读 blocks 表。
    anchor_table_ids = {chunk.table_id for chunk in chunk_rows if chunk.table_id is not None}
    anchor_tables = [table for table_id, table in tables.items() if table_id in anchor_table_ids]
    table_doc_ids = {table.doc_id for table in anchor_tables}
    table_ordinals = {table.ordinal for table in anchor_tables}
    if table_doc_ids and table_ordinals:
        block_clauses.append(
            and_(
                Block.doc_id.in_(list(table_doc_ids)),
                Block.block_type == "table",
                Block.source_table_ordinal.in_(list(table_ordinals)),
            )
        )
    blocks: list[LoadedBlock] = []
    table_anchors: dict[tuple[uuid.UUID, int], str] = {}
    if block_clauses:
        block_rows = (
            await session.execute(
                select(
                    Block.doc_id,
                    Block.order_index,
                    Block.block_type,
                    Block.text,
                    Block.page_no,
                    Block.bbox,
                    Block.source_anchor,
                    Block.source_table_ordinal,
                ).where(or_(*block_clauses))
            )
        ).all()
        for row in block_rows:
            blocks.append(
                LoadedBlock(
                    doc_id=row.doc_id,
                    order_index=row.order_index,
                    block_type=str(row.block_type),
                    text=row.text,
                    page_no=row.page_no,
                    bbox=row.bbox,
                    source_anchor=row.source_anchor,
                )
            )
            ordinal = row.source_table_ordinal
            anchor = row.source_anchor
            if ordinal is not None and anchor:
                table_anchors[(row.doc_id, ordinal)] = anchor
    fiscal_note_pages: dict[uuid.UUID, tuple[int, ...]] = {}
    if include_fiscal_notes:
        page_tables = {cell.table_id for cell in cells if cell.page_no}
        statement_docs = {
            t.doc_id
            for t in anchor_tables
            if t.doc_id in doc_ids and t.statement_kind and t.table_id in page_tables
        }
        for doc_id in sorted(statement_docs):
            pages = tuple(
                await session.scalars(
                    select(Block.page_no)
                    .where(
                        Block.doc_id == doc_id,
                        Block.page_no.is_not(None),
                        Block.text.op("~*")(_FISCAL_WEEK_MENTION),
                    )
                    .distinct()
                    .order_by(Block.page_no)
                    .limit(_FISCAL_NOTE_PAGE_LIMIT + 1)
                )
            )
            if len(pages) <= _FISCAL_NOTE_PAGE_LIMIT:
                fiscal_note_pages[doc_id] = tuple(page for page in pages if page is not None)
    return HydrationSnapshot(
        chunks={chunk.chunk_id: chunk for chunk in chunk_rows},
        blocks=tuple(blocks),
        cells=tuple(cells),
        tables=tables,
        documents=documents,
        table_anchors=table_anchors,
        fiscal_note_pages=fiscal_note_pages,
    )


__all__ = [
    "HYDRATION_FAILED_REASON",
    "LOCATOR_VERSION",
    "QUOTE_NORMALIZATION_VERSION",
    "HydratedFact",
    "HydratedNarrative",
    "HydratedTable",
    "HydrationContext",
    "HydrationDrop",
    "HydrationFailure",
    "HydrationResult",
    "HydrationSnapshot",
    "LoadedBlock",
    "LoadedCell",
    "LoadedChunk",
    "LoadedDocument",
    "LoadedTable",
    "NumericCell",
    "RankingHydration",
    "SourceFragment",
    "SourceLocator",
    "StructuredHydration",
    "hydrate_fact",
    "hydrate_narrative_chunk",
    "hydrate_ranking_chain",
    "hydrate_structured_facts",
    "hydrate_table_chunk",
    "load_hydration_snapshot",
    "normalize_quote",
    "quote_hash",
]
