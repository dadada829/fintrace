"""由 PDF 原文位置提供标题、单位及期间列，不改写原始单元格。"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from statistics import median
from typing import Any

from app.ingest.html_authority import section_authority
from app.ingest.models import BBox, Extractor, StatementKind, TableData
from app.ingest.normalize import (
    CN_INDEXED_NOTE_REFERENCE,
    chinese_amount_declaration,
    detect_explicit_currency,
    detect_report_currencies,
    detect_unit_scale,
    normalize_text,
    parse_number,
)
from app.ingest.periods import is_note_reference_heading
from app.ingest.statements import (
    STATEMENT_TITLE,
    chinese_scoped_statement_title,
    chinese_statement_continuation,
    is_statement_title_line,
)
from app.observability.logging import get_logger

_logger = get_logger("fintrace.ingest")

# STATEMENT_TITLE 只有一份定义（app/ingest/statements.py），解析、分类与权威度
# 共用。这里曾有一份副本，2026-10-03 首次正式验收实测到它已漂移：既漏裸"公司"
# 前缀的"公司资产负债表"（长城年报 PDF 文本层丢了"母"字），又漏英文复数形态
# "Consolidated Statements of Cash Flows"——母公司报表因此缝进合并表、并入错值。
_DATE = re.compile(
    r"(?<!\d)(?:19|20)\d{2}(?!\d)\s*年?"
    r"(?:\s*\d{1,2}\s*[-至~～]\s*\d{1,2}\s*月"
    r"|\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?)?(?:度)?"
)
_YEAR_TOKEN = re.compile(r"(?:19|20)\d{2}")
_CALENDAR_END = rf"{_YEAR_TOKEN.pattern}年12月31日"
_STATEMENT_YEAR_END = re.compile(rf"({_YEAR_TOKEN.pattern})年(\d{{1,2}})月(\d{{1,2}})日(?:止年度)?")
_CALENDAR_END_PAIR = re.compile(rf"({_CALENDAR_END})({_CALENDAR_END})")
_CN_COLUMN_DATE = re.compile(rf"{_YEAR_TOKEN.pattern}年(?:\d{{1,2}}月\d{{1,2}}日|度)")
_CASH_FLOW_TITLES = {"合并现金流量表", "母公司现金流量表"}
_CASH_FLOW_OPENING = re.compile(r"(?:一[、.])?经营活动(?:产生的)?现金流量[:：]?")
_PAGE_FOOTER = re.compile(r"(?:\d+(?:/\d+)?|第\d+页共\d+页)")
_GLOSSARY_HEADER = "释义释义项指释义内容"
_SECTION_HEADING = re.compile(r"第[一二三四五六七八九十\d]+节")
_GLOSSARY_TITLE = re.compile(rf"(?:{_SECTION_HEADING.pattern})?释义")
_CALENDAR_YEAR_CAPTION = re.compile(rf"({_YEAR_TOKEN.pattern})年1[-—–至]12月")
_ANNUAL_HEADING = re.compile(
    r"(?:for\s+the\s+)?(?:fiscal\s+)?years?\s+ended\s+[a-z]+\.?\s+\d{1,2},?",
    re.I,
)
_DURATION_HEADING = re.compile(r"\b(?:months?|years?)\s+ended\b", re.I)
_INSTANT_HEADING = re.compile(r"(?:as\s+of\s+)?[a-z]+\.?\s+\d{1,2},?", re.I)
_PERCENTAGE_BASIS = (
    r"as\s+(?:a\s+)?percentages?\s+of\s+(?:(?:our|the)\s+)?"
    r"(?:total\s+)?(?:revenues?|net\s+sales)"
)
_PERCENTAGE_TABLE = re.compile(
    rf"\bthe\s+following\s+tables?\b[^.!?]{{0,280}}\b{_PERCENTAGE_BASIS}\b", re.I
)
_PERCENTAGE_UNIT = re.compile(rf"\(?\s*{_PERCENTAGE_BASIS}\s*\)?", re.I)
_A_SHARE_QUARTER_REPORT = re.compile(
    r"(?<!\d)((?:19|20)\d{2})\s*年\s*第?\s*([一二三四1-4])\s*季度\s*报告"
)
_QUARTER_NUMBER = {"一": 1, "二": 2, "三": 3, "四": 4, "1": 1, "2": 2, "3": 3, "4": 4}
_UNIT_SEPARATOR = r"[、，,/；;]"
PDF_GLOSSARY_UNIT_LABEL = rf"元{_UNIT_SEPARATOR}万元(?:{_UNIT_SEPARATOR}亿元)?"
_UNIT_GLOSSARY = re.compile(
    rf"(?P<units>{PDF_GLOSSARY_UNIT_LABEL}|元[（(]万元[）)])指(?P<definition>.+)"
)
_NOTE_NUMBER = r"(?:(?:\([0-9一二三四五六七八九十]+\)|[0-9一二三四五六七八九十]+[.、]))?"
_FUNCTIONAL_HEADING = re.compile(rf"{_NOTE_NUMBER}记账本位币")
_TRANSLATION_HEADING = re.compile(rf"{_NOTE_NUMBER}外币财务报表的折算")
_FUNCTIONAL_NOTE = re.compile(
    r"(?:(?P<subject>本公司|本集团)(?:及境内子公司)?)?(?:以|采用)"
    r"(?P<currency>[\u3400-\u9fff]{1,8}?)(?:作为|为)记账本位币[。.]?"
)
_FUNCTIONAL_NOTE_POSTPOSED = re.compile(
    r"(?P<subject>本公司|本集团)的?记账本位币(?:为|是)(?P<currency>[\u3400-\u9fff]{1,8})"
    r"(?:[,，]境外(?:\(分\))?子公司(?:按|以)(?:其)?经营所处的主要经济环境中的货币"
    r"(?:为|作为)记账本位币)?[。.]?"
)
_SUBSIDIARY_TRANSLATION = re.compile(
    r"(?:本公司(?:之)?)?境外子公司(?:以其经营所处的主要经济环境中的货币为"
    r"|根据其经营所处的主要经济环境中的货币确定其)记账本位币[,，]"
    r"编制财务报表时折算为(?P<currency>[\u3400-\u9fff]{1,8})[。.]"
    r"(?:本公司主要境外子公司记账本位币如下表[:：])?"
)
_GROUP_REPORTING_NOTE = re.compile(
    r"本集团下属子公司[\u3400-\u9fff]{2,40}有限公司[,，]根据其经营所处的主要经济环境"
    r"自行决定其记账本位币[,，]本集团在编制财务报表时按照[一二三四五六七八九十]+、\d+"
    r"所述方法折算为(?P<currency>[\u3400-\u9fff]{1,8})[。.]"
)
_TRANSLATION_NOTE = re.compile(
    r"(?P<subject>本公司|本集团)在编制合并财务报表时将境外经营的财务报表"
    r"折算为(?P<currency>[\u3400-\u9fff]{1,8})(?:[,，]其中[:：]|[。.]|$)"
)
_NOTE_CURRENCIES = {"人民币": "CNY", "美元": "USD", "港元": "HKD", "港币": "HKD", "欧元": "EUR"}


def _quarter_report_period_end(texts: list[str]) -> date | None:
    """从页面中唯一的正式季度报告标题取期末；标题冲突时不推断。"""
    period_ends = {
        date(int(match.group(1)), quarter * 3, (31, 30, 30, 31)[quarter - 1])
        for text in texts
        for match in _A_SHARE_QUARTER_REPORT.finditer(text)
        if (quarter := _QUARTER_NUMBER[match.group(2)])
    }
    if len(period_ends) == 1:
        return next(iter(period_ends))
    return None


def text_lines(page_dict: dict[str, Any]) -> list[tuple[str, BBox]]:
    result: list[tuple[str, BBox]] = []
    for block in page_dict.get("blocks", []):
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = normalize_text(" ".join(span["text"] for span in spans))
            if text and "bbox" in line:
                result.append((text, BBox(*line["bbox"])))
    return result


def pdf_unit_glossary(
    page: Any,
) -> list[tuple[tuple[float, float, float, float], str, bool]]:
    """Locate complete, ordered unit definitions below a glossary heading."""
    import pymupdf

    lines = text_lines(page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT))
    headings = [box for text, box in lines if _GLOSSARY_TITLE.fullmatch("".join(text.split()))]
    if len(headings) > 1:
        return []
    entries = []
    for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks"):
        if kind != 0 or (headings and y0 < headings[0].y1):
            continue
        match = _UNIT_GLOSSARY.fullmatch("".join(normalize_text(quote).split()))
        if match is None:
            continue
        if headings and any(
            headings[0].y1 <= box.y0 < y0 and _SECTION_HEADING.match("".join(text.split()))
            for text, box in lines
        ):
            continue
        if not headings and not _continued_glossary(page, y0, y1):
            continue
        if re.sub(r"^[如若]无特别说明[,，]", "", match["definition"]) == "均以人民币为度量货币":
            continue  # The prose convention still needs the ruled glossary check.
        cny = pdf_glossary_defines_cny(match["units"], match["definition"])
        entries.append(((x0, y0, x1, y1), quote.strip(), cny))
    return entries


def _continued_glossary(page: Any, top: float, bottom: float) -> bool:
    """Require the previous glossary's 指 column to continue across the page break."""
    if page.number < 1:
        return False
    words = page.get_text("words")
    centers = [
        (x0 + x1) / 2
        for x0, y0, x1, y1, word, *_ in words
        if word == "指" and top <= (y0 + y1) / 2 <= bottom
    ]
    prefix = "".join(w[4] for w in words if w[1] < bottom)
    if len(centers) != 1 or _SECTION_HEADING.search(prefix):
        return False
    # A long glossary may span several pages. Never skip a page to find a heading.
    for index in range(page.number - 1, -1, -1):
        sheet = page.parent[index]
        words = sheet.get_text("words")
        markers = [w for w in words if w[4] == "指"]
        height = sheet.rect.height
        if not any(
            w[1] >= height * 0.75 and abs((w[0] + w[2]) / 2 - centers[0]) <= 3 for w in markers
        ):
            return False
        header = "".join(sheet.get_text().split())
        if header.count(_GLOSSARY_HEADER) == 1:
            return not _SECTION_HEADING.search(header.partition(_GLOSSARY_HEADER)[2])
        if (
            "释义项" in header
            or _SECTION_HEADING.search(header)
            or not any(w[1] < height * 0.25 for w in markers)
            or any(abs((w[0] + w[2]) / 2 - centers[0]) > 3 for w in markers)
        ):
            return False
    return False


