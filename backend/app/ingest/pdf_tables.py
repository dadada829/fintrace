"""PDF 回退路径的表格抽取（ADR-0014 的 best-effort 路径）。

**精度预期要低**：这条路径在真实年报上的实测表现是三大表命中 0/5，
且 `strategy="lines"` 会把行背景色斑马纹当列分隔线（Apple 资产负债表被切成
34 列）。它存在的理由是"结构化源不可得时别无选择"（如 A 股 PDF 年报），
不是"和主路径等价"。

因此本模块的两个设计原则：
1. **必须把实际使用的策略记进 `TableData.extractor`**，让下游能按来源区分质量；
2. **必须让质量闸门照常运行**（`find_tables` 的失败是静默的，
   没有闸门的话 34 列碎表会被当成好数据落库）。

pymupdf 是可选导入：没装时本模块给出明确错误，而不是让整个 app 起不来
（P1 只把 pymupdf 用于摄取路径，不装也应能跑测试与健康检查）。
"""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from collections.abc import Callable
from itertools import pairwise
from statistics import median
from typing import Any

from app.ingest.html_authority import section_authority
from app.ingest.layout import pdf_page_blocks
from app.ingest.models import (
    BBox,
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.normalize import (
    CN_ACCOUNTING_YEAR,
    CN_ANNUAL_REPORT_PERIOD,
    detect_explicit_currency,
    detect_report_currencies,
    normalize_text,
    parse_number,
)
from app.ingest.ocr import is_scan_page, recognize_page
from app.ingest.pdf_context import (
    CurrencyNote,
    paired_pdf_currencies,
    pdf_currency_notes,
    pdf_unit_glossary,
    wrapped_pdf_presentations,
)
from app.ingest.pdf_income_currency import IncomeCurrency
from app.observability.logging import get_logger

_logger = get_logger("fintrace.ingest")

# 页级文本抽取上限：整份 PDF 的文本用于检索，但单页超长时截断，
# 避免异常 PDF 把内存吃光（实测最大样本 643 页）。
MAX_PAGE_TEXT = 200_000


def _import_pymupdf() -> Any:
    """延迟且可失败地导入 pymupdf。

    延迟导入的原因与 `app/cache/redis.py` 一致：让"可选依赖"真的可选 ——
    没装 pymupdf 时健康检查、配置、错误码等模块仍能导入与测试。
    """
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover - 取决于环境是否安装
        raise RuntimeError(
            "未安装 pymupdf，无法解析 PDF。请执行 pip install pymupdf（见 ADR-0008）"
        ) from exc
    return pymupdf


def _table_from_pymupdf(
    table: object, page_no: int, ordinal: int, extractor: Extractor
) -> TableData:
    """把 pymupdf 的 Table 转成我们的 `TableData`。

    实测确认的对应关系：`table.extract()` 与 `table.rows[i].cells` **逐格一一对应**
    （同一张表两者行列数一致，例如都是 66×34）。所以可以 zip 出"文本 + bbox"。

    这里有一个**关键推断**：`row.cells[j]` 为 `None` 表示该位置不是独立单元格
    （被相邻格合并覆盖），而 `extract()` 在该位置给的是空串。用 bbox 的
    `None` 来判定 `covered` 比用文本可靠得多 —— 空串无法区分"合并覆盖"与
    "源表确实为空"（ADR-0012 要求两者语义不同）。

    spans 是**几何推断**（本路径特有的近似）：同一行内，若位置 j 的 bbox 为
    None 且 j-1 是锚点，则把 j 并进 j-1 的 `col_span`。这只还原列合并，
    **不还原行合并** —— 行合并需要跨行几何分析，对一条 best-effort 路径不值当。
    因此本路径产出的 spans 不完整，落库后不要把"没有 row_span"读成"没有合并"。
    """
    raw_rows = table.extract()  # type: ignore[attr-defined]
    bbox_rows = [list(row.cells) for row in getattr(table, "rows", []) or []]

    grid: list[list[str | None]] = []
    spans: dict[tuple[int, int], tuple[int, int]] = {}
    bboxes: dict[tuple[int, int], BBox] = {}
    raw_overrides: dict[tuple[int, int], str] = {}

    for row_idx, raw_row in enumerate(raw_rows):
        bbox_row = bbox_rows[row_idx] if row_idx < len(bbox_rows) else []
        row: list[str | None] = []
        anchor_col: int | None = None
        for col_idx in range(len(raw_row)):
            cell_bbox = bbox_row[col_idx] if col_idx < len(bbox_row) else None
            if cell_bbox is None:
                # 被合并覆盖：文本置 None（covered），并把 col_span 累加到锚点
                row.append(None)
                if anchor_col is not None:
                    row_span, col_span = spans[(row_idx, anchor_col)]
                    spans[(row_idx, anchor_col)] = (row_span, col_span + 1)
            else:
                raw_cell = str(raw_row[col_idx] or "").replace("\x00", "\ufffd")
                text = normalize_text(raw_cell)
                row.append(text)
                if raw_cell != text:
                    # 原文与归一化文本不同：记下原文（落库 raw_text 用，ADR-0012 要求保真）
                    raw_overrides[(row_idx, col_idx)] = raw_cell
                anchor_col = col_idx
                spans[(row_idx, col_idx)] = (1, 1)
                try:
                    bboxes[(row_idx, col_idx)] = BBox(*[float(v) for v in cell_bbox])
                except (TypeError, ValueError) as exc:
                    # 不静默吞掉：单元格坐标是引用高亮的落点，缺了要能查到是哪一格
                    _logger.debug(
                        "pdf_cell_bbox_unusable",
                        extra={
                            "page_no": page_no,
                            "row": row_idx,
                            "col": col_idx,
                            "error": str(exc),
                        },
                    )
        grid.append(row)

    # col_span == 1 的条目没有信息量（默认值就是 1），去掉以保持稀疏
    spans = {key: value for key, value in spans.items() if value != (1, 1)}

    row_pages = [[page_no] for _ in grid]
    row_bboxes: list[list[BBox | None]] = []
    for row_idx, row in enumerate(grid):
        row_bbox = [bboxes.get((row_idx, col_idx)) for col_idx in range(len(row))]
        # Retain cell-level bboxes so callers can highlight the precise source area.
        row_bboxes.append(row_bbox)

    return TableData(
        grid=grid,
        spans=spans,
        cell_bboxes=bboxes,
        raw_overrides=raw_overrides,
        page_no=page_no,
        pages=[page_no],
        row_pages=row_pages,
        row_bboxes=row_bboxes,
        ordinal=ordinal,
        extractor=extractor,
        table_bbox=BBox(*[float(v) for v in getattr(table, "bbox", [])])
        if getattr(table, "bbox", None)
        else None,
    )


def extract_pages(
    data: bytes,
    *,
    filename: str | None = None,
    page_numbers: set[int] | None = None,
    ocr_enabled: bool = False,
    on_page: Callable[[int, int], None] | None = None,
) -> ParseResult:
    """解析 PDF：逐页抽文本 + 表格。

    先保留线框与文本对齐视图；线框质量不足时补充忽略填充矩形的
    `lines_strict` 视图。所有视图都会经过质量闸门。
    """
    pymupdf = _import_pymupdf()
    result = ParseResult(source_kind=SourceKind.NATIVE_PDF, extractor=Extractor.PDF_LINES)
    report_currencies: set[str] = set()
    glossary_cny: set[bool] = set()
    currency_notes: list[CurrencyNote] = []
    income = IncomeCurrency()
    report_periods: dict[str, dict[str, str | int]] = {}
    accounting_years: dict[tuple[int, ...], dict[str, str | int]] = {}
    current_authority = "unknown"
    pending_balance_heading = None
    pending_cash_flow_heading = None

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        # 序号是**文档级**的（跨页连续），与 HTML 路径一致 —— `TableData.ordinal`
        # 的契约就是"该表在源文档中的序号"，按页重置会让"第 3 张表"在整份文档里
        # 指向多个位置。
        ordinal = 0
        for page_index in range(doc.page_count):
            page = doc[page_index]
            previous_balance_heading, pending_balance_heading = pending_balance_heading, None
            previous_cash_flow_heading, pending_cash_flow_heading = pending_cash_flow_heading, None
            # Selected-page probes still need unambiguous report currency context
            # from the front matter. Only plain text is read on skipped pages.
            raw_text = page.get_text()
            report_currencies.update(detect_report_currencies(raw_text))
            report_currencies.update(c for c, _, _ in wrapped_pdf_presentations(page, raw_text))
            income.observe(page, raw_text)
            currency_notes.extend(pdf_currency_notes(page, raw_text))
            if page_index < 10:
                if "万元" in raw_text and "指" in raw_text:
                    glossary_cny.update(cny for _, _, cny in pdf_unit_glossary(page))
                for match in CN_ANNUAL_REPORT_PERIOD.finditer(raw_text):
                    year = match["year"]
                    report_periods[year] = {
                        "report_period_start": f"{year}-01-01",
                        "report_period_end": f"{year}-12-31",
                        "report_period_text": match[0],
                        "report_period_page": page_index + 1,
                    }
            for match in CN_ACCOUNTING_YEAR.finditer(raw_text):
                bounds = tuple(map(int, match.groups()))
                accounting_years.setdefault(
                    bounds,
                    {
                        "accounting_year_text": match[0].strip(),
                        "accounting_year_page": page_index + 1,
                    },
                )
            if page_numbers is not None and page_index + 1 not in page_numbers:
                for text in raw_text.splitlines():
                    if (authority := section_authority(text)) is not None:
                        current_authority = authority
                continue
            page_no = page_index + 1
            if "\x00" in raw_text:
                result.warnings.append(
                    f"PDF 第 {page_no} 页含 {raw_text.count(chr(0))} 个空字符，已用 U+FFFD 标记"
                )
                raw_text = raw_text.replace("\x00", "\ufffd")
            if ocr_enabled and is_scan_page(page, raw_text):
                recognized = recognize_page(page, page_no=page_no, start_order=len(result.blocks))
                if recognized.blocks:
                    result.pages.append(
                        PageData(
                            page_no=page_no,
                            width=float(page.rect.width),
                            height=float(page.rect.height),
                            text="\n".join(block.text for block in recognized.blocks)[
                                :MAX_PAGE_TEXT
                            ],
                            text_layer_ok=False,
                            blocks=recognized.blocks,
                        )
                    )
                    result.blocks.extend(recognized.blocks)
                    result.source_kind = SourceKind.SCANNED_PDF
                    result.extractor = Extractor.RAPIDOCR
                    result.warnings.append(
                        f"扫描页 {page_no} 使用 RapidOCR；保留识别文本与坐标，表格结构未重建；"
                        f"拒收低置信文本 {recognized.rejected_lines} 行"
                    )
                    if on_page is not None:
                        on_page(len(result.pages), doc.page_count)
                    continue
                result.warnings.append(
                    f"无文本图像页 {page_no} OCR 无输出，保留原页和图像；未生成可检索文本"
                )
            # get_text 是本路径最贵的操作；"text" 与 "dict" 两种模式各调一次
            # （dict 提供版式块：blocks 层的输入），已是可接受的成本
            page_dict = page.get_text("dict")
            page_data = PageData(
                page_no=page_no,
                width=float(page.rect.width),
                height=float(page.rect.height),
                text=normalize_text(raw_text)[:MAX_PAGE_TEXT],
                text_layer_ok=bool(raw_text.strip()),
            )
            tables, table_bboxes = _extract_page_tables(page, page_no, start_ordinal=ordinal)
            from app.ingest.pdf_context import (
                annotate_pdf_authority,
                annotate_pdf_context,
                bind_cash_flow_header_stub,
                bind_detached_annual_header,
                bind_detached_balance_heading,
                bind_detached_cash_flow_heading,
                detached_balance_heading,
                detached_cash_flow_heading,
                needs_previous_annual_header,
                text_lines,
            )
            from app.ingest.pdf_numbers import (
                repair_pdf_numeric_cells,
                restore_split_cash_amount_column,
            )
            from app.ingest.pdf_quality import source_word_fragments

            words = page.get_text("words")
            native = _annual_statement_word_grid(page, page_no, ordinal + len(tables), words)
            if native is not None:
                tables.append(native)
                if native.table_bbox is not None:
                    table_bboxes.append(native.table_bbox)
            for table in tables:
                repair_pdf_numeric_cells(table, words)
                annotate_pdf_context(table, page_dict, words=words)
            for table in list(tables):
                restored = restore_split_cash_amount_column(table, words, ordinal + len(tables))
                if restored is not None:
                    restored.source_fragments = source_word_fragments(restored, words)
                    annotate_pdf_context(restored, page_dict, words=words)
                    tables.append(restored)
                    if restored.table_bbox is not None:
                        table_bboxes.append(restored.table_bbox)
            if previous_balance_heading is not None:
                bind_detached_balance_heading(tables, previous_balance_heading, page_data.height)
            if page_index and any(needs_previous_annual_header(t) for t in tables):
                previous = doc[page_index - 1]
                bind_detached_annual_header(
                    tables,
                    text_lines(previous.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)),
                    float(previous.rect.height),
                    text_lines(page_dict),
                    page_data.height,
                )
            if previous_cash_flow_heading is not None or "现金流量表" in raw_text:
                lines = text_lines(page_dict)
                if previous_cash_flow_heading is not None:
                    bind_detached_cash_flow_heading(
                        tables, previous_cash_flow_heading, lines, page_data.height
                    )
                for table in tables:
                    if table.title in {"合并现金流量表", "母公司现金流量表"}:
                        bind_cash_flow_header_stub(table, lines, page_data.height)
                pending_cash_flow_heading = detached_cash_flow_heading(lines, page_data.height)
            if any(title in raw_text for title in ("合并资产负债表", "母公司资产负债表")):
                pending_balance_heading = detached_balance_heading(
                    text_lines(page_dict), page_data.height
                )
            current_authority = annotate_pdf_authority(tables, page_dict, current_authority)
            page_data.tables.extend(tables)
            ordinal += len(tables)
            page_blocks = pdf_page_blocks(
                page_dict,
                table_bboxes,
                page_no=page_no,
                page_height=float(page.rect.height),
                table_ordinals=[table.ordinal for table in tables if table.table_bbox is not None],
                precise_table_text=True,
            )
            for block in page_blocks:
                block.order_index = len(result.blocks)
                result.blocks.append(block)
            page_data.blocks = page_blocks
            result.pages.append(page_data)
            if on_page is not None:
                on_page(len(result.pages), doc.page_count)

    annual_context = next(iter(report_periods.values())).copy() if len(report_periods) == 1 else {}
    if set(accounting_years) == {(1, 1, 12, 31)}:
        annual_context.update(accounting_years[(1, 1, 12, 31)])
    if annual_context:
        for table in result.tables:
            table.quality.extraction_parameters.update(annual_context)

    report_currencies.update(paired_pdf_currencies(currency_notes))
    if glossary_cny == {True}:
        report_currencies.add("CNY")
    conflicting_currency = (
        len(report_currencies) > 1 or "unknown" in report_currencies or False in glossary_cny
    )
    if report_currencies and not conflicting_currency:
        report_currency = next(iter(report_currencies))
        for table in result.tables:
            explicit = {
                currency
                for row in table.grid[:8]
                for cell in row
                if cell
                if (currency := detect_explicit_currency(cell)) is not None
            }
            if len(explicit) == 1:
                table.currency = next(iter(explicit))
            elif not explicit:
                # A local bare `$` is ambiguous in HKD reports. Honor an explicit
                # local hint first, then the report-wide declaration, unless the
                # table names another currency.
                table.currency = table.currency or report_currency
            else:
                # A single table-level currency cannot describe a multi-currency
                # header; leave it unknown instead of choosing one side.
                table.currency = None
        result.warnings.append(
            f"PDF 报告级币种声明明确为 {report_currency}；已用于无明确表内币种的表"
        )
    elif conflicting_currency:
        result.warnings.append("PDF 报告级币种声明冲突；未为缺币种表补充报告币种")
    elif (proof := income.resolve(currency_notes)) is not None:
        for table in result.tables:
            if (
                (
                    (table.page_no == proof.page and table.title == "合并利润表")
                    or (
                        proof.cash_sources
                        and table.title == "合并现金流量表"
                        and (table.preceding_statement_page or table.page_no)
                        == proof.cash_sources[0].page
                    )
                )
                and table.unit == "元"
                and table.scale == 1
                and table.currency is None
                and [table.period_labels[k] for k in sorted(table.period_labels)]
                == [f"{proof.year}年度", f"{proof.year - 1}年度"]
                and not table.context_error
                and not any(
                    detect_explicit_currency(cell) for row in table.grid for cell in row if cell
                )
            ):
                table.currency = "CNY"
                result.warnings.append(
                    f"{table.title}人民币币种由记账本位币和原件交叉核对，仅用于该表"
                )

    if not result.tables:
        result.warnings.append("PDF 中未抽取到任何表格（可能是扫描件或无表格文档）")
    return result