def pdf_glossary_defines_cny(units_text: str, definition: str) -> bool:
    """Check that the definition assigns RMB to the printed units in order."""
    if re.fullmatch(r"元[（(]万元[）)]", units_text):
        return bool(re.fullmatch(r"人民币元[（(](?:人民币)?万元[）)]", definition))
    units = re.split(_UNIT_SEPARATOR, units_text)
    definition = re.sub(r"^[如若]无特别(?:说明|约定)[,，](?:指|为)?", "", definition)
    definition = re.sub(
        r"[,，](?:特别注明的除外|中华人民共和国法定货币单位)[。.]?$",
        "",
        definition,
    ).rstrip("。.")
    stated = re.split(_UNIT_SEPARATOR, definition)
    return stated in [
        ["人民币" + units[0], *units[1:]],
        ["人民币" + unit for unit in units],
        [unit + "人民币" for unit in units],
    ]


@dataclass(frozen=True)
class CurrencyNote:
    page_no: int
    bbox: BBox
    text: str
    subject: str
    currency: str
    translation: bool
    group_reporting: bool = False


_PRESENTATION_SENTENCE = re.compile(
    r"(?:^|[。.])(?P<sentence>本(?:合并)?财务报表以[\u3400-\u9fffA-Za-z]{2,5}列[示报]"
    r"|本(?:公司|集团)编制(?:本|合并)?财务报表时所采用的货币为[\u3400-\u9fffA-Za-z]{2,5})(?:[。.]|$)"
)


def wrapped_pdf_presentations(
    page: Any, raw_text: str
) -> list[tuple[str, tuple[str, BBox], tuple[str, BBox]]]:
    """只拼接同一段相邻的两行，保留两处原文供原表回查。"""
    if "财" not in raw_text or ("列" not in raw_text and "货币" not in raw_text):
        return []
    if not _PRESENTATION_SENTENCE.search("".join(raw_text.split())):
        return []
    import pymupdf

    lines = sorted(
        text_lines(page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)),
        key=lambda item: (item[1].y0, item[1].x0),
    )
    result = []
    for first, second in pairwise(lines):
        left, a = first
        right, b = second
        if (
            not -1 <= b.y0 - a.y1 <= 15
            or not -2 <= a.x0 - b.x0 <= 30
            or a.x1 - a.x0 < page.rect.width * 0.65
        ):
            continue
        prefix = "".join(left.split())
        joined = prefix + "".join(right.split())
        for match in _PRESENTATION_SENTENCE.finditer(joined):
            if match.start("sentence") < len(prefix) < match.end("sentence"):
                currencies = detect_report_currencies(match["sentence"])
                result.append((next(iter(currencies), "unknown"), first, second))
    return result


def pdf_currency_notes(page: Any, raw_text: str) -> tuple[CurrencyNote, ...]:
    """Find native accounting-currency and consolidation statements under their headings."""
    if not (
        "记账本位币" in raw_text
        or ("合并财务报表" in raw_text and "外币财务报表的折算" in raw_text)
    ):
        return ()
    lines = [
        (text, "".join(text.split()).replace("（", "(").replace("）", ")"), box)
        for text, box in text_lines(page.get_text("dict"))
    ]
    lines.sort(key=lambda line: (line[2].y0, line[2].x0))
    notes = []
    for heading, declaration, translation in (
        (_FUNCTIONAL_HEADING, _FUNCTIONAL_NOTE, False),
        (_TRANSLATION_HEADING, _TRANSLATION_NOTE, True),
    ):
        anchors = [box for _, compact, box in lines if heading.fullmatch(compact)]
        if (
            len(anchors) > 1
            and not translation
            and "主要境外子公司记账本位币如下表" in "".join(raw_text.split())
        ):
            anchors = [
                box
                for _, compact, box in lines
                if heading.fullmatch(compact) and compact[0].isdigit()
            ]
        if len(anchors) != 1:
            continue
        for i, (text, compact, box) in enumerate(lines):
            if not 0 <= box.y0 - anchors[0].y1 <= 80:
                continue
            # 集团编报声明与合并报表折算说明相互印证，不借用母公司的本位币。
            if not translation and compact.startswith("本集团下属子公司") and i + 1 < len(lines):
                right, rest, bounds = lines[i + 1]
                group = _GROUP_REPORTING_NOTE.fullmatch(compact + rest)
                if group and 0 <= bounds.y0 - box.y1 <= 15 and 0 <= box.x0 - bounds.x0 <= 30:
                    notes.append(
                        CurrencyNote(
                            page.number + 1,
                            BBox(bounds.x0, box.y0, max(box.x1, bounds.x1), bounds.y1),
                            f"{text}\n{right}",
                            "本集团",
                            _NOTE_CURRENCIES.get(group["currency"], "unknown"),
                            translation=True,
                            group_reporting=True,
                        )
                    )
                continue
            if not translation and re.search(r"。(?:本公司(?:之)?)?境外子公司", compact):
                first, tail = compact.split("。", 1)
                functional = _FUNCTIONAL_NOTE.fullmatch(first)
                if functional is None or functional["subject"] is None:
                    continue
                proof = _SUBSIDIARY_TRANSLATION.fullmatch(tail)
                proof_text, proof_box = text, box
                if proof is None and i + 1 < len(lines):
                    next_text, next_line, next_box = lines[i + 1]
                    if 0 <= next_box.y0 - box.y1 <= 15 and 0 <= box.x0 - next_box.x0 <= 30:
                        proof = _SUBSIDIARY_TRANSLATION.fullmatch(tail + next_line)
                        proof_text = f"{text}\n{next_text}"
                        proof_box = BBox(
                            min(box.x0, next_box.x0), box.y0, max(box.x1, next_box.x1), next_box.y1
                        )
                if proof is not None:
                    # Both clauses may share a physical line, so keep its full original text.
                    notes.append(
                        CurrencyNote(
                            page.number + 1,
                            box,
                            text,
                            functional["subject"],
                            _NOTE_CURRENCIES.get(functional["currency"], "unknown"),
                            False,
                        )
                    )
                    notes.append(
                        CurrencyNote(
                            page.number + 1,
                            proof_box,
                            proof_text,
                            functional["subject"],
                            _NOTE_CURRENCIES.get(proof["currency"], "unknown"),
                            True,
                        )
                    )
                continue
            match = (
                declaration.match(compact)
                if translation
                else declaration.fullmatch(compact) or _FUNCTIONAL_NOTE_POSTPOSED.fullmatch(compact)
            )
            if match is not None:
                currency = _NOTE_CURRENCIES.get(match["currency"], "unknown")
                notes.append(
                    CurrencyNote(
                        page.number + 1,
                        box,
                        text,
                        match["subject"] or "本公司",
                        currency,
                        translation,
                    )
                )
    return tuple(notes)


def paired_pdf_currencies(
    notes: Sequence[CurrencyNote],
) -> dict[str, tuple[CurrencyNote, CurrencyNote]]:
    """A functional currency is evidence only together with the consolidation note."""
    currencies: dict[str, tuple[CurrencyNote, CurrencyNote]] = {}
    for translation in (note for note in notes if note.translation and not note.group_reporting):
        for functional in notes:
            if (
                (functional.translation and not functional.group_reporting)
                or functional.subject != translation.subject
                or not 0 <= translation.page_no - functional.page_no <= 3
                or (
                    functional.page_no == translation.page_no
                    and functional.bbox.y1 > translation.bbox.y0
                    and not translation.text.startswith(functional.text + "\n")
                    and translation.text != functional.text
                )
            ):
                continue
            pair = translation, functional
            currencies.setdefault(translation.currency, pair)
            currencies.setdefault(functional.currency, pair)
    return currencies


def _joined_year_end_columns(
    text: str, box: BBox, words: Sequence[tuple[Any, ...]]
) -> list[tuple[str, BBox]]:
    """Recover two complete native date boxes from a joined header text line."""
    match = _CALENDAR_END_PAIR.fullmatch("".join(text.split()))
    if match is None:
        return []
    line_words = sorted(
        (
            word
            for word in words
            if box.x0 - 1 <= word[0] < word[2] <= box.x1 + 1
            and box.y0 <= (word[1] + word[3]) / 2 <= box.y1
            and str(word[4]).strip()
        ),
        key=lambda word: word[0],
    )
    columns = [idx for idx, word in enumerate(line_words) if _YEAR_TOKEN.fullmatch(str(word[4]))]
    if len(columns) != 2 or columns[0] != 0:
        return []
    second = columns[1]
    parts = (line_words[:second], line_words[second:])
    if tuple("".join(str(word[4]) for word in part) for part in parts) != match.groups():
        return []
    if parts[0][-1][2] >= parts[1][0][0]:
        return []
    return [
        (label, BBox(part[0][0], min(w[1] for w in part), part[-1][2], max(w[3] for w in part)))
        for label, part in zip(match.groups(), parts, strict=True)
    ]


def column_edges(table: TableData) -> dict[int, float]:
    if table.numeric_column_edges:
        return table.numeric_column_edges
    edges: dict[int, list[float]] = {}
    for (row, col), bbox in table.cell_bboxes.items():
        if row >= len(table.grid) or col >= len(table.grid[row]):
            continue
        cell = table.grid[row][col]
        if cell and parse_number(cell) is not None:
            edges.setdefault(col, []).append(bbox.x1)
    return {col: median(values) for col, values in edges.items()}