def _extract_page_tables(
    page: object, page_no: int, *, start_ordinal: int
) -> tuple[list[TableData], list[BBox]]:
    """在一页上保留线框、文本及必要的严格线框视图。

    两个策略的结果**都**保留（而不是"lines 有结果就丢弃 text"）：
    实测两者识别的表集合并不互相包含，丢弃任一方都会丢数据；
    质量闸门会按各自的质量指标区分对待，最后由 P2 的口径校验裁决。
    因此同一张逻辑表可能同时以 `pdf_lines` 与 `pdf_text` 两条记录存在，
    它们的 `ordinal` 也不同 —— 这是"保真优先"的代价，不是重复写入。

    返回 (表格, 表格区域 bbox)——bbox 供 blocks 层抑制落在表格区域内的
    文字块（它们的内容已在 table_cells）。
    """
    tables: list[TableData] = []
    table_bboxes: list[BBox] = []
    ordinal = start_ordinal
    from app.ingest.pdf_quality import source_word_fragments
    from app.ingest.quality import compute_quality

    words = page.get_text("words")  # type: ignore[attr-defined]
    strategies = [("lines", Extractor.PDF_LINES), ("text", Extractor.PDF_TEXT)]
    for strategy, extractor in strategies:
        try:
            finder = page.find_tables(strategy=strategy)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001 -- 隔离 PyMuPDF 单策略失败并继续保留另一策略结果
            # 不能静默跳过：某个策略整页失败 = 这一页的表格整片缺失。
            # "跑通了"与"跑对了"在日志上长得一样，正是 ADR-0014 的核心教训。
            _logger.warning(
                "pdf_find_tables_failed",
                extra={"page_no": page_no, "strategy": strategy, "error": str(exc)},
            )
            continue
        for raw_table in finder.tables:
            table = _table_from_pymupdf(raw_table, page_no, ordinal, extractor)
            table.source_fragments = source_word_fragments(table, words)
            if strategy == "lines_strict":
                table.quality.extraction_parameters = {"strategy": strategy}
            tables.append(table)
            bbox = getattr(raw_table, "bbox", None)
            if bbox is not None:
                table_bboxes.append(BBox(*[float(v) for v in bbox]))
            ordinal += 1
        if strategy == "lines" and any(compute_quality(table).needs_review for table in tables):
            # Filled rectangles can create false boundaries. Keep the original
            # view and its failures; the strict view must pass the same gates.
            strategies.append(("lines_strict", Extractor.PDF_LINES))
    if _needs_aligned_text_fallback(page, tables):
        try:
            finder = page.find_tables(strategy="text", min_words_vertical=5)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001 -- 与两个原策略一致，隔离第三方单策略失败
            _logger.warning(
                "pdf_find_tables_failed",
                extra={
                    "page_no": page_no,
                    "strategy": "text_min_words_vertical_5",
                    "error": str(exc),
                },
            )
        else:
            for raw_table in finder.tables:
                table = _table_from_pymupdf(raw_table, page_no, ordinal, Extractor.PDF_TEXT)
                table.source_fragments = source_word_fragments(table, words)
                table.quality.extraction_parameters = {"strategy": "text", "min_words_vertical": 5}
                tables.append(table)
                if table.table_bbox is not None:
                    table_bboxes.append(table.table_bbox)
                ordinal += 1
            _logger.info(
                "pdf_aligned_text_fallback",
                extra={"page_no": page_no, "tables": len(finder.tables)},
            )
    for original in list(tables):
        if original.extractor is not Extractor.PDF_TEXT:
            continue
        restored = _clipped_label_view(page, original, words, ordinal)
        if restored is not None:
            restored.source_fragments = source_word_fragments(restored, words)
            tables.append(restored)
            if restored.table_bbox is not None:
                table_bboxes.append(restored.table_bbox)
            ordinal += 1
    return tables, table_bboxes