def _text_column_edges(table: TableData, lines: list[tuple[str, BBox]]) -> dict[int, float]:
    """用金额原文位置代替抽表网格的空白边界；同值且坐标相交才绑定。"""
    columns: dict[int, list[BBox]] = {}
    numeric = [(parse_number(text), box) for text, box in lines]
    for (row, col), cell_box in table.cell_bboxes.items():
        cell = table.grid[row][col] or ""
        # 列头年份和多段数字碎片不是金额列几何的证据。
        if _YEAR_TOKEN.fullmatch(cell.strip()) or re.search(r"\d\s+\d", cell):
            continue
        value = parse_number(cell)
        if value is None:
            continue
        matches = [
            box
            for number, box in numeric
            if number == value
            and cell_box.y0 <= (box.y0 + box.y1) / 2 <= cell_box.y1
            and min(box.x1, cell_box.x1) > max(box.x0, cell_box.x0)
        ]
        if len(matches) == 1:
            columns.setdefault(col, []).append(matches[0])
    edges = {}
    for col, boxes in columns.items():
        right_edges = [box.x1 for box in boxes]
        leftmost_right_edge = min(right_edges)
        spread = max(right_edges) - leftmost_right_edge
        # 空格或括号可令行末偏移近一个字号。只有原文水平区间仍共同相交，
        # 且偏移与实际字号相称时，才可视作同一个物理列。
        if spread > 8 and (
            spread > 1.2 * median(box.y1 - box.y0 for box in boxes)
            or max(box.x0 for box in boxes) >= leftmost_right_edge
        ):
            table.context_error = (
                table.context_error or "PDF 同一金额网格列跨多个物理列，不能确认期间"
            )
            return {}
        edges[col] = median(right_edges)
    return edges


def _annual_heading_for_year(
    year_box: BBox,
    date_lines: list[tuple[str, BBox]],
    lines: list[tuple[str, BBox]],
    *,
    allow_instant: bool = False,
) -> str | None:
    """只关联同一行年份组紧邻上方的唯一年度标题，冲突或跨组时保留年份精度。"""
    peers = [
        (text, box)
        for text, box in date_lines
        if _YEAR_TOKEN.fullmatch(text) and abs(box.y0 - year_box.y0) <= 3
    ]
    if len({text for text, _box in peers}) < 2:
        return None
    left = min(box.x0 for _text, box in peers)
    right = max(box.x1 for _text, box in peers)
    headings = {
        text
        for text, box in lines
        if 0 <= year_box.y0 - box.y1 <= 24
        and left <= (box.x0 + box.x1) / 2 <= right
        and (_DURATION_HEADING.search(text) or (allow_instant and _INSTANT_HEADING.fullmatch(text)))
    }
    if len(headings) != 1:
        return None
    heading = next(iter(headings))
    accepted = (
        _INSTANT_HEADING.fullmatch(heading) if allow_instant else _ANNUAL_HEADING.fullmatch(heading)
    )
    return heading if accepted else None


def annotate_pdf_authority(
    tables: list[TableData], page_dict: dict[str, Any], initial_authority: str
) -> str:
    """复用既有 SEC 章节规则；按原页位置为 MD&A 表保留低优先级来源。"""
    events = sorted(
        (box.y0, authority)
        for text, box in text_lines(page_dict)
        if (authority := section_authority(text)) is not None
    )
    for table in tables:
        bbox = table.table_bbox
        if bbox is None:
            continue
        current = initial_authority
        for y0, authority in events:
            if y0 <= bbox.y0:
                current = authority
        # 大网格可能罩住章节标题；同一网格跨越 MD&A 边界时保守降级，
        # 不把其内部更晚的重置当作整表具备主表资格的证明。
        includes_mda = any(bbox.y0 < y0 <= bbox.y1 and a == "mda" for y0, a in events)
        if current == "mda" or includes_mda:
            table.source_authority = "mda"
    return events[-1][1] if events else initial_authority


def detached_balance_heading(
    lines: list[tuple[str, BBox]],
    page_height: float,
) -> tuple[str, str, str, int, str] | None:
    """A balance-sheet title and explicit units printed at the previous page foot."""
    headings = [
        (text, box)
        for text, box in lines
        if box.y0 >= page_height * 0.75 and text in {"合并资产负债表", "母公司资产负债表"}
    ]
    if len(headings) != 1:
        return None
    title, heading = headings[0]
    tail = [
        text
        for text, box in lines
        if box.y0 >= heading.y1 and not re.fullmatch(r"\d+(?:\s*/\s*\d+)?", text)
    ]
    dates, units, currencies = set(), set(), set()
    for line in tail:
        compact = re.sub(r"\s+", "", line)
        if re.fullmatch(_CALENDAR_END, compact):
            dates.add(compact)
        elif compact.startswith(("编制单位:", "编制单位：")):
            continue
        else:
            if chinese_amount_declaration(line) is None:
                return None
            unit, scale = detect_unit_scale(line)
            currency = detect_explicit_currency(line)
            if unit is not None and scale is not None:
                units.add((unit, scale))
            if currency:
                currencies.add(currency)
            if unit is None and not currency:
                return None
    if len(dates) != 1 or len(units) != 1 or len(currencies) != 1:
        return None
    unit, scale = units.pop()
    return title, dates.pop(), unit, scale, currencies.pop()


def bind_detached_balance_heading(
    tables: Sequence[TableData],
    heading: tuple[str, str, str, int, str],
    page_height: float,
) -> None:
    title, end, unit, scale, currency = heading
    for table in tables:
        if (
            table.title
            or table.context_error
            or table.page_no is None
            or table.page_no < 2
            or table.table_bbox is None
            or table.table_bbox.y0 > page_height * 0.25
            or len(table.period_labels) != 2
            or end not in table.period_labels.values()
            or not all(re.fullmatch(_CALENDAR_END, label) for label in table.period_labels.values())
            or not any("项目" in row for row in table.grid[:3])
            or (table.unit and (table.unit, table.scale) != (unit, scale))
            or (table.currency and table.currency != currency)
        ):
            continue
        table.title = title
        table.preceding_statement_page = table.page_no - 1
        table.unit, table.scale, table.currency = unit, scale, currency
        table.unit_source = "inherited"


@dataclass(frozen=True)
class DetachedCashFlowHeading:
    title: str
    presentation: tuple[int, str, int] | None = None  # calendar year, unit, scale


def _cash_flow_presentation(texts: Sequence[str]) -> tuple[int, str, int] | None:
    years = {
        int(match[1])
        for text in texts
        if (match := _CALENDAR_YEAR_CAPTION.fullmatch("".join(text.split())))
    }
    declarations = [parsed for text in texts if (parsed := chinese_amount_declaration(text))]
    currencies = set().union(*(parsed[0] for parsed in declarations))
    scales = set().union(*(parsed[1] for parsed in declarations))
    units = {
        (unit, scale)
        for text in texts
        if chinese_amount_declaration(text)
        for unit, scale in (detect_unit_scale(text),)
        if unit is not None and scale is not None
    }
    if len(years) != 1 or currencies != {"CNY"} or len(scales) != 1 or len(units) != 1:
        return None
    unit, scale = units.pop()
    return (years.pop(), unit, scale) if scales == {scale} else None


def detached_cash_flow_heading(
    lines: list[tuple[str, BBox]], page_height: float
) -> DetachedCashFlowHeading | None:
    """Omit the page number; only a title or a complete fiscal caption may follow it."""
    headings = [
        (title, box)
        for text, box in lines
        if box.y0 >= page_height * 0.75
        and (title := chinese_scoped_statement_title(text)) in _CASH_FLOW_TITLES
    ]
    if len(headings) != 1:
        return None
    title, heading = headings[0]
    tail = [
        text
        for text, box in lines
        if box.y0 >= heading.y1 and not re.fullmatch(r"\d+(?:\s*/\s*\d+)?", text)
    ]
    if not tail:
        return DetachedCashFlowHeading(title)
    if any(
        not _CALENDAR_YEAR_CAPTION.fullmatch("".join(text.split()))
        and chinese_amount_declaration(text) is None
        for text in tail
    ):
        return None
    presentation = _cash_flow_presentation(tail)
    return DetachedCashFlowHeading(title, presentation) if presentation else None


def _cash_flow_opening_columns(table: TableData, year: int) -> dict[int, str]:
    if len(table.grid) < 2 or any(table.label_column >= len(row) for row in table.grid[:2]):
        return {}
    header = ["".join((value or "").split()) for value in table.grid[0]]
    opening = "".join((table.grid[1][table.label_column] or "").split())
    if header[table.label_column] != "项目" or not _CASH_FLOW_OPENING.fullmatch(opening):
        return {}
    labels = (f"{year}年度", f"{year - 1}年度")
    if any(header.count(label) != 1 for label in labels):
        return {}
    current, prior = (header.index(label) for label in labels)
    if not table.label_column < current < prior:
        return {}
    return dict(zip((current, prior), labels, strict=True))


def bind_cash_flow_header_stub(
    table: TableData, lines: list[tuple[str, BBox]], page_height: float
) -> None:
    """Keep the printed year columns when the ruled footer grid has no amount rows yet."""
    box = table.table_bbox
    if (
        table.extractor is not Extractor.PDF_LINES
        or box is None
        or table.n_rows != 2
        or table.context_error
    ):
        return
    heading = detached_cash_flow_heading(
        [(text, bounds) for text, bounds in lines if bounds.y1 <= box.y0], page_height
    )
    if (
        heading is None
        or heading.presentation is None
        or heading.title != table.title
        or any(value for col, value in enumerate(table.grid[1]) if col != table.label_column)
    ):
        return
    year, unit, scale = heading.presentation
    columns = _cash_flow_opening_columns(table, year)
    if (
        not columns
        or (table.currency, table.unit, table.scale) != ("CNY", unit, scale)
        or (table.period_labels and table.period_labels != columns)
    ):
        return
    table.period_labels = columns
    table.header_rows = 1
    table.quality.extraction_parameters["cash_flow_header_stub"] = 1


def bind_detached_cash_flow_heading(
    tables: Sequence[TableData],
    heading: DetachedCashFlowHeading,
    lines: list[tuple[str, BBox]],
    page_height: float,
) -> None:
    for table in tables:
        box = table.table_bbox
        if (
            table.title
            or table.context_error
            or table.page_no is None
            or table.page_no < 2
            or box is None
            or box.y0 > page_height * 0.25
        ):
            continue
        preamble = [text for text, bounds in lines if bounds.y1 <= box.y0]
        if any(chinese_scoped_statement_title(text) for text in preamble):
            continue
        local = _cash_flow_presentation(preamble)
        if (
            heading.presentation is not None
            and local is None
            and any(
                _CALENDAR_YEAR_CAPTION.fullmatch("".join(text.split()))
                or chinese_amount_declaration(text) is not None
                for text in preamble
            )
        ):
            continue  # The next page prints an incomplete or conflicting declaration.
        if heading.presentation is not None and local not in {None, heading.presentation}:
            continue
        presentation = heading.presentation or local
        if presentation is None:
            continue
        year, unit, scale = presentation
        columns = _cash_flow_opening_columns(table, year)
        if (
            not columns
            or table.period_labels != columns
            or table.currency not in {None, "CNY"}
            or (table.unit is not None and (table.unit, table.scale) != (unit, scale))
        ):
            continue
        table.title = heading.title
        table.preceding_statement_page = table.page_no - 1
        table.unit, table.scale, table.currency = unit, scale, "CNY"
        if heading.presentation is not None and local is None:
            table.unit_source = "inherited"


def _join_amount_fields(fields: list[tuple[str, BBox]]) -> list[tuple[str, BBox]]:
    """同一行的单位与币种有时被 PDF 分成两个文本块。"""
    if len(fields) != 2:
        return fields
    (left, a), (right, b) = sorted(fields, key=lambda item: item[1].x0)
    if (
        a.x1 > b.x0
        or abs(a.y0 - b.y0) > 3
        or abs(a.y1 - b.y1) > 3
        or {text.replace("：", ":").partition(":")[0] for text in (left, right)} != {"单位", "币种"}
    ):
        return fields
    return [(left + right, BBox(a.x0, min(a.y0, b.y0), b.x1, max(a.y1, b.y1)))]


def needs_previous_annual_header(table: TableData) -> bool:
    """表头与正文可能使用不同的合并格，按首个非空格判断是否需要回看上一页。"""
    if table.extractor is not Extractor.PDF_LINES or table.title or not table.grid:
        return False
    first = next(("".join(v.split()) for v in table.grid[0] if v and v.strip()), "")
    if first == "项目":
        return len(table.period_labels) == 2 and all(
            label.endswith("年度") for label in table.period_labels.values()
        )
    return bool(re.search(r"营业|经营活动", first))


def _strip_page_field(tail: list[tuple[str, BBox]], height: float) -> None:
    """Word 页码域偶尔被逐字竖排输出，只排除页底完整且对齐的域。"""
    size = 5 if tail and tail[-1][0] == "\\" else 4
    field = tail[-size:]
    if [text for text, _ in field[:4]] != list("PAGE") or field[0][1].y0 < height * 0.88:
        return
    for i, ((_, a), (_, b)) in enumerate(pairwise(field)):
        if abs(a.x0 - b.x0) > 3 or not 0 <= b.y0 - a.y1 <= (45 if i == 3 else 8):
            return
    del tail[-size:]