def _annual_statement_word_grid(
    page: Any, page_no: int, ordinal: int, words: list[Any]
) -> TableData | None:
    """Retain a supplementary grid whose annual columns are bound by native year words."""
    from app.ingest.pdf_context import text_lines
    from app.ingest.statements import consolidated_statement_heading

    titles = []
    for title, box in text_lines(page.get_text("dict")):
        plain = re.sub(r"\s*\(in (?:thousands|millions|billions)\)\s*$", "", title, flags=re.I)
        if consolidated_statement_heading(plain) in {"income", "balance", "cash_flow"}:
            titles.append((plain, box))
    if len(titles) != 1:
        return None
    title, title_box = titles[0]
    lines: list[list[Any]] = []
    for word in sorted(words, key=lambda w: (w[1], w[0])):
        if word[1] < title_box.y1 - 2:
            continue
        if lines and abs(word[1] - lines[-1][0][1]) <= 1.5:
            lines[-1].append(word)
        else:
            lines.append([word])
    header_candidates = []
    for index, line in enumerate(lines):
        if line[0][1] > title_box.y1 + 90:
            break
        ordered = sorted(line, key=lambda w: w[0])
        dates = [w for w in ordered if re.fullmatch(r"(?:19|20)\d{2}", w[4])]
        if not 2 <= len(dates) <= 4 or dates != ordered[-len(dates) :]:
            continue
        prefix = " ".join(w[4] for w in ordered[: -len(dates)])
        if prefix and not re.fullmatch(
            r"(?:(?:years?\s+ended|as\s+of)\s+)?[A-Za-z]+\s+\d{1,2},?", prefix, re.I
        ):
            continue
        header_candidates.append((index, dates, prefix))
    if len(header_candidates) != 1:
        return None
    index, header, date_prefix = header_candidates[0]
    years = [int(w[4]) for w in header]
    steps = {b - a for a, b in pairwise(years)}
    centers = [(w[0] + w[2]) / 2 for w in header]
    widths = [b - a for a, b in pairwise(centers)]
    width = median(widths)
    if steps not in ({-1}, {1}) or width < 35 or any(abs(w - width) > 4 for w in widths):
        return None
    edges = [
        centers[0] - width / 2,
        *((a + b) / 2 for a, b in pairwise(centers)),
        centers[-1] + width / 2,
    ]
    grid: list[list[str | None]] = [["", *(w[4] for w in header)]]
    bboxes = {(0, col): BBox(*w[:4]) for col, w in enumerate(header, 1)}
    overrides = {}
    last_y = header[0][1]
    for line in lines[index + 1 :]:
        text = " ".join(w[4] for w in sorted(line, key=lambda w: w[0]))
        if line[0][1] - last_y > 55 or re.match(r"(?:see )?accompanying notes\b", text, re.I):
            break
        last_y = line[0][1]
        columns: list[list[Any]] = [[] for _ in grid[0]]
        for word in sorted(line, key=lambda w: w[0]):
            col = bisect_right(edges, (word[0] + word[2]) / 2)
            if col >= len(columns) or any(word[0] < edge < word[2] for edge in edges):
                break
            columns[col].append(word)
        else:
            raw = [" ".join(w[4] for w in column) for column in columns]
            row: list[str | None] = [normalize_text(value) for value in raw]
            values = [parse_number(value) for value in row[1:] if value]
            if (
                not row[0]
                or not any(char.isalpha() for char in row[0])
                or len(values) < 2
                or any(value is None for value in values)
            ):
                continue
            row_index = len(grid)
            grid.append(row)
            for col, used in enumerate(columns):
                if used:
                    bboxes[row_index, col] = BBox(
                        min(w[0] for w in used),
                        min(w[1] for w in used),
                        max(w[2] for w in used),
                        max(w[3] for w in used),
                    )
                if row[col] != raw[col]:
                    overrides[row_index, col] = raw[col]
    if len(grid) < 7:
        return None
    table = TableData(
        grid=grid,
        cell_bboxes=bboxes,
        raw_overrides=overrides,
        title=title,
        ordinal=ordinal,
        page_no=page_no,
        pages=[page_no],
        extractor=Extractor.PDF_TEXT,
        row_pages=[[page_no] for _ in grid],
        row_bboxes=[
            [bboxes.get((row, col)) for col in range(len(grid[0]))] for row in range(len(grid))
        ],
        period_labels={col: f"{date_prefix} {word[4]}" for col, word in enumerate(header, 1)}
        if date_prefix
        else {},
        table_bbox=BBox(
            min(b.x0 for b in bboxes.values()),
            min(b.y0 for b in bboxes.values()),
            max(b.x1 for b in bboxes.values()),
            max(b.y1 for b in bboxes.values()),
        ),
    )
    table.quality.extraction_parameters = {"strategy": "native_annual_year_words"}
    return table