def bind_detached_annual_header(
    tables: Sequence[TableData],
    previous: list[tuple[str, BBox]],
    previous_height: float,
    lines: list[tuple[str, BBox]],
    page_height: float,
) -> None:
    """Bind a footer title only when the unit and annual columns survive the page break."""
    titles = [
        (title, box)
        for text, box in previous
        if box.y0 >= previous_height * 0.75 and (title := chinese_scoped_statement_title(text))
    ]
    if len(titles) != 1 or titles[0][0] not in {"合并利润表", "合并损益表", "合并现金流量表"}:
        return
    title, heading = titles[0]
    tail = sorted(
        (
            ("".join(text.split()), box)
            for text, box in previous
            if box.y0 >= heading.y1 and not _PAGE_FOOTER.fullmatch("".join(text.split()))
        ),
        key=lambda pair: (pair[1].y0, pair[1].x0),
    )
    _strip_page_field(tail, previous_height)
    caption = _CALENDAR_YEAR_CAPTION.fullmatch(tail[0][0]) if tail else None
    if caption:
        tail.pop(0)
    candidates = [
        t
        for t in tables
        if t.extractor is Extractor.PDF_LINES
        and t.table_bbox
        and t.table_bbox.y0 < page_height * 0.2
        and t.grid
    ]
    if len(candidates) != 1:
        return
    table = candidates[0]
    box = table.table_bbox
    if (
        box is None
        or table.title
        or table.context_error
        or not table.page_no
        or table.page_no < 2
        or table.currency not in {None, "CNY"}
    ):
        return
    preamble = []
    report_years: set[str] = set()
    for text, bounds in lines:
        compact = "".join(text.split())
        if bounds.y1 > box.y0 or _PAGE_FOOTER.fullmatch(compact):
            continue
        if report := re.fullmatch(r".*(\d{4})年年度报告(?:全文)?", compact):
            report_years.add(report[1])
            continue
        preamble.append((compact, bounds))
    # 单位跟随下一页年度列时，上页必须印有完整年度期间，
    # 下页表格前除页眉页码外只能有一条单位声明。
    local_unit = not tail
    if local_unit:
        preamble = _join_amount_fields(preamble)
        if not caption or len(preamble) != 1:
            return
    else:
        tail = _join_amount_fields(tail)
        if preamble or len(tail) not in {1, 4, 5}:
            return
    (declaration, unit_box), *header = preamble if local_unit else tail
    parsed = chinese_amount_declaration(declaration)
    unit, scale = detect_unit_scale(declaration)
    if (
        not parsed
        or parsed[0] - {"CNY"}
        or not unit
        or not scale
        or parsed[1] != {scale}
        or (table.unit and (table.unit, table.scale) != (unit, scale))
    ):
        return
    # 年度列可以和标题同页，也可以在下一页表格首行。后一种情况还需
    # 核对解析器已有的期间映射，不能用标题年份覆盖原表列。
    local_header = not header
    row = int(local_header)
    if local_header:
        labels = ["".join(v.split()) for v in table.grid[0] if v]
        if len(labels) == 4 and is_note_reference_heading(labels[1]):
            labels.pop(1)
        if len(labels) != 3 or len(table.grid) < 2:
            return
        header = [
            (label, bounds)
            for text, bounds in lines
            if box.y0 - 1 <= bounds.y0 <= box.y0 + 24 and (label := "".join(text.split())) in labels
        ]
    elif table.period_labels or any(bounds.y0 < unit_box.y1 for _, bounds in header):
        return
    header.sort(key=lambda pair: pair[1].x0)
    note_box = None
    if not local_header and len(header) == 4:
        note, note_box = header.pop(1)
        if (
            not is_note_reference_heading(note)
            or abs(note_box.y0 - header[0][1].y0) > 3
            or not header[0][1].x1 < note_box.x0 < note_box.x1 < header[1][1].x0
        ):
            return
    if (
        (local_header and [name for name, _ in header] != labels)
        or header[0][0] != "项目"
        or any(abs(bounds.y0 - header[0][1].y0) > 3 for _, bounds in header)
        or not all(re.fullmatch(r"(?:19|20)\d{2}年度", label) for label, _ in header[1:])
        or int(header[1][0][:4]) != int(header[2][0][:4]) + 1
        or (caption and caption[1] != header[1][0][:4])
        or report_years - {header[1][0][:4]}
    ):
        return
    opening = r"(?:一[、.])?营业(?:总)?收入"
    if title == "合并现金流量表":
        # The section heading has no amounts and can have different cell spans.
        if len(table.grid) < row + 2:
            return
        section = [(col, value) for col, value in enumerate(table.grid[row]) if value]
        if len(section) != 1:
            return
        [(start, label)] = section
        _, width = table.spans.get((row, start), (1, 1))
        if not start <= table.label_column < start + width or not _CASH_FLOW_OPENING.fullmatch(
            "".join(label.split())
        ):
            return
        row += 1
        opening = r"销售商品[、，,]提供劳务收到的现金"
    first = table.grid[row]
    note_col = None
    if note_box is not None:
        # 附注首格可以为空。必须由原格边界唯一确认位置，不能靠非空格数猜列。
        matches = [
            col
            for col in range(len(first))
            if (cell := table.cell_bboxes.get((row, col)))
            and cell.x0 < note_box.x0 < note_box.x1 < cell.x1
        ]
        if len(matches) != 1:
            return
        note_col = matches[0]
        reference = "".join((first[note_col] or "").split())
        if reference and not (
            CN_INDEXED_NOTE_REFERENCE.fullmatch(reference)
            or re.fullmatch(r"(?:[一二三四五六七八九十百]+、)?[0-9]{1,3}", reference)
        ):
            return
    columns = [i for i, value in enumerate(first) if value and i != note_col]
    if len(columns) != 3:
        return
    if note_col is not None and (
        not table.label_column < note_col < columns[1] or table.note_reference_columns - {note_col}
    ):
        return
    label_col = columns[0]
    # 部分线框把“项目”切成多列，正文的标签格必须实际覆盖表头标签列。
    _, span = table.spans.get((row, label_col), (1, 1))
    if not label_col <= table.label_column < label_col + span or not re.fullmatch(
        opening, "".join((first[label_col] or "").split())
    ):
        return
    for col, (_, label_box) in zip(columns, header, strict=True):
        cell = table.cell_bboxes.get((row, col))
        if cell is None or not cell.x0 < label_box.x0 < label_box.x1 < cell.x1:
            return
        if col != label_col and parse_number(first[col]) is None:
            return
    periods = {col: label for col, (label, _) in zip(columns[1:], header[1:], strict=True)}
    if local_header and table.period_labels != periods:
        return
    if note_col is not None:
        table.note_reference_columns.add(note_col)
    table.title = title
    table.preceding_statement_page = table.page_no - 1
    table.unit, table.scale = unit, scale
    table.unit_source = "table" if local_unit else "inherited"
    if parsed[0] == {"CNY"}:
        table.currency = "CNY"
    table.period_labels = periods


def _native_statement_header(
    table: TableData,
    bbox: BBox,
    lines: list[tuple[str, BBox]],
    edges: dict[int, float],
    data_top: float,
    statement_top: float | None,
) -> dict[int, str]:
    """Recover an explicit 项目 / 附注 / two-period row above a clipped grid."""
    top = max(bbox.y0 - 90, statement_top or 0)
    header_rows = [
        (box, [(text, peer) for text, peer in lines if abs(peer.y0 - box.y0) <= 3])
        for text, box in lines
        if text == "项目" and top <= box.y0 < data_top and bbox.x0 <= box.x0 <= bbox.x1
    ]
    if not header_rows or len(edges) < 2:
        return {}
    item, peers = max(header_rows, key=lambda pair: pair[0].y0)
    dates = [
        (label, box)
        for text, box in peers
        if item.x1 < box.x0
        and box.x1 <= bbox.x1 + 2
        and _CN_COLUMN_DATE.fullmatch(label := re.sub(r"\s+", "", text))
    ]
    if len(dates) != 2 or len({label for label, _ in dates}) != 2:
        return {}
    mapped = {}
    for label, box in dates:
        col = min(edges, key=lambda key: abs(edges[key] - box.x1))
        if abs(edges[col] - box.x1) > 50:
            # Centred headings in wide ruled columns can be far from the
            # right-aligned values. Require the entire heading to fit inside
            # the same numeric column, without crossing a grid boundary.
            if table.extractor is not Extractor.PDF_LINES or len(edges) != 2:
                return {}
            aligned = {
                column
                for (row, column), bounds in table.cell_bboxes.items()
                if column in edges
                and bounds.y0 >= box.y1
                and bounds.x0 <= box.x0
                and box.x1 <= bounds.x1
                and parse_number(table.grid[row][column]) is not None
            }
            if len(aligned) != 1:
                return {}
            col = aligned.pop()
        if col <= table.label_column or col in mapped:
            return {}
        mapped[col] = label
    first = min(mapped)
    for text, note in peers:
        if not is_note_reference_heading(text) or not item.x1 < note.x0 < min(
            b.x0 for _, b in dates
        ):
            continue
        center = (note.x0 + note.x1) / 2
        columns = {
            col
            for (row, col), cell in table.cell_bboxes.items()
            if row < 8 and table.label_column < col < first and cell.x0 < center < cell.x1
        }
        if len(columns) == 1:
            table.note_reference_columns.update(columns)
    return mapped