def _clipped_label_view(
    page: object, original: TableData, words: list[Any], ordinal: int
) -> TableData | None:
    """补充由原页完整词证明的左边界视图，保留原视图及全部数值列。

    text 策略按重复对齐推断边界，缩进行较多时会切掉短科目的前缀。
    只接受跨越左边界、同一行唯一且以原格全文结尾的完整非数值词。
    行边界和其他列固定；重新抽取后任何非首列变化都会拒收。
    仅移入能逐行证明的首列修复，重抽引起的其他首列变化不进入补充视图。
    """
    if original.table_bbox is None or original.page_no is None:
        return None
    left = original.table_bbox.x0
    proofs: list[dict[str, Any]] = []
    for row_index, original_row in enumerate(original.grid):
        box = original.cell_bboxes.get((row_index, 0))
        fragment = normalize_text(original_row[0] or "") if original_row else ""
        if box is None or box.x0 != left or not fragment or parse_number(fragment) is not None:
            continue
        matching = [
            word
            for word in words
            if word[0] < left < word[2] <= box.x1
            and box.y0 <= (word[1] + word[3]) / 2 < box.y1
            and normalize_text(str(word[4])).endswith(fragment)
            and normalize_text(str(word[4])) != fragment
            and parse_number(str(word[4])) is None
        ]
        if len(matching) == 1:
            word = matching[0]
            proofs.append(
                {
                    "row": row_index,
                    "fragment": fragment,
                    "word": str(word[4]),
                    "bbox": list(word[:4]),
                }
            )
    if not proofs:
        return None
    x_edges = sorted({v for b in original.cell_bboxes.values() for v in (b.x0, b.x1)})
    y_edges = sorted({v for b in original.cell_bboxes.values() for v in (b.y0, b.y1)})
    # Merged or ragged cells do not provide one unambiguous grid to replay.
    if len(x_edges) != original.n_cols + 1 or len(y_edges) != original.n_rows + 1:
        return None
    x_edges[0] = min(proof["bbox"][0] for proof in proofs)
    clip = [x_edges[0], original.table_bbox.y0, original.table_bbox.x1, original.table_bbox.y1]
    try:
        finder = page.find_tables(  # type: ignore[attr-defined]
            vertical_strategy="explicit",
            horizontal_strategy="explicit",
            vertical_lines=x_edges,
            horizontal_lines=y_edges,
            clip=clip,
        )
        if len(finder.tables) != 1:
            return None
        restored = _table_from_pymupdf(
            finder.tables[0], original.page_no, ordinal, Extractor.PDF_TEXT
        )
    except Exception as exc:  # noqa: BLE001 -- 隔离第三方补充视图失败，原抽取结果保持可用
        _logger.warning(
            "pdf_label_view_failed", extra={"page_no": original.page_no, "error": str(exc)}
        )
        return None
    if len(restored.grid) != len(original.grid):
        return None
    proven_rows = {proof["row"]: normalize_text(proof["word"]) for proof in proofs}
    for before, after in zip(original.grid, restored.grid, strict=True):
        if len(before) != len(after) or before[1:] != after[1:]:
            return None
    verified = {row for row, word in proven_rows.items() if restored.grid[row][0] == word}
    if not verified:
        return None
    for row, cells in enumerate(original.grid):
        if row in verified:
            continue
        restored.grid[row][0] = cells[0]
        cell = (row, 0)
        if cell in original.cell_bboxes:
            restored.cell_bboxes[cell] = original.cell_bboxes[cell]
        else:
            restored.cell_bboxes.pop(cell, None)
        restored.row_bboxes[row][0] = original.cell_bboxes.get(cell)
        restored.raw_overrides.pop(cell, None)
        if cell in original.raw_overrides:
            restored.raw_overrides[cell] = original.raw_overrides[cell]
    original.clipped_label_rows.update(verified)
    restored.quality.extraction_parameters = {
        "strategy": "explicit",
        "label_boundary_original_ordinal": original.ordinal,
        "label_boundary_original_x0": str(left),
        "label_boundary_proofs": json.dumps(
            [proof for proof in proofs if proof["row"] in verified],
            ensure_ascii=False,
            sort_keys=True,
        ),
    }
    return restored