def annotate_pdf_context(
    table: TableData, page_dict: dict[str, Any], *, words: Sequence[tuple[Any, ...]] = ()
) -> None:
    lines = text_lines(page_dict)
    report_period_end = _quarter_report_period_end([text for text, _box in lines])
    if report_period_end is not None:
        table.filing_period_end = report_period_end
    elif any(_A_SHARE_QUARTER_REPORT.search(text) for text, _box in lines):
        _logger.warning(
            "pdf_quarter_report_period_ambiguous",
            extra={"table_ordinal": table.ordinal},
        )
    bbox = table.table_bbox
    if bbox is None:
        return
    statement_top: float | None = None
    titles = [
        (text, box)
        for text, box in lines
        if (match := STATEMENT_TITLE.search(text))
        and (
            is_statement_title_line(text, match.group(0))
            or re.match(
                r"The following tables summarize our consolidated statements of operations data\b",
                text,
                re.I,
            )
        )
    ]
    # 大区域同时罩住不同报表时不能给整块套一个标题。
    enclosed = {
        match.group(0)
        for text, box in titles
        if bbox.y0 <= box.y0 <= bbox.y1 and (match := STATEMENT_TITLE.search(text)) is not None
    }
    scoped_boundaries = [
        box
        for text, box in lines
        if bbox.y0 < box.y0 < bbox.y1 and chinese_scoped_statement_title(text)
    ]
    crosses_scoped_heading = False
    first_scoped_amount = bbox.y1
    if scoped_boundaries:
        amount_boxes = [
            box
            for (row, col), box in table.cell_bboxes.items()
            if col > table.label_column
            and parse_number(table.grid[row][col]) is not None
            and table.grid[row][table.label_column]
            and parse_number(table.grid[row][table.label_column]) is None
            and not _YEAR_TOKEN.fullmatch((table.grid[row][col] or "").strip())
        ]
        first_scoped_amount = min((box.y0 for box in amount_boxes), default=bbox.y1)
        crosses_scoped_heading = any(
            any(amount.y1 <= heading.y0 for amount in amount_boxes)
            and any(amount.y0 >= heading.y1 for amount in amount_boxes)
            for heading in scoped_boundaries
        )
    if len(enclosed) > 1 or crosses_scoped_heading:
        table.context_error = "PDF 表格区域包含不同报表标题，不能确认主体/报表边界"
    else:
        preceding = [
            (text, box)
            for text, box in titles
            if box.y0 <= bbox.y0 + 160
            and (not chinese_scoped_statement_title(text) or box.y1 <= first_scoped_amount)
        ]
        if preceding:
            text, title_box = max(preceding, key=lambda item: item[1].y0)
            if bbox.y0 - title_box.y1 <= 180:
                match = STATEMENT_TITLE.search(text)
                if match is not None:
                    if is_statement_title_line(text, match.group(0)):
                        table.title = match.group(0)
                        if chinese_scoped_statement_title(text):
                            statement_top = title_box.y1
                            if chinese_statement_continuation(text, table.title):
                                table.quality.extraction_parameters["statement_continuation"] = 1
                            # Some audited statements print their date just above the title.
                            statement_captions = {
                                (date_text, date_match.groups())
                                for date_text, box in lines
                                if 0 <= title_box.y0 - box.y1 <= 45
                                and bbox.x0 <= (box.x0 + box.x1) / 2 <= bbox.x1
                                and (
                                    date_match := _STATEMENT_YEAR_END.fullmatch(
                                        "".join(date_text.split())
                                    )
                                )
                                is not None
                            }
                            if len(statement_captions) == 1:
                                date_text, (caption_year, caption_month, caption_day) = (
                                    statement_captions.pop()
                                )
                                table.quality.extraction_parameters.update(
                                    statement_period_end=(
                                        f"{caption_year}-{int(caption_month):02d}-{int(caption_day):02d}"
                                    ),
                                    statement_period_text=date_text,
                                )
                    else:
                        # 已核对的管理层摘要仍可分类，但正文描述不能取得主表资格。
                        table.title = text
                        table.source_authority = "mda"
    # 标签列由真实数据行的文字分布确定，避免固定 col0 丢失保险表标签。
    counts: Counter[int] = Counter()
    for row in table.grid:
        for col, cell in enumerate(row):
            if cell and re.search(r"[\u3400-\u9fff]", cell) and parse_number(cell) is None:
                counts[col] += 1
    if statement_top is not None:
        amount_row_labels: Counter[int] = Counter()
        for row in table.grid:
            if sum(parse_number(cell) is not None for cell in row) < 2:
                continue
            label_column = next(
                (
                    col
                    for col, cell in enumerate(row)
                    if cell and re.search(r"[\u3400-\u9fff]", cell)
                ),
                None,
            )
            if label_column is not None:
                amount_row_labels[label_column] += 1
        counts = amount_row_labels or counts
    if counts:
        table.label_column = counts.most_common(1)[0][0]
    table.numeric_column_edges = _text_column_edges(table, lines)
    edges = column_edges(table)
    note_columns = {
        col
        for row in table.grid[:8]
        for col, cell in enumerate(row)
        if cell and "附注" in cell and not _DATE.search(cell)
    }
    edges = {col: edge for col, edge in edges.items() if col not in note_columns}
    data_top = min(
        (
            box.y0
            for (row, col), box in table.cell_bboxes.items()
            if (cell := table.grid[row][col]) is not None
            and cell
            and (value := parse_number(cell)) is not None
            and abs(value) >= 1000
            and _YEAR_TOKEN.fullmatch(cell.strip()) is None
            and re.search(r"\d\s+\d", cell) is None
            and col > table.label_column
        ),
        default=bbox.y0 + 150,
    )
    date_lines = []
    for text, box in lines:
        if not bbox.y0 - 20 <= box.y0 < data_top:
            continue
        matches = list(_DATE.finditer(text))
        if len(matches) == 1:
            date_lines.append((text, box))
        elif len(matches) == 2 and words:
            date_lines.extend(_joined_year_end_columns(text, box, words))
    # 列头在同一水平线上至少有两个年份；单独的财年日期/运行页眉不提供列位置。
    date_lines = [
        (text, box)
        for text, box in date_lines
        if sum(abs(other.y0 - box.y0) <= 3 for _, other in date_lines) >= 2
    ]
    caption = None
    if statement_top is not None and date_lines and not table.context_error:
        suffix = "年12月31日" if (table.title or "").endswith("资产负债表") else "年度"
        column_top = min(box.y0 for _, box in date_lines)
        captions = {
            label
            for text, box in lines
            if statement_top <= box.y0
            and box.y1 <= column_top
            and re.fullmatch(rf"(?:19|20)\d{{2}}{suffix}", label := "".join(text.split()))
        }
        if len(captions) == 1:
            caption = captions.pop()
    candidates: dict[int, set[str]] = {}
    for text, box in date_lines:
        matches = list(_DATE.finditer(text))
        if len(matches) != 1 or not edges:
            continue
        col = min(edges, key=lambda key: abs(edges[key] - box.x1))
        if col <= table.label_column or abs(edges[col] - box.x1) > 50:
            continue
        label = re.sub(r"\s+", "", matches[0].group(0))
        if caption is not None and label in {caption[:4], f"{caption[:4]}年"}:
            # 仅补同年列；比较年不借用当年的年度声明。
            label = caption
        if re.fullmatch(r"(?:19|20)\d{2}年?", label):
            # 年份与月日分两行的列头：只拼同一金额列上方、紧邻下方的唯一月日。
            # 不继承报表总日期，不按年末猜测，不跨列借用其他日期。
            month_days = {
                re.sub(r"\s+", "", md_text)
                for md_text, md_box in lines
                if re.fullmatch(r"\s*\d{1,2}\s*月\s*\d{1,2}\s*日\s*", md_text)
                and box.y1 <= md_box.y0 <= box.y1 + 24
                and abs((box.x0 + box.x1) / 2 - (md_box.x0 + md_box.x1) / 2) <= 16
                and min(box.x1, md_box.x1) > max(box.x0, md_box.x0)
            }
            if len(month_days) == 1:
                label += next(iter(month_days))
            elif not month_days and _YEAR_TOKEN.fullmatch(label) and not table.context_error:
                # Rubrik/SentinelOne 的共同英文月日标题位于网格外或被切到其他列。
                # 保留原文声明供 periods 同时验证日期与年度长度，不按财年猜日期。
                is_balance = table.statement_kind is StatementKind.BALANCE_SHEET or bool(
                    re.search(
                        r"balance\s+sheets?|financial\s+position|资产负债表",
                        table.title or "",
                        re.I,
                    )
                )
                heading = _annual_heading_for_year(box, date_lines, lines, allow_instant=is_balance)
                if heading is not None:
                    label = f"{heading} {label}"
        candidates.setdefault(col, set()).add(label)
    # 重复的报表日期不压过真正的列头；有歧义时不生成位置提示。
    verified_inline_dates = dict(table.period_labels)
    table.period_labels = {
        col: next(iter(values)) for col, values in candidates.items() if len(values) == 1
    }
    # $ 和金额在不同行可占不同网格列；原页右边缘唯一重合才共享期间，不能按索引借年。
    anchored = dict(table.period_labels)
    for col, edge in edges.items():
        labels = {label for origin, label in anchored.items() if abs(edge - edges[origin]) <= 2}
        if len(labels) == 1:
            table.period_labels[col] = next(iter(labels))
    native_header = _native_statement_header(table, bbox, lines, edges, data_top, statement_top)
    if native_header and (
        not table.period_labels
        or all(table.period_labels.get(col, label) == label for col, label in native_header.items())
    ):
        table.period_labels.update(native_header)
    # Native grid labels come from an explicit month/day on the same physical
    # line as the mapped year, even when generic heading detection sees only a year.
    for col, label in verified_inline_dates.items():
        if col not in table.period_labels or _YEAR_TOKEN.fullmatch(table.period_labels[col]):
            table.period_labels[col] = label
    hint_top = max(bbox.y0 - 90, statement_top) if statement_top is not None else bbox.y0 - 90
    hint_lines = [text for text, box in lines if hint_top <= box.y0 < data_top]
    if _PERCENTAGE_TABLE.search(" ".join(hint_lines)) or any(
        _PERCENTAGE_UNIT.fullmatch(text) for text in hint_lines
    ):
        percentage_error = "PDF 百分比表不能作为货币金额来源"
        if table.context_error and percentage_error not in table.context_error:
            table.context_error += "; " + percentage_error
        elif not table.context_error:
            table.context_error = percentage_error
        _logger.warning(
            "pdf_percentage_table_rejected",
            extra={"table_ordinal": table.ordinal, "page_no": table.page_no},
        )
    for text in hint_lines:
        unit, scale = detect_unit_scale(text)
        if unit is not None:
            table.unit, table.scale = unit, scale
            table.unit_source = "table"
    # Choose the nearest explicit currency line above the table. A report-wide
    # HKD declaration can share this heading area with a table-specific USD hint;
    # searching the concatenated text would choose by pattern priority instead
    # of proximity and could overwrite the table's local caliber.
    currency_hints = [
        (box.y0, currency)
        for text, box in lines
        if hint_top <= box.y0 < data_top
        if (currency := detect_explicit_currency(text)) is not None
    ]
    if currency_hints:
        nearest_y = max(y0 for y0, _currency in currency_hints)
        nearest_currencies = {
            currency for y0, currency in currency_hints if abs(y0 - nearest_y) <= 3
        }
        table.currency = next(iter(nearest_currencies)) if len(nearest_currencies) == 1 else None
    if statement_top is not None:
        declarations = [
            declaration
            for text in hint_lines
            if (declaration := chinese_amount_declaration(text)) is not None
        ]
        currencies = set().union(*(item[0] for item in declarations))
        scales = set().union(*(item[1] for item in declarations))
        if "unknown" in currencies or len(currencies) > 1 or len(scales) > 1:
            table.context_error = table.context_error or "PDF 主表币种或金额倍率无法唯一绑定"