def _needs_aligned_text_fallback(page: object, tables: list[TableData]) -> bool:
    """给独立主表标题下的低密度文字视图补强列对齐，不替换旧表。"""
    from app.ingest.pdf_context import text_lines
    from app.ingest.quality import compute_quality, match_anchors
    from app.ingest.statements import (
        STATEMENT_TITLE,
        consolidated_statement_heading,
        is_statement_title_line,
    )

    if not any(
        t.extractor is Extractor.PDF_TEXT and compute_quality(t).is_low_quality for t in tables
    ):
        return False
    lines = text_lines(page.get_text("dict"))  # type: ignore[attr-defined]
    primary = {
        kind
        for text, _box in lines
        if (kind := consolidated_statement_heading(text)) in {"income", "balance", "cash_flow"}
    }
    if primary:
        return len(primary) == 1
    titles = {
        match.group(0)
        for text, _box in lines
        if (match := STATEMENT_TITLE.search(text)) is not None
        and is_statement_title_line(text, match.group(0))
    }
    if len(titles) != 1:
        return False
    title = titles.pop()
    return (
        title == "合并资产负债表"
        or match_anchors(TableData(grid=[], title=title))[0] is StatementKind.INCOME_STATEMENT
    )


__all__ = ["MAX_PAGE_TEXT", "extract_pages"]
