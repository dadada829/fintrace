"""Fail-closed coverage audit of a digest-bound native annual statement.

Only supported native table layouts can produce a complete coverage certificate.
The receipt carries original-source witnesses for engineering review.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from hashlib import sha256
from itertools import pairwise
from typing import TypeAlias

import pymupdf

from app.facts.pdf_guard import canonical_label
from app.ingest.normalize import (
    CN_ACCOUNTING_YEAR,
    CN_INDEXED_NOTE_REFERENCE,
    chinese_amount_declaration,
    normalize_text,
    parse_number,
)
from app.ingest.pdf_context import (
    PDF_GLOSSARY_UNIT_LABEL,
    CurrencyNote,
    pdf_currency_notes,
    pdf_glossary_defines_cny,
)
from app.ingest.pdf_labels import is_split_equity_total_start, split_equity_total_label
from app.ingest.statements import chinese_scoped_statement_title, chinese_statement_continuation
from app.rag.original_pdf import (
    ASharePresentation,
    OriginalPdfRegion,
    PdfTextBlock,
    read_a_share_presentation,
)
from app.rag.original_source import OriginalSourceDigestError, require_source_digest

Box: TypeAlias = tuple[float, float, float, float]
_TITLES = {
    "balance_sheet": "合并资产负债表",
    "income_statement": "合并利润表",
    "cash_flow": "合并现金流量表",
}
_CLOSINGS = {
    "balance_sheet": re.compile(
        r"负债[及和](?:所有者权益|股东权益)(?:\(或(?:所有者权益|股东权益)\))?总计"
    ),
    "cash_flow": re.compile(r"[期年]末现金[及和]现金等价物余额"),
    "income_statement": re.compile(r"(?:\(二\))?稀释每股收益(?:\((?:人民币)?元/股\))?"),
}
_SECTION = re.compile(
    r"(?:[一二三四五六七八九十\d]+[、.])?(?:财务报表附注|(?:合并|母公司)(?:股东|所有者)权益变动表)"
)
_DATE = re.compile(r"((?:19|20)\d{2})年12月31日")
_OPENING_DATE = re.compile(r"((?:19|20)\d{2})年0?1月0?1日")
_RESTATEMENT_QUESTION = "公司是否需追溯调整或重述以前年度会计数据"
_RESTATEMENT_DECLARATION = re.compile(
    r"公司未因会计政策变更及会计差错更正等追溯调整或重述以前年度会计数据[。.]?"
)
_FINANCIAL_SUMMARY = re.compile(r"(?:[一二三四五六七八九十]+、)?主要会计数据和财务指标")
_NO_RESTATEMENT = re.compile(r"□是[☑✓√\uf052]否")
_POLICY_CHANGE = re.compile(r"(?:\(\d+\)|\d+[、.])?重要会计政策变更")
_ESTIMATE_CHANGE = re.compile(r"(?:\(\d+\)|\d+[、.])?重要会计估计变更")
_POLICY_EFFECT_HEADER = ("会计政策变更的内容和原因", "受重要影响的报表项目名称", "影响金额")
_OPENING_ADJUSTMENT = re.compile(r"首次执行.{0,30}调整.{0,20}年初财务报表相关项目")
_OPENING_ADJUSTMENT_EXPLANATION = re.compile(
    r"(?:\(\d+\)[.]?)?(?:19|20)\d{2}年起首次执行新会计准则或准则解释等涉及"
    r"调整首次执行当年年初的财务报表"
)
_OPENING_AMOUNT_ADJUSTMENT = re.compile(
    r"(?:调整|重述)(?:了)?(?:合并)?(?:年初|期初)(?:未分配利润|资产|负债|余额)"
    r"[^。.;；]{0,24}?(?P<amount>[+-]?\d[0-9,]*(?:\.\d+)?)(?=[万亿]?元)"
)
_OPENING_ADJUSTMENT_QUESTION = re.compile(
    r"(?:\(\d+\)|\d+[、.])?(?:(?P<year>(?:19|20)\d{2})年起)?"
    r"首次执行新会计准则调整(?:首次执行)?当年年初财务报表相关项目(?:情况)?"
)
_NOT_APPLICABLE = re.compile(r"□适用[☑✓√\uf052]不适用")
_ANNUAL = re.compile(r"((?:19|20)\d{2})年度")
_ANNUAL_YEAR = re.compile(r"((?:19|20)\d{2})年")
_CALENDAR = re.compile(r"(?:截至)?((?:19|20)\d{2})年(?:1[-—–至]12月|12月31日止(?:的)?年度)")
_NOTE_HEADER = re.compile(r"注|附注(?:[一二三四五六七八九十百]+|[0-9]+)?")
_NOTE_REFERENCE = re.compile(
    rf"\([一二三四五六七八九十百]+\)|{CN_INDEXED_NOTE_REFERENCE.pattern}"
    r"|[一二三四五六七八九十百]+、[0-9]+"
)
_GLOSSARY_HEADER = ("释义项", "指", "释义内容")
_GLOSSARY_CONTINUATION_PAGES = 3
_CURRENCY_UNITS = re.compile(PDF_GLOSSARY_UNIT_LABEL)
_CURRENCY_DEFAULT = re.compile(r"若无特别说明[,，]均以人民币为度量货币[。.]?")
_REPORT_SECTION = re.compile(r"第[一二三四五六七八九十\d]+节")
_REPORT_PERIOD_LABEL = r"报告期(?:内)?(?:[、,，](?:本报告期|本期|本年度?))*"
_REPORT_PERIOD_KEY = rf"{_REPORT_PERIOD_LABEL}指"
_REPORT_PERIOD_START = re.compile(rf"{_REPORT_PERIOD_KEY}(?:截至)?(?:19|20)[0-9]{{2}}年")
_REPORT_PERIOD_BLOCK = re.compile(rf"^{_REPORT_PERIOD_LABEL}\n指\n", re.MULTILINE)
_REPORT_YEAR_LABEL = re.compile(rf"{_REPORT_PERIOD_KEY}{_ANNUAL.pattern}[。.]?")
_REPORT_PERIOD = re.compile(
    rf"{_REPORT_PERIOD_KEY}(?P<year>(?:19|20)[0-9]{{2}})年"
    r"(?:0?1月0?1日(?:至|到|-{1,2}|[—–]{1,2})(?:(?P=year)年)?12月31日"
    r"|度?0?1月?[-—–至]12月)(?:[,，、](?P=year)年度)?[。.]?"
)
_REPORT_TRAILING_YEAR = re.compile(
    rf"{_REPORT_PERIOD_KEY}截至(?P<year>(?:19|20)[0-9]{{2}})年12月31日止的12个月[。.]?"
)
_PAGE_NO = re.compile(r"([1-9][0-9]{0,3}|0[0-9]{2})(?:[/／]([1-9][0-9]{0,3}))?")
_CHINESE_PAGE_NO = re.compile(r"第([1-9][0-9]{0,3})页共([1-9][0-9]{0,3})页")
_PAREN_ANNUAL_TITLE = re.compile(
    r"[\u3400-\u9fff]{1,40}\([\u3400-\u9fff]{1,20}\)[\u3400-\u9fff]{1,40}"
    r"(?:19|20)\d{2}年年度报告(?:全文)?"
)
_ANNUAL_HEADER_LABEL = re.compile(r"((?:19|20)\d{2})年年度报告(?:全文)?")
_SHORT_ANNUAL_HEADER = re.compile(rf"(?:本?公司|本集团){_ANNUAL_HEADER_LABEL.pattern}")
_CHINESE_ANNUAL_TITLE = re.compile(r"([一二][〇零一二三四五六七八九]{3})年度报告(?:全文)?")
_CHINESE_YEAR_DIGITS = str.maketrans("〇零一二三四五六七八九", "00123456789")
_HEADER_COMPANY_NAME = re.compile(r"[\u3400-\u9fff]{3,40}(?:有限公司|有限责任公司)")
_ACCOUNTING_GROUP_YEAR = re.compile(r"(?:(?:本集团|本公司及本集团)(?:的)?)?会计年度")
_ACCOUNTING_INTERIM_INTRO = re.compile(
    r"本集团的会计期间分为年度和中期[,，]会计中期指短于一个完整的会计年度的报告期间[。.]"
)
_ACCOUNTING_YEAR_DATES = re.compile(
    rf"{_ACCOUNTING_GROUP_YEAR.pattern}自公历([0-9]{{1,2}})月([0-9]{{1,2}})日起"
    r"至([0-9]{1,2})月([0-9]{1,2})日止[。.]?"
)
_CALENDAR_DATES = r"公历(\d{1,2})月(\d{1,2})日(?:起)?至(\d{1,2})月(\d{1,2})日"
_PARENT_ACCOUNTING_CALENDAR = re.compile(
    rf"(?:本公司(?:会计年度)?自{_CALENDAR_DATES}止(?:为一个会计年度)?"
    rf"|本公司的会计期间为{_CALENDAR_DATES}"
    rf"|自{_CALENDAR_DATES}止为一个会计年度)[。.]?"
)
_NOTES_NUMBERING = r"(?:[0-9]+|[一二三四五六七八九十]+)[、.]"
_ACCOUNTING_POLICIES = re.compile(
    rf"(?:{_NOTES_NUMBERING})?(?:公司)?重要会计政策(?:及|和|与|、)会计估计"
)
_OPENING_POLICY_SECTION = re.compile(rf"{_ACCOUNTING_POLICIES.pattern}变更")
_ACCOUNTING_SUBSECTION = re.compile(rf"{_NOTES_NUMBERING}[\u3400-\u9fff]{{2,30}}")
_CONSOLIDATION_POLICY = re.compile(rf"{_NOTES_NUMBERING}控制的判断标准和合并财务报表的编制方法")
_CONSOLIDATION_PROCEDURE = re.compile(
    rf"(?:\(\d+\)|{_NOTES_NUMBERING})(?:合并程序|合并财务报表的编制方法)"
)
_SAME_GROUP_PERIOD = re.compile(
    r"所有纳入合并财务报表合并范围的子公司所采用的会计政策[,，、]会计期间与本公司一致[,，]"
    r"如子公司采用的会计政策[,，、]会计期间与本公司不一致的[,，]在编制合并财务报表时[,，]"
    r"按本公司的会计政策[,，、]会计期间进行必要的调整[。.]"
)
_GROUP_PERIOD_ADJUSTMENT = re.compile(
    r"在编制合并财务报表时[,，]子公司与本公司采用的会计政策或会计期间不一致的[,，]"
    r"按照本公司的会计政策和会计期间对子公司财务报表进行必要的调整[。.]"
)
_CONSOLIDATION_BASE = "本公司以自身和子公司的财务报表为基础,根据其他有关资料,编制合并财务报表。"
_UNIFORM_GROUP_PERIOD = (
    "本公司编制合并财务报表,将整个企业集团视为一个会计主体,依据相关企业会计准则的确认、"
    "计量和列报要求,按照统一的会计政策和会计期间,反映企业集团整体财务状况、经营成果和现金流量。"
)
_ACCOUNTING_PERIOD = re.compile(rf"(?:{_NOTES_NUMBERING})?会计期间")
_MAJOR_NOTE_NUMBERING = r"[一二三四五六七八九十]+[、.]"
_MAJOR_NOTE_SECTION = re.compile(rf"{_MAJOR_NOTE_NUMBERING}[\u3400-\u9fff]{{2,30}}")
_GROUP_NOTES_SECTION = re.compile(rf"{_MAJOR_NOTE_NUMBERING}合并财务报表项目注释")
_NOTE_REVENUE_TITLE = re.compile(rf"{_NOTES_NUMBERING}营业收入和营业成本")
_NOTE_YUAN_UNIT = re.compile(r"财务附注中报表的单位为[:：]元[。.]?")
_FX_POLICY = re.compile(rf"{_NOTES_NUMBERING}外币业务和外币报表折算")
_FX_BOOKS = re.compile(
    r"(?:外币业务采用交易发生日的即期汇率作为折算汇率将外币金额折合成"
    r"|外币交易在初始确认时[,，]采用交易发生日的即期汇率折算为"
    r"|外币业务交易在初始确认时[,，]采用交易发生日的即期汇率作为折算汇率折合成)"
    r"(?P<currency>人民币|美元|港币|港元|欧元)(?:记账|金额)[。.]"
)
_FX_BOOKS_SUBSECTION = re.compile(r"\(\d+\)外币交易时折算汇率的确定方法")
_FX_FUNCTIONAL_BOOKS = re.compile(
    r"本公司外币交易(?:在)?初始确认时[,]?采用交易发生日的即期汇率"
    r"(?:或采用按照系统合理的方法确定的、与交易发生日即期汇率近似的汇率"
    r"(?:\(以下简称即期汇率的近似汇率\))?)?折算为记账本位币[。.]"
)
_FX_CLOSING_SUBSECTION = re.compile(r"\(\d+\)资产负债表日外币货币性项目的折算方法")
_FX_CLOSING_RATE = re.compile(
    r"在资产负债表日[,，]?对于外币货币性项目[,，]?采用资产负债表日的即期汇率折算[。.]"
)
_FX_STATEMENTS = re.compile(r"(?:\(\d+\)|\d+[.、])外币(?:财务)?报表(?:的)?折算(?:方法)?")
_FX_NOTE = re.compile(rf"{_NOTES_NUMBERING}外币货币性项目")
_FX_TABLE = ("项目", "期末外币余额", "折算汇率", "期末折算人民币余额")
_FX_RATE = re.compile(r"[0-9]+\.[0-9]{3,8}")
_FUNCTIONAL_CURRENCY_HEADING = re.compile(rf"{_NOTES_NUMBERING}记账本位币")
_EXPLICIT_PRESENTATION_CURRENCY = re.compile(
    r"(?:本)?(?:公司|集团)以(?P<functional>[\u3400-\u9fff]{1,8})为记账本位币[,，]"
    r"编制(?:合并)?财务报表采用的货币为(?P<reported>[\u3400-\u9fff]{1,8})[。.]"
)
_AUDIT_SCOPE = re.compile(
    r"我们审计了(?P<issuer>[\u3400-\u9fff]{3,40}有限公司)"
    r"(?:\(以下简称(?P<quote>\"?)(?P<alias>[\u3400-\u9fff]{2,20})(?P=quote)\))?(?:的)?"
    r"财务报表[,，]包括(?P<year>(?:19|20)\d{2})年12月31日的合并及(?:母)?公司资产负债表[,，]"
    r"(?P=year)年度的(?:合并及母公司利润表、合并及母公司现金流量表、"
    r"合并及母公司(?:所有者|股东)权益变动表|合并及公司利润表、股东权益变动表和现金流量表)"
    r"[,，]?以及相关财务报表附注[。.]"
)
_AUDIT_REVENUE = re.compile(
    r"(?P<year>(?:19|20)\d{2})年度[,，](?P<issuer>[\u3400-\u9fff]{2,40})的主营业务收入为"
    r"(?P<currency>人民币|美元|港元|港币|欧元)(?P<amount>[0-9,]+\.\d{2})元[。.]"
)
_MONEY = re.compile(
    r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)"
)
_SPLIT_PROFIT_TOTAL = re.compile(rf"(?:{_NOTES_NUMBERING})?利润总额\(亏损总额以[“\"][－-][”\"]")
_MAX_PDF_PAGES = 600
_MAX_STATEMENT_PAGES = 5
_MAX_UNDERLINED_PAGES = 7
_MAX_ROWS = 320
_STATEMENT_NOTES_FOOTER = re.compile(
    r"(?:后附(?:的)?财务报表附注|刊载于第\d+页至第\d+页的财务报表附注)"
    r"为本财务报表的组成部分[。.]?"
)
_UNDERLINED_RUNNING_TITLE = re.compile(
    r"[\u3400-\u9fff]{3,40}(?:19|20)\d{2}年(?:年)?度报告(?:全文)?"
)
_AMOUNT_THRESHOLD_NOTE = re.compile(r"\*金额少于人民币[0-9]+(?:\.[0-9]+)?(?:万)?元[。.]?")
_NOTE_INDEX = re.compile(
    rf"(?:{_NOTE_REFERENCE.pattern}|[一二三四五六七八九十]+|[0-9]{{1,3}}[A-Z]?)(?:\([0-9]+\))?"
)
_UNDERLINED_BALANCE_LABEL = re.compile(
    r"资产|负债|股东权益|所有者权益|负债和(?:股东权益|所有者权益)"
)
_STATEMENT_SUPPLEMENT_NOTICE = re.compile(
    r"注[:：]财务报表附注中标记为#号的部分为遵循香港《公司条例》和"
    r"(?:《香港联合交易所有限公司证券上市规则》|《香港联合交易所上市规则》"
    r"|香港联合交易所《上市规则》)所作的补充披露[。.]"
)
_PER_SHARE_AMOUNT = re.compile(r"人民币[+-]?\d+(?:\.\d+)?元")
_BASIC_AND_DILUTED = re.compile(r"基本及稀释每股收益\((?:人民币)?元(?:/股)?\)")
_BOARD_APPROVAL = re.compile(
    r"(?:此|本)财务报表已于(?:19|20)\d{2}年\d{1,2}月\d{1,2}日获董事会批准[。.]"
)
_WRAPPED_LABEL_TAIL = re.compile(
    r"(?:的)?(?:税后净额(?:合计)?|收到的现金|支付的现金|现金净额|净额)"
)
_COMMON_CONTROL_RESTATEMENT = re.compile(
    r"注[:：]本集团在(?P<year>(?:19|20)\d{2})年发生同一控制下企业合并[,，]"
    r"被合并方[\u3400-\u9fff]{2,45}(?:\(以下简称\"[\u3400-\u9fff]{2,18}\"\))?"
    r"在合并前实现的净(?:利润|亏损)为人民币[0-9,.]+(?:百万元|万元|元)[,，]"
    r"(?:19|20)\d{2}年[\u3400-\u9fff]{2,18}产生的净(?:利润|亏损)"
    r"为人民币[0-9,.]+(?:百万元|万元|元)[。.]"
)


@dataclass(frozen=True)
class AmountWitness:
    page: int
    bbox: Box
    raw: str
    # Audit evidence only; no answer slot or Fact is emitted.
    yuan: Decimal


@dataclass(frozen=True)
class AuditDecision:
    status: str
    cells: tuple[AmountWitness, ...] = ()
    label_fragments: tuple[OriginalPdfRegion, ...] = ()


@dataclass(frozen=True)
class AuditRow:
    page: int
    label: str
    cells: tuple[AmountWitness | None, AmountWitness | None]
    label_fragments: tuple[OriginalPdfRegion, ...] = ()


@dataclass(frozen=True)
class SeparatedTitleWitness:
    separator: Box
    title: tuple[OriginalPdfRegion, ...]
    page_size: tuple[float, float]

    def match_key(self) -> tuple:
        return (
            tuple(round(v, 1) for v in (*self.page_size, *self.separator)),
            tuple(
                (_compact(region.quote), tuple(round(v, 1) for v in region.bbox))
                for region in self.title
            ),
        )

    def matches_title(self, other: SeparatedTitleWitness) -> bool:
        if len(self.title) != len(other.title):
            return False
        return (
            all(abs(a - b) <= 1 for a, b in zip(self.page_size, other.page_size, strict=True))
            and all(abs(a - b) <= 1 for a, b in zip(self.separator, other.separator, strict=True))
            and all(
                _compact(left.quote) == _compact(right.quote)
                and all(abs(a - b) <= 1 for a, b in zip(left.bbox, right.bbox, strict=True))
                for left, right in zip(self.title, other.title, strict=True)
            )
        )


@dataclass(frozen=True)
class ImageHeaderWitness:
    page: int
    bbox: Box
    image_digest: str
    rendered_sha256: str
    separator: Box
    title: tuple[OriginalPdfRegion, ...]
    page_size: tuple[float, float]

    def match_key(self) -> tuple:
        return (
            self.image_digest,
            self.rendered_sha256,
            tuple(round(v, 1) for v in self.bbox),
            SeparatedTitleWitness(self.separator, self.title, self.page_size).match_key(),
        )


@dataclass(frozen=True)
class CoveredStatement:
    digest: str
    kind: str
    heading: OriginalPdfRegion
    next_boundary: OriginalPdfRegion
    closing_page: int
    headers: tuple[str, str]
    years: tuple[int, int]
    scale: int
    period_witness: OriginalPdfRegion
    currency_witness: OriginalPdfRegion
    grid_pages: tuple[int, ...]
    footer_witnesses: tuple[tuple[OriginalPdfRegion, ...], ...]
    common_control_note: tuple[OriginalPdfRegion, ...]
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...]
    rows: tuple[AuditRow, ...]
    running_title_witnesses: tuple[OriginalPdfRegion, ...] = ()
    image_header_witnesses: tuple[ImageHeaderWitness, ...] = ()
    separated_title_witnesses: tuple[SeparatedTitleWitness, ...] = ()
    continuation_witnesses: tuple[OriginalPdfRegion, ...] = ()
    period_report_title_witness: OriginalPdfRegion | None = None
    opening_balance_witnesses: tuple[OriginalPdfRegion, ...] = ()
    currency_support: tuple[OriginalPdfRegion, ...] = ()
    opening_comparison_blocked: bool = False
    restated_comparison: bool = False
    period_support: tuple[OriginalPdfRegion, ...] = ()

    def inspect(self, aliases: Sequence[str], year: int) -> AuditDecision:
        if year not in self.years:
            return AuditDecision("period_outside_columns")
        if self.opening_comparison_blocked and year == self.years[1]:
            return AuditDecision("unproven_opening_balance_equivalence")
        if self.restated_comparison and year == self.years[1]:
            return AuditDecision("comparative_period_restated")
        # Exact row semantics: never infer from a substring, amount or rank.
        accepted = {_metric_label(x) for x in aliases}
        rows = [row for row in self.rows if _metric_label(row.label) in accepted]
        column = self.years.index(year)
        cells = tuple(cell for row in rows if (cell := row.cells[column]) is not None)
        if len(rows) > 1:
            # Two printed rows are not one physical cell, even for equal values.
            return AuditDecision(
                "conflicting_amounts"
                if len({c.yuan for c in cells}) > 1
                else "multiple_source_rows",
                cells,
            )
        if not rows:
            return AuditDecision("metric_not_printed")
        return (
            AuditDecision("unique_native_cell", cells, rows[0].label_fragments)
            if cells
            else AuditDecision("amount_unresolved")
        )


@dataclass(frozen=True)
class ScanFailure:
    reason: str
    page: int | None = None
    bbox: Box | None = None
    native_quote: str | None = None


# Keep certificates in the PDF worker without retaining the input PDF bytes.
_STATEMENT_CACHE_LIMIT = 16
_statement_cache: OrderedDict[tuple[str, str], CoveredStatement] = OrderedDict()


@dataclass(frozen=True)
class GridRow:
    page: int
    texts: tuple[str, ...]
    boxes: tuple[Box | None, ...]
    tokens: tuple[tuple[tuple[str, Box], ...], ...]
    label_quote: str
    label_bbox: Box | None = None


@dataclass(frozen=True)
class Grid:
    page: int
    bbox: Box
    rows: tuple[GridRow, ...]
    framed_header: bool = False
    underlined_header: bool = False
    paired_header: GridRow | None = None


def _compact(value: str) -> str:
    return "".join(normalize_text(value).split()).replace("（", "(").replace("）", ")")


def _metric_label(label: str) -> str:
    # Only grant prefix normalization to the two standard income rows.
    label = _compact(label)
    if re.fullmatch(r"其中[:：](?:营业收入|营业成本)", label):
        return label[3:]
    if label.startswith(("其中:", "其中：")):
        return label
    return _compact(canonical_label(label))


def _lines(
    page: pymupdf.Page, text_page: pymupdf.TextPage | None = None
) -> tuple[OriginalPdfRegion, ...]:
    if text_page is None:
        text_page = page.get_textpage(flags=pymupdf.TEXTFLAGS_TEXT)
    return tuple(
        sorted(
            (
                OriginalPdfRegion(page.number + 1, tuple(line["bbox"]), value, "line")
                for block in text_page.extractDICT()["blocks"]
                for line in block.get("lines", ())
                if (value := "".join(span["text"] for span in line["spans"]).strip())
            ),
            key=lambda r: r.bbox[1],
        )
    )


@dataclass(frozen=True, slots=True)
class _PageText:
    plain: str
    blocks: Sequence[PdfTextBlock]
    lines: tuple[OriginalPdfRegion, ...]


def _border(line: OriginalPdfRegion) -> str | None:
    return chinese_scoped_statement_title(line.quote) or (
        "other" if _SECTION.fullmatch(_compact(line.quote)) else None
    )


def _inside(box: Box, token: Box) -> bool:
    return (
        box[0] <= (token[0] + token[2]) / 2 < box[2]
        and box[1] <= (token[1] + token[3]) / 2 < box[3]
    )


def _label_and_note_tokens(
    page: pymupdf.Page,
    boxes: tuple[Box | None, ...],
    texts: tuple[str, ...],
    words: Sequence[tuple[str, Box]],
) -> tuple[tuple[tuple[str, Box], ...], ...] | None:
    """Split a native word spanning the ruled label and note columns."""
    label, note = boxes[:2]
    if (
        len(boxes) != 4
        or not label
        or not note
        or not _NOTE_REFERENCE.fullmatch(texts[1])
        or label[1] != note[1]
        or label[3] != note[3]
        or abs(label[2] - note[0]) > 0.5
        or not any(box[0] < label[2] < box[2] for _, box in words)
        or _compact("".join(text for text, _ in words)) != texts[0] + texts[1]
    ):
        return None
    clip = pymupdf.Rect(label[0], label[1], note[2], note[3])
    characters = [
        (char["c"], tuple(char["bbox"]))
        for block in page.get_text("rawdict", clip=clip, flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
        for line in block.get("lines", ())
        for span in line["spans"]
        for char in span["chars"]
        if _compact(char["c"])
    ]
    groups = tuple(
        tuple((char, bbox) for char, bbox in characters if _inside(box, bbox))
        for box in (label, note)
    )
    if sum(map(len, groups)) != len(characters) or any(
        _compact("".join(char for char, _ in group)) != printed
        for group, printed in zip(groups, texts[:2], strict=True)
    ):
        return None
    return groups


def _grid(
    page: pymupdf.Page, low: float, high: float, *, statement: str | None = None
) -> Grid | ScanFailure | None:
    tables = page.find_tables(strategy="lines_strict").tables
    windows = [t for t in tables if t.bbox[1] < high - 1 and t.bbox[3] > low + 1]
    if not windows:
        return _framed_annual_grid(page, low, high)
    inside = all(low - 1 <= table.bbox[1] and table.bbox[3] <= high + 1 for table in windows)
    if inside and statement is not None:
        if all(table.col_count == 2 for table in windows) and (
            recovered := _recover_partial_grid(page, windows, low, high, statement)
        ):
            return recovered
        if len(windows) > 1 and (joined := _join_ruled_sections(page, windows, statement)):
            return joined
    if len(windows) != 1 or not inside:
        return ScanFailure("grid_crosses_or_repeats_within_section", page.number + 1)
    table = windows[0]
    if statement == "balance_sheet" and table.col_count == 6:
        return _paired_balance_grid(page, table)
    if (
        statement is not None
        and table.col_count == 5
        and (grid := _header_only_divider_grid(page, table))
    ):
        return grid
    if any(cell is None for cell in table.rows[0].cells):
        lead = _compact(table.extract()[0][0] or "")
        if lead.startswith("项目"):
            table = _filled_vertical_grid(page, tuple(table.bbox)) or table
    return _read_grid(page, table)


def _header_only_divider_grid(page: pymupdf.Page, table: pymupdf.table.Table) -> Grid | None:
    """Bind a shifted label/notes divider while retaining both original amount columns."""
    if table.row_count < 3 or table.row_count > _MAX_ROWS:
        return None
    raw = [tuple(_compact(value or "") for value in row) for row in table.extract()]
    first = raw[0]
    if first[0] != "项目" or first[2] or not _NOTE_HEADER.fullmatch(first[1]):
        return None
    if table.rows[0].cells[2] is not None or not any(
        row.cells[1] is None and row.cells[2] is not None for row in table.rows[1:]
    ):
        return None
    words = tuple((word[4], tuple(word[:4])) for word in page.get_text("words"))
    rows = []
    for source, texts in zip(table.rows, raw, strict=True):
        label, left_note, right_note, current, prior = source.cells
        if label is None:
            return None
        if current is None and prior is None and left_note is None and right_note is None:
            if any(texts[1:]) or abs(label[2] - table.bbox[2]) > 1:
                return None
            label_words = [(text, box) for text, box in words if _inside(tuple(label), box)]
            if not label_words or _compact("".join(text for text, _ in label_words)) != texts[0]:
                return None
            entry = OriginalPdfRegion(page.number + 1, tuple(label), texts[0], "line")
            rows.append(_merged_grid_row(entry, tuple(label), 4))
            continue
        notes = left_note or right_note
        if notes is None or current is None or prior is None or bool(left_note) == bool(right_note):
            return None
        boxes = (tuple(label), tuple(notes), tuple(current), tuple(prior))
        row = _words_in_row(page, boxes, words)
        if row is None or row.texts != (texts[0], texts[1] + texts[2], *texts[-2:]):
            return None
        rows.append(row)
    return Grid(page.number + 1, tuple(table.bbox), tuple(rows))


_MERGED_SECTION_LABELS = {
    "balance_sheet": re.compile(
        r"(?:(?:非)?流动(?:资产|负债)|(?:所有者权益|股东权益)(?:\(或(?:所有者权益|股东权益)\))?)[:：]"
    ),
    "income_statement": re.compile(
        r"\([一二]\)按(?:经营持续性|所有权归属)分类|[一二三四五六七八九]、每股收益[:：]"
    ),
    "cash_flow": re.compile(r"[一二三]、(?:经营|投资|筹资)活动产生的现金流量[:：]"),
}


def _recover_partial_grid(
    page: pymupdf.Page,
    partials: Sequence[pymupdf.table.Table],
    low: float,
    high: float,
    kind: str,
) -> Grid | None:
    """Use the outer frame for width and retain the strict grid's rows and interior dividers."""
    candidates = [
        table
        for table in page.find_tables(strategy="lines").tables
        if table.bbox[1] < high - 1 and table.bbox[3] > low + 1
    ]
    if len(candidates) != 1 or candidates[0].col_count < 4:
        return None
    left, top, right, bottom = candidates[0].bbox
    if not low - 1 <= top < bottom <= high + 1:
        return None
    if any(
        not (
            left + 8 < partial.bbox[0] < partial.bbox[2] < right - 8
            and top - 2 <= partial.bbox[1] < partial.bbox[3] <= bottom + 2
        )
        for partial in partials
    ):
        return None
    fills = [path["rect"] for path in page.get_drawings() if path["type"] == "f"]
    words = tuple((word[4], tuple(word[:4])) for word in page.get_text("words"))
    rows = []
    for index, partial in enumerate(partials):
        if index:
            gap_start = partials[index - 1].bbox[3]
            gap_end = partial.bbox[1]
            label = _merged_section(page, left, right, gap_start, gap_end, kind, fills)
            if label is None:
                return None
            rows.append(_merged_grid_row(label, (left, gap_start, right, gap_end), 4))
        for raw, physical in zip(partial.extract(), partial.rows, strict=True):
            note, amount = physical.cells
            if note is None or amount is None or abs(note[2] - amount[0]) > 1:
                return None
            if abs(note[1] - amount[1]) > 1 or abs(note[3] - amount[3]) > 1:
                return None
            edges = left, note[0], amount[0], amount[2], right
            boxes = tuple((x0, note[1], x1, note[3]) for x0, x1 in pairwise(edges))
            reconstructed = _words_in_row(page, boxes, words)
            if reconstructed is None or reconstructed.texts[1:3] != tuple(
                _compact(value or "") for value in raw
            ):
                return None
            rows.append(reconstructed)
    if len(rows) > _MAX_ROWS:
        return None
    first_y, last_y = partials[0].bbox[1], partials[-1].bbox[3]
    if any(
        sum(_inside(box, word) for row in rows for box in row.boxes if box is not None) != 1
        for _, word in words
        if first_y < (word[1] + word[3]) / 2 < last_y
    ):
        return None
    return Grid(page.number + 1, (left, first_y, right, last_y), tuple(rows))


def _words_in_row(
    page: pymupdf.Page, boxes: tuple[Box, ...], words: Sequence[tuple[str, Box]]
) -> GridRow | None:
    cells: list[list[tuple[str, Box]]] = [[] for _ in boxes]
    for text, word in words:
        if not boxes[0][1] < (word[1] + word[3]) / 2 < boxes[0][3]:
            continue
        hits = [index for index, box in enumerate(boxes) if _inside(box, word)]
        if len(hits) != 1 or word[0] < boxes[hits[0]][0] - 1 or word[2] > boxes[hits[0]][2] + 1:
            return None
        cells[hits[0]].append((text, word))
    texts = tuple(_compact("".join(token for token, _ in cell)) for cell in cells)
    label_quote = page.get_textbox(pymupdf.Rect(boxes[0])).strip()
    if _compact(label_quote) != texts[0]:
        return None
    tokens = tuple(tuple(group) for group in cells)
    return GridRow(page.number + 1, texts, boxes, tokens, label_quote)


def _merged_section(
    page: pymupdf.Page,
    left: float,
    right: float,
    top: float,
    bottom: float,
    kind: str,
    fills: Sequence[pymupdf.Rect],
) -> OriginalPdfRegion | None:
    if not 5 <= bottom - top <= 50 or not any(
        abs(fill.x0 - left) <= 2
        and abs(fill.x1 - right) <= 2
        and abs(fill.y0 - top) <= 2
        and abs(fill.y1 - bottom) <= 2
        for fill in fills
    ):
        return None
    gap = [line for line in _lines(page) if top < (line.bbox[1] + line.bbox[3]) / 2 < bottom]
    if len(gap) != 1 or not _MERGED_SECTION_LABELS[kind].fullmatch(_compact(gap[0].quote)):
        return None
    return gap[0]


def _merged_grid_row(label: OriginalPdfRegion, bounds: Box, width: int) -> GridRow:
    return GridRow(
        label.page_no,
        (_compact(label.quote), *("",) * (width - 1)),
        (bounds, *(None,) * (width - 1)),
        (((label.quote, label.bbox),), *((),) * (width - 1)),
        label.quote,
        label.bbox,
    )


def _joined_header_row(
    page: pymupdf.Page, table: pymupdf.table.Table, columns: tuple[Box, ...], kind: str
) -> GridRow | None:
    """Read the part of a printed header whose dividers are present only in the body."""
    if table.row_count != 1 or table.col_count >= len(columns):
        return None
    top, bottom = table.bbox[1], table.bbox[3]
    boxes = tuple((box[0], top, box[2], bottom) for box in columns)
    words = tuple((word[4], tuple(word[:4])) for word in page.get_text("words"))
    row = _words_in_row(page, boxes, words)
    if row is None:
        return None
    texts = row.texts
    period = _DATE if kind == "balance_sheet" else _ANNUAL
    if (
        texts[0] != "项目"
        or (len(texts) == 4 and not _NOTE_HEADER.fullmatch(texts[1]))
        or not all(period.fullmatch(text) for text in texts[-2:])
    ):
        return None
    printed = [
        (_compact(v or ""), box)
        for v, box in zip(
            table.extract()[0],
            table.rows[0].cells,
            strict=True,
        )
        if box is not None
    ]
    if not all(
        any(
            label == text and abs(cell[0] - box[0]) <= 2 and abs(cell[2] - box[2]) <= 2
            for text, box in zip(texts, boxes, strict=True)
        )
        for label, cell in printed
    ):
        return None
    return row


def _join_ruled_sections(
    page: pymupdf.Page, windows: Sequence[pymupdf.table.Table], kind: str
) -> Grid | None:
    """Join ruled fragments across one visibly merged, amount-free section row at a time."""
    found_columns = max(table.col_count for table in windows)
    if found_columns not in {3, 4}:
        return None
    complete: list[Grid] = []
    first_data = next((i for i, table in enumerate(windows) if table.col_count == found_columns), 0)
    if first_data > 1:
        return None
    for table in windows[first_data:]:
        fragment = _read_grid(page, table)
        if not isinstance(fragment, Grid) or table.col_count != found_columns:
            return None
        complete.append(fragment)
    columns = next(
        (tuple(box for box in row.boxes if box) for row in complete[0].rows if all(row.boxes)), ()
    )
    if len(columns) != found_columns or any(
        abs(cell[0] - column[0]) > 2 or abs(cell[2] - column[2]) > 2
        for fragment in complete
        for row in fragment.rows
        for cell, column in zip(row.boxes[-2:], columns[-2:], strict=True)
        if cell
    ):
        return None
    left, right = columns[0][0], columns[-1][2]
    fragments = complete
    if first_data:
        table = windows[0]
        header = _joined_header_row(page, table, columns, kind)
        if header is None:
            return None
        fragments = [
            Grid(complete[0].page, (left, table.bbox[1], right, table.bbox[3]), (header,)),
            *complete,
        ]
    fills = [path["rect"] for path in page.get_drawings() if path["type"] == "f"]
    rows = list(fragments[0].rows)
    for previous, following in pairwise(fragments):
        top, bottom = previous.bbox[3], following.bbox[1]
        label = _merged_section(page, left, right, top, bottom, kind, fills)
        if label is None:
            return None
        if not left <= label.bbox[0] < label.bbox[2] <= columns[0][2] + 3:
            return None
        rows.append(_merged_grid_row(label, (left, top, right, bottom), found_columns))
        rows.extend(following.rows)
    if len(rows) > _MAX_ROWS:
        return None
    return Grid(
        page.number + 1, (left, fragments[0].bbox[1], right, fragments[-1].bbox[3]), tuple(rows)
    )


def _filled_vertical_grid(page: pymupdf.Page, bounds: Box) -> pymupdf.table.Table | None:
    """Recover printed vertical rules encoded as thin filled rectangles."""
    rules = []
    for drawing in page.get_drawings():
        if drawing["type"] != "f":
            continue
        for item in drawing["items"]:
            if item[0] != "re":
                continue
            rect = item[1]
            if 0 < rect.width <= 1 and rect.height >= 8 and _inside(bounds, tuple(rect)):
                x = (rect.x0 + rect.x1) / 2
                rules.append(((x, rect.y0), (x, rect.y1)))
    if not rules:
        return None
    tables = page.find_tables(strategy="lines_strict", add_lines=rules).tables
    matches = [
        table
        for table in tables
        if all(abs(a - b) <= 1 for a, b in zip(table.bbox, bounds, strict=True))
    ]
    return matches[0] if len(matches) == 1 else None


def _framed_annual_grid(page: pymupdf.Page, low: float, high: float) -> Grid | None:
    """Bind an unruled table body to the printed four-column annual header."""
    headers = [
        table
        for table in page.find_tables(strategy="lines").tables
        if low <= table.bbox[1] < table.bbox[3] < high
        and table.row_count == 1
        and table.col_count == 4
    ]
    if len(headers) != 1:
        return None
    header = _read_grid(page, headers[0])
    if not isinstance(header, Grid):
        return None
    first = header.rows[0]
    if (
        first.texts[0] != "项目"
        or not _NOTE_HEADER.fullmatch(first.texts[1])
        or not all(_ANNUAL.fullmatch(label) for label in first.texts[-2:])
        or not all(first.boxes)
    ):
        return None
    x0, top, x1, bottom = header.bbox
    pitch = bottom - top
    if not 12 <= pitch <= 26:
        return None
    words_by_row: dict[int, list[tuple[str, Box]]] = {}
    for word in page.get_text("words"):
        center = (word[1] + word[3]) / 2
        if bottom <= center < high:
            index = int((center - top) / pitch)
            words_by_row.setdefault(index, []).append((word[4], tuple(word[:4])))
    rows = [first]
    row_top = bottom
    for index in range(1, _MAX_ROWS):
        words = words_by_row.get(index)
        if words is None or row_top + pitch > high:
            break
        row = _framed_body_row(page, first, words, row_top, pitch)
        if row is None:
            break  # The statement scan still checks all text outside the grid.
        rows.append(row)
        row_top += pitch
    if not any(any(row.texts[-2:]) for row in rows[1:]):
        return None
    return Grid(header.page, (x0, top, x1, row_top), tuple(rows), framed_header=True)


def _framed_body_row(
    page: pymupdf.Page,
    header: GridRow,
    words: Sequence[tuple[str, Box]],
    top: float,
    pitch: float,
) -> GridRow | None:
    cells: list[list[tuple[str, Box]]] = [[] for _ in header.texts]
    boxes = tuple((box[0], top, box[2], top + pitch) for box in header.boxes if box)
    for value, word in sorted(words, key=lambda pair: pair[1][0]):
        if abs((word[1] + word[3]) / 2 - (top + pitch / 2)) > 2:
            return None
        matches = [i for i, box in enumerate(boxes) if _inside(box, word)]
        if len(matches) != 1:
            return None
        column = matches[0]
        box = boxes[column]
        # A centered indexed note can overhang the narrow note column.
        if column != 1 and (word[0] < box[0] - 1 or word[2] > box[2] + 1):
            return None
        cells[column].append((value, word))
    raw = tuple(" ".join(token for token, _ in cell) for cell in cells)
    texts = tuple(_compact(value) for value in raw)
    if not re.search(r"[\u3400-\u9fff]", texts[0]):
        return None
    if texts[1] and not (
        re.fullmatch(r"[0-9]{1,3}(?:\([0-9]{1,3}\))?", texts[1])
        or _NOTE_REFERENCE.fullmatch(texts[1])
    ):
        return None
    nonempty = [tokens for tokens in cells if tokens]
    if any(left[-1][1][2] > right[0][1][0] for left, right in pairwise(nonempty)):
        return None
    # Reject prose or ambiguous amounts in an amount column. Printed numbers
    # must be single native tokens aligned to the edge of the header cell.
    for box, tokens in zip(boxes[-2:], cells[-2:], strict=True):
        if tokens and (
            len(tokens) != 1
            or not _MONEY.fullmatch(_compact(tokens[0][0]))
            or abs(box[2] - tokens[0][1][2]) > 5
        ):
            return None
    # CJK glyph bounds can overlap adjacent rows. Re-read the middle of the
    # proven row band so the published label citation contains only this row.
    label_bbox = (
        cells[0][0][1][0],
        top + pitch / 4,
        max(word[2] for _, word in cells[0]),
        top + 3 * pitch / 4,
    )
    label_quote = page.get_textbox(pymupdf.Rect(label_bbox)).strip()
    if _compact(label_quote) != texts[0]:
        return None
    return GridRow(
        page.number + 1, texts, boxes, tuple(tuple(cell) for cell in cells), label_quote, label_bbox
    )


def _read_grid(
    page: pymupdf.Page,
    table: pymupdf.table.Table,
    *,
    columns: frozenset[int] = frozenset({3, 4}),
) -> Grid | ScanFailure:
    if table.col_count not in columns or table.row_count > _MAX_ROWS:
        return ScanFailure("unsupported_grid_shape", page.number + 1)
    words = [
        (w[4], tuple(w[:4]))
        for w in page.get_text("words")
        if table.bbox[1] <= (w[1] + w[3]) / 2 < table.bbox[3]
    ]
    # Cell bounds index the vertical centers, but original order still determines the quote.
    by_height = sorted(((box[1] + box[3]) / 2, i) for i, (_, box) in enumerate(words))
    heights = [center for center, _ in by_height]
    # Check every visible token in the grid's full vertical band, including
    # outside its x bounds. An omitted or multiply covered token makes it incomplete.
    tokens_seen: set[int] = set()
    rows = []
    for raw, row in zip(table.extract(), table.rows, strict=True):
        if len(raw) != table.col_count or len(row.cells) != table.col_count:
            return ScanFailure("broken_row_grid", page.number + 1)
        boxes = tuple(tuple(box) if box else None for box in row.cells)
        token_lists = []
        for box in boxes:
            indices = []
            if box is not None:
                start = bisect_left(heights, box[1])
                stop = bisect_left(heights, box[3])
                indices = sorted(i for _, i in by_height[start:stop] if _inside(box, words[i][1]))
            if tokens_seen.intersection(indices):
                return ScanFailure("overlapping_native_cells", page.number + 1)
            tokens_seen.update(indices)
            token_lists.append(tuple(words[i] for i in indices))
        texts = tuple(_compact(x or "") for x in raw)
        mismatches = {
            i
            for i, (parts, value) in enumerate(zip(token_lists, texts, strict=True))
            if _compact("".join(token for token, _ in parts)) != value
        }
        if mismatches:
            split = (
                _label_and_note_tokens(page, boxes, texts, (*token_lists[0], *token_lists[1]))
                if mismatches <= {0, 1}
                else None
            )
            if split is None:
                return ScanFailure("grid_text_differs_from_native_words", page.number + 1)
            token_lists[:2] = split
        rows.append(GridRow(page.number + 1, texts, boxes, tuple(token_lists), raw[0] or ""))
    if len(tokens_seen) != len(words):
        return ScanFailure("uncovered_native_word_in_table_band", page.number + 1)
    return Grid(page.number + 1, tuple(table.bbox), tuple(rows))


def _paired_balance_grid(page: pymupdf.Page, table: pymupdf.table.Table) -> Grid | ScanFailure:
    """Read both complete ruled panels with independently bound date columns."""
    full = _read_grid(page, table, columns=frozenset({6}))
    if isinstance(full, ScanFailure):
        return full
    left: list[GridRow] = []
    right: list[GridRow] = []
    for rows, offset in ((left, 0), (right, 3)):
        for row in full.rows:
            texts = row.texts[offset : offset + 3]
            if not any(texts):
                continue
            boxes = row.boxes[offset : offset + 3]
            if not texts[0] or boxes[0] is None:
                return ScanFailure("unproven_balance_panel_row", row.page)
            label = page.get_textbox(pymupdf.Rect(boxes[0])).strip()
            if _compact(label) != texts[0]:
                return ScanFailure("unproven_balance_panel_row", row.page)
            rows.append(GridRow(row.page, texts, boxes, row.tokens[offset : offset + 3], label))
    if (
        len(left) < 3
        or len(right) < 3
        or left[0].texts != right[0].texts
        or left[0].texts[0] != "项目"
        or not all(_DATE.fullmatch(t) for t in left[0].texts[1:])
        or _compact(left[1].texts[0]).rstrip(":：") != "流动资产"
        or _compact(right[1].texts[0]).rstrip(":：") != "流动负债"
        or _metric_label(left[-1].texts[0]) != "资产总计"
        or not _CLOSINGS["balance_sheet"].fullmatch(_metric_label(right[-1].texts[0]))
        or any(
            (assets := parse_number(a)) is None or assets != parse_number(b)
            for a, b in zip(left[-1].texts[1:], right[-1].texts[1:], strict=True)
        )
    ):
        return ScanFailure("unproven_balance_panels", full.page)
    return replace(full, rows=(*left, *right[1:]), paired_header=right[0])


def _running_title(region: OriginalPdfRegion, page_height: float) -> bool:
    return region.bbox[1] < page_height * 0.085 and bool(
        re.fullmatch(
            rf"(?:[\u3400-\u9fff]{{3,40}}{_ANNUAL_HEADER_LABEL.pattern}"
            rf"|{_ANNUAL_HEADER_LABEL.pattern}{_HEADER_COMPANY_NAME.pattern})",
            _compact(region.quote),
        )
    )


def _parenthesized_running_title(
    lines: Sequence[OriginalPdfRegion], page_height: float, before: float
) -> OriginalPdfRegion | None:
    """Find a single native annual-report title in the margin above the content."""
    titles = [
        region
        for region in lines
        if region.bbox[3] < min(page_height * 0.085, before - 8)
        and _PAREN_ANNUAL_TITLE.fullmatch(_compact(region.quote))
    ]
    return titles[0] if len(titles) == 1 else None


@dataclass(frozen=True)
class _Footer:
    line: OriginalPdfRegion
    number: int
    total: int | None
    anchor_side: str
    anchor_x: float
    page_width: float
    height: float
    chinese_numbering: bool
    caption: OriginalPdfRegion | None


def _footer(page: pymupdf.Page, lines: Sequence[OriginalPdfRegion]) -> _Footer | None:
    """Find the sole isolated page-number-shaped line in the lower margin."""
    review = []
    width, height = page.rect.width, page.rect.height
    for line in lines:
        x0, y0, x1, y1 = line.bbox
        label = _compact(line.quote)
        chinese = _CHINESE_PAGE_NO.fullmatch(label)
        match = chinese or _PAGE_NO.fullmatch(label)
        max_width = width * (0.16 if chinese else 0.12)
        if match is None or y0 < height * 0.89 or y1 > height or x1 - x0 > max_width:
            continue
        number = int(match[1])
        total = int(match[2]) if match[2] else None
        if number == 0 or (total is not None and number > total):
            continue
        center = (x0 + x1) / 2
        if width * 0.35 <= center <= width * 0.65:
            side, edge = "center", center
        elif 0 <= x0 <= width * 0.18:
            side, edge = "left", x0
        elif width * 0.82 <= x1 <= width:
            side, edge = "right", x1
        elif total == page.parent.page_count and number == page.number + 1:
            side, edge = "fixed", center
        else:
            continue
        neighbors = [
            other
            for other in lines
            if other is not line and min(y1, other.bbox[3]) - max(y0, other.bbox[1]) > 2
        ]
        caption = None
        if neighbors:
            if len(neighbors) != 1 or side not in {"left", "right"} or total is not None or chinese:
                continue
            (caption,) = neighbors
            text = _compact(caption.quote)
            gap = caption.bbox[0] - x1 if side == "left" else x0 - caption.bbox[2]
            if not 2 <= gap <= 26 or not re.fullmatch(
                rf"[\u3400-\u9fff]{{4,18}}|ANNUALREPORT(?:19|20)\d{{2}}|{_ANNUAL_HEADER_LABEL.pattern}",
                text,
            ):
                continue
        review.append(
            _Footer(
                line,
                number,
                total,
                side,
                center if caption else edge,
                width,
                height,
                chinese is not None,
                caption,
            )
        )
    return review[0] if len(review) == 1 else None


def _matching_footer_page(
    peer: _Footer,
    current: _Footer,
    offset: int,
    *,
    vertical_tolerance: float = 3,
) -> bool:
    return (
        peer.number - current.number == offset
        and peer.total == current.total
        and peer.chinese_numbering == current.chinese_numbering
        and abs(peer.page_width - current.page_width) <= 2
        and abs(peer.height - current.height) <= 2
        and abs(peer.line.bbox[1] - current.line.bbox[1]) <= vertical_tolerance
        and abs(peer.line.bbox[3] - current.line.bbox[3]) <= vertical_tolerance
        and (peer.caption is None) == (current.caption is None)
    )


def _footer_sequence(footers: Mapping[int, _Footer], page_no: int) -> tuple[OriginalPdfRegion, ...]:
    """Corroborate a fixed anchor or two repeating outer-margin anchors."""
    if page_no not in footers:
        return ()
    for length in (3, 4):
        for start in range(page_no - length + 1, page_no + 1):
            numbers = range(start, start + length)
            if not all(n in footers for n in numbers):
                continue
            pages = tuple(footers[n] for n in numbers)
            first, second = pages[:2]
            if not all(_matching_footer_page(page, first, i) for i, page in enumerate(pages)):
                continue
            anchors: tuple[_Footer, ...]
            if length == 3:
                anchors = (first,)
            elif (first.chinese_numbering or first.caption) and {
                first.anchor_side,
                second.anchor_side,
            } == {"left", "right"}:
                # Four pages prove both sides repeat, with identical numbering and height.
                anchors = (first, second)
            else:
                continue
            if all(
                page.anchor_side == anchors[i % len(anchors)].anchor_side
                and abs(page.anchor_x - anchors[i % len(anchors)].anchor_x) <= 3
                and _matching_footer_caption(page.caption, anchors[i % len(anchors)].caption)
                for i, page in enumerate(pages)
            ):
                return tuple(region for f in pages for region in (f.line, f.caption) if region)
    return ()


def _matching_footer_caption(
    left: OriginalPdfRegion | None, right: OriginalPdfRegion | None
) -> bool:
    if left is None or right is None:
        return left is right
    return _compact(left.quote) == _compact(right.quote) and all(
        abs(a - b) <= 3 for a, b in zip(left.bbox, right.bbox, strict=True)
    )


_SIGNATURE = re.compile(
    r"(?:(?:公司负责人|公司董事长|法定代表人|主管会计工作负责人|会计机构负责人)[:：]"
    r"[\u3400-\u9fff·]{1,8}){1,3}"
)


_SIGNATURE_NAME = r"[\u3400-\u9fff·]{1,8}"
_LATIN_SIGNATURE_NAME = r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ.'’-]{0,39}"
_PRINTED_SIGNATURE_NAME = (
    rf"(?:{_SIGNATURE_NAME}|{_LATIN_SIGNATURE_NAME}(?:\({_SIGNATURE_NAME}\))?)"
)
_COMBINED_SIGNATURE = re.compile(
    rf"(?:公司负责人|公司董事长|法定代表人)[:：]{_PRINTED_SIGNATURE_NAME}"
    rf"主管会计工作负责人[:：]{_PRINTED_SIGNATURE_NAME}"
    rf"(?:总会计师[:：]{_PRINTED_SIGNATURE_NAME})?"
    rf"会计机构负责人[:：]{_PRINTED_SIGNATURE_NAME}"
)
_CLIPPED_LEAD = re.compile(rf"司负责人[:：](?P<name>{_SIGNATURE_NAME})")


def _clipped_signature(
    line: OriginalPdfRegion,
    grid: Grid,
    end: OriginalPdfRegion,
    outside: Sequence[OriginalPdfRegion],
    parent_pages: Mapping[int, Sequence[OriginalPdfRegion]],
) -> tuple[OriginalPdfRegion, ...]:
    """Confirm a missing first glyph via the three printed roles and a same-report peer."""
    if not (
        grid.page == line.page_no == end.page_no
        and _border(end) == "母公司利润表"
        and grid.bbox[3] <= line.bbox[1] <= grid.bbox[3] + 20
        and grid.bbox[0] - 2 <= line.bbox[0] <= grid.bbox[0] + 12
    ):
        return ()
    match = _CLIPPED_LEAD.fullmatch(_compact(line.quote))
    if match is None:
        return ()
    companions = sorted(
        (r for r in outside if abs(r.bbox[1] - line.bbox[1]) <= 2),
        key=lambda r: r.bbox[0],
    )
    if len(companions) != 3 or companions[0] != line:
        return ()
    lead, supervisor, agency = companions
    if not (
        lead.bbox[2] < supervisor.bbox[0]
        and supervisor.bbox[2] < agency.bbox[0]
        and all(r.bbox[3] < end.bbox[1] for r in companions)
        and re.fullmatch(rf"主管会计工作负责人[:：]{_SIGNATURE_NAME}", _compact(supervisor.quote))
        and re.fullmatch(rf"会计机构负责人[:：]{_SIGNATURE_NAME}", _compact(agency.quote))
    ):
        return ()
    # Use the paired parent statement's complete sign-off, not arbitrary names
    # found elsewhere in the document or reconstructed from the damaged line.
    expected = "公" + "".join(_compact(r.quote) for r in companions)
    for pn, lines in parent_pages.items():
        for peer in lines:
            if pn == end.page_no and peer.bbox[1] <= end.bbox[3]:
                continue
            if _border(peer):
                return ()
            if not _compact(peer.quote).startswith("公司负责人"):
                continue
            peer_row = sorted(
                (r for r in lines if abs(r.bbox[1] - peer.bbox[1]) <= 2),
                key=lambda r: r.bbox[0],
            )
            if (
                "".join(_compact(r.quote) for r in peer_row) == expected
                and len(peer_row) == 3
                and all(
                    abs(original.bbox[0] - confirming.bbox[0]) <= 12
                    for original, confirming in zip(companions, peer_row, strict=True)
                )
            ):
                return (*companions, *peer_row)
    return ()


# The two amounts describe the acquiree before consolidation, not group profit.
# Empty printed amount positions are allowed here only to recognize the note;
# they are never converted to financial evidence or zero.
_NOTE_AMOUNT = r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,4})?"
_COMMON_CONTROL_NOTE = re.compile(
    rf"(?:注[:：])?本[期年]发生同一控制下企业合并的[,，]被合并方在合并前实现的净(?:利润|亏损)"
    rf"为(?:[:：]|人民币)(?:{_NOTE_AMOUNT})?元[,，、]上[期年]被合并方实现的净(?:利润|亏损)"
    rf"为(?:[:：]|人民币)(?:{_NOTE_AMOUNT})?元[。.]"
)


def _common_control_note(
    grid: Grid,
    end: OriginalPdfRegion,
    outside: Sequence[OriginalPdfRegion],
    *,
    next_page_top_limit: float | None = None,
) -> tuple[OriginalPdfRegion, ...]:
    """Recognize one complete, adjacent disclosure after a closed income grid."""
    if not (
        _border(end) in {"母公司利润表", "公司利润表"}
        and 0 <= end.page_no - grid.page <= 1
        and _CLOSINGS["income_statement"].fullmatch(_metric_label(grid.rows[-1].texts[0]))
    ):
        return ()
    same_page = next_page_top_limit is None
    start = grid.bbox[3] if same_page else 0
    latest = start + 24 if next_page_top_limit is None else next_page_top_limit
    after = [
        r
        for r in outside
        if r.bbox[1] >= start
        and r.bbox[3] <= (end.bbox[1] if r.page_no == end.page_no else float("inf"))
    ]
    # The note must start immediately below the terminal row, not after a
    # signature, amount line, or another substantive paragraph.
    if not after or after[0].bbox[1] > latest:
        return ()
    parts: list[OriginalPdfRegion] = []
    for line in after[:3]:
        left, top, right, bottom = line.bbox
        # Bordered tables can be inset from the running text margins. Allow a
        # small overhang for this exact disclosure after the terminal row.
        overhang = max(10, (grid.bbox[2] - grid.bbox[0]) * 0.06)
        if not grid.bbox[0] - min(10, overhang) <= left < right <= grid.bbox[2] + overhang:
            break
        if parts:
            previous_top, previous_bottom = parts[-1].bbox[1::2]
            line_height = min(bottom - top, previous_bottom - previous_top)
            if not -3 <= top - previous_bottom <= max(8, min(14, line_height + 2)):
                break
        parts.append(line)
        text = "".join(_compact(part.quote) for part in parts)
        if _COMMON_CONTROL_NOTE.fullmatch(text):
            # Other original text at the same vertical position may not be
            # swallowed in the recognized block (e.g. an adjacent amount).
            if any(
                peer not in parts
                and peer.bbox[1] < bottom
                and peer.bbox[3] > parts[0].bbox[1]
                and not (
                    (peer.bbox[1] + peer.bbox[3]) / 2 > (parts[-1].bbox[1] + bottom) / 2 + 7
                    and (
                        _SIGNATURE.fullmatch(_compact(peer.quote))
                        or _COMBINED_SIGNATURE.fullmatch(_compact(peer.quote))
                    )
                )
                for peer in outside
            ):
                return ()
            return tuple(parts)
    return ()


def _running_header_image(
    page: pymupdf.Page, image: dict, lines: Sequence[OriginalPdfRegion]
) -> tuple[bytes, tuple[float, ...]] | None:
    x0, y0, x1, y1 = image["bbox"]
    if (
        y1 <= page.rect.height * 0.07
        and 0 < x1 - x0 <= page.rect.width * 0.25
        and 0 < y1 - y0 <= page.rect.height * 0.04
        and any(_running_title(r, page.rect.height) for r in lines)
    ):
        return image["digest"], tuple(round(v, 1) for v in image["bbox"])
    return None


def _separator_title(
    lines: Sequence[OriginalPdfRegion], rule: pymupdf.Rect, page_height: float
) -> tuple[OriginalPdfRegion, ...]:
    candidates = [r for r in lines if r.bbox[3] <= rule.y0 and r.bbox[3] >= rule.y0 - 12]
    if len(candidates) == 1:
        (region,) = candidates
        label = _compact(region.quote)
        if (
            _running_title(region, page_height)
            or _PAREN_ANNUAL_TITLE.fullmatch(label)
            or _SHORT_ANNUAL_HEADER.fullmatch(label)
        ):
            return (region,)
        if _ANNUAL_HEADER_LABEL.fullmatch(_compact(region.quote)):
            names = [
                other
                for other in lines
                if _HEADER_COMPANY_NAME.fullmatch(_compact(other.quote))
                and 0 <= region.bbox[1] - other.bbox[3] <= 6
                and abs(region.bbox[2] - other.bbox[2]) <= 3
            ]
            if len(names) == 1:
                return names[0], region
            return (region,)
    if len(candidates) == 2:
        company, title = sorted(candidates, key=lambda r: r.bbox[0])
        if (
            _HEADER_COMPANY_NAME.fullmatch(_compact(company.quote))
            and _ANNUAL_HEADER_LABEL.fullmatch(_compact(title.quote))
            and company.bbox[2] < title.bbox[0]
            and abs(company.bbox[3] - title.bbox[3]) <= 3
        ):
            return company, title
    return ()


def _separated_annual_title(
    page: pymupdf.Page,
    lines: Sequence[OriginalPdfRegion],
    before: float,
) -> SeparatedTitleWitness | None:
    """Locate an annual-report title above a separator outside the content."""
    width, height = page.rect.width, page.rect.height
    separators = []
    for drawing in page.get_drawings():
        rule = drawing["rect"]
        items = drawing["items"]
        if len(items) != 1 or items[0][0] not in {"l", "re"}:
            continue
        filled_strip = items[0][0] == "re" and drawing["type"] == "f"
        margin, gap = (0.105, -0.5) if filled_strip else (0.085, 8)
        ceiling = min(height * margin, before - gap)
        if (
            rule.width >= width * 0.6
            and rule.height <= 2
            and (drawing.get("width") or 0) <= 2
            and 0 < rule.y1 < ceiling
            and (title := _separator_title(lines, rule, height))
        ):
            separators.append((rule, title))
    if len(separators) != 1:
        return None
    ((rule, title),) = separators
    return SeparatedTitleWitness(tuple(rule), title, (width, height))


def _separated_image_headers(
    page: pymupdf.Page,
    images: Sequence[dict],
    header: SeparatedTitleWitness | None,
) -> dict[tuple, ImageHeaderWitness]:
    """Prove small images above a native header separator and the next content."""
    if header is None:
        return {}
    rule = pymupdf.Rect(header.separator)
    width, height = header.page_size
    detached_title = len(header.title) == 1 and _ANNUAL_HEADER_LABEL.fullmatch(
        _compact(header.title[0].quote)
    )
    result = {}
    for item in images:
        box = pymupdf.Rect(item["bbox"])
        image_gap = rule.y0 - box.y1
        vertically_aligned = any(
            min(box.y1, title.bbox[3]) - max(box.y0, title.bbox[1]) > 1 for title in header.title
        )
        if (
            not page.rect.contains(box)
            or not 0 < box.width <= width * (0.40 if detached_title else 0.25)
            or not 0 < box.height <= height * 0.055
            or box.y1 > rule.y0
            or image_gap > (16 if vertically_aligned else 12)
            or box.x0 < rule.x0 - (6 if detached_title else 3)
            or box.x1 > rule.x1 + (6 if detached_title else 3)
            or any(
                (box & pymupdf.Rect(r.bbox)).width > (width * 0.02 if detached_title else 1)
                for r in header.title
            )
        ):
            continue
        rendered = page.get_pixmap(clip=box, alpha=False)
        witness = ImageHeaderWitness(
            page.number + 1,
            (box.x0, box.y0, box.x1, box.y1),
            item["digest"].hex(),
            sha256(rendered.samples).hexdigest(),
            header.separator,
            header.title,
            header.page_size,
        )
        result[witness.match_key()] = witness
    return result


def _facing_page_banner(
    doc: pymupdf.Document,
    page: pymupdf.Page,
    image: dict,
    lines: Sequence[OriginalPdfRegion],
    before: float,
) -> ImageHeaderWitness | None:
    """Corroborate a printed top-margin banner on another same-side page."""
    width, height = page.rect.width, page.rect.height
    box = pymupdf.Rect(image["bbox"])
    if (
        not 0 <= box.y0 <= 2
        or not 0 < box.height <= height * 0.08
        or not 0 < box.width <= width * 0.64
        or box.y1 + 28 > before
        or min(abs(box.x0), abs(box.x1 - width)) > 2
    ):
        return None
    titles = [line for line in lines if _running_title(line, height)]
    if len(titles) != 1:
        return None
    (title,) = titles
    rules = [
        item["rect"]
        for item in page.get_drawings()
        if item["rect"].width >= width * 0.65
        and item["rect"].height <= 2
        and box.y1 + 8 <= item["rect"].y0 <= min(before - 8, height * 0.113)
    ]
    if len(rules) != 1:
        return None
    (rule,) = rules
    bounds = (box.x0, box.y0, box.x1, box.y1)
    rendered = sha256(page.get_pixmap(clip=box, alpha=False).samples).hexdigest()
    for index in (page.number - 2, page.number + 2):
        if not 0 <= index < len(doc):
            continue
        peer = doc[index]
        if peer.rect != page.rect:
            continue
        if not any(
            _compact(line.quote) == _compact(title.quote)
            and all(abs(a - b) <= 2 for a, b in zip(line.bbox, title.bbox, strict=True))
            for line in _lines(peer)
        ):
            continue
        if (
            any(
                item["digest"] == image["digest"] and tuple(item["bbox"]) == bounds
                for item in peer.get_image_info(hashes=True)
            )
            and sha256(peer.get_pixmap(clip=box, alpha=False).samples).hexdigest() == rendered
        ):
            return ImageHeaderWitness(
                page.number + 1,
                bounds,
                image["digest"].hex(),
                rendered,
                tuple(rule),
                (title,),
                (width, height),
            )
    return None


def _preamble(region: OriginalPdfRegion) -> bool:
    text = _compact(region.quote)
    return bool(
        _DATE.fullmatch(text)
        or _CALENDAR.fullmatch(text)
        or _ANNUAL.fullmatch(text)
        or chinese_amount_declaration(region.quote) is not None
        or text.startswith(("编制单位:", "编制单位："))
    )


def _section_masthead(
    section: OriginalPdfRegion, anchor: Sequence[OriginalPdfRegion], width: float, height: float
) -> bool:
    if _compact(section.quote) != "财务报表" or section.bbox[3] > height * 0.115:
        return False
    return any(
        _compact(region.quote) == "财务报表"
        and abs(region.bbox[1] - section.bbox[1]) <= 3
        and abs(region.bbox[3] - section.bbox[3]) <= 3
        and (
            abs(region.bbox[0] - section.bbox[0]) <= 3
            or abs(width - region.bbox[2] - section.bbox[0]) <= 3
        )
        for region in anchor
    )


def _heading_caption(
    page_lines: Sequence[OriginalPdfRegion], title: OriginalPdfRegion, grid: Grid
) -> tuple[OriginalPdfRegion, ...]:
    return tuple(
        line
        for line in page_lines
        if line != title
        and title.bbox[1] < line.bbox[1]
        and (line.bbox[1] + line.bbox[3]) / 2 < grid.bbox[1]
        and _preamble(line)
    )


def _issuer_page_header(
    lines: Sequence[OriginalPdfRegion], heading: OriginalPdfRegion, page_height: float
) -> tuple[OriginalPdfRegion, ...]:
    """Identify a standalone legal issuer and annual date before a statement heading."""
    prefix = [line for line in lines if line.bbox[1] < heading.bbox[1]]
    if heading.bbox[1] > page_height * 0.24:
        return ()
    if len(prefix) == 1:
        (issuer,) = prefix
        return (
            (issuer,)
            if (
                _HEADER_COMPANY_NAME.fullmatch(_compact(issuer.quote))
                and issuer.bbox[3] <= page_height * 0.13
                and 0 <= heading.bbox[1] - issuer.bbox[3] <= 18
            )
            else ()
        )
    if len(prefix) != 2:
        return ()
    issuer, date = prefix
    if (
        not _HEADER_COMPANY_NAME.fullmatch(_compact(issuer.quote))
        or not (_DATE.fullmatch(_compact(date.quote)) or _CALENDAR.fullmatch(_compact(date.quote)))
        or issuer.bbox[3] > page_height * 0.10
        or not 0 <= heading.bbox[1] - date.bbox[3] <= 25
    ):
        return ()
    return issuer, date


def _paired_issuer_page_header(
    anchor: tuple[OriginalPdfRegion, ...], peer: tuple[OriginalPdfRegion, ...]
) -> tuple[OriginalPdfRegion, ...]:
    return (
        peer
        if anchor
        and len(anchor) == len(peer)
        and all(
            _compact(left.quote) == _compact(right.quote)
            and all(
                abs(a - b) <= (6 if len(anchor) == 1 and i in {1, 3} else 3)
                for i, (a, b) in enumerate(zip(left.bbox, right.bbox, strict=True))
            )
            for left, right in zip(anchor, peer, strict=True)
        )
        else ()
    )


_SIGNOFF_ROLES = {"法定代表人", "主管会计工作负责人", "会计机构负责人"}
_SIGNOFF_LEAD = re.compile(
    r"(?:附注为财务报表的组成部分[。.]?|第\d{1,3}页至第\d{1,3}页的财务报表由下列负责人签署[:：])"
)


def _role_signoff(
    grid: Grid, outside: Sequence[OriginalPdfRegion]
) -> tuple[OriginalPdfRegion, ...]:
    leads = [
        line
        for line in outside
        if 0 <= line.bbox[1] - grid.bbox[3] <= 60 and _SIGNOFF_LEAD.fullmatch(_compact(line.quote))
    ]
    if len(leads) not in {1, 2}:
        return ()
    if len(leads) == 2 and (
        _compact(leads[0].quote).rstrip("。.") != "附注为财务报表的组成部分"
        or not _compact(leads[1].quote).endswith(("负责人签署：", "负责人签署:"))
        or not 0 <= leads[1].bbox[1] - leads[0].bbox[3] <= 24
    ):
        return ()
    lead = leads[-1]
    roles = [
        line
        for line in outside
        if _compact(line.quote) in _SIGNOFF_ROLES and 0 < line.bbox[1] - lead.bbox[3] <= 110
    ]
    if (
        len(roles) != 3
        or {_compact(line.quote) for line in roles} != _SIGNOFF_ROLES
        or max(line.bbox[1] for line in roles) - min(line.bbox[1] for line in roles) > 4
    ):
        return ()
    low = min(line.bbox[1] for line in roles)
    names = [
        line for line in outside if line.bbox[1] > lead.bbox[3] and 0 < low - line.bbox[1] <= 32
    ]
    if len(names) not in {1, 3} or not all(
        re.fullmatch(r"[\u3400-\u9fff·]{2,16}", _compact(line.quote)) for line in names
    ):
        return ()
    if len(names) == 1 and (
        names[0].bbox[2] - names[0].bbox[0] < (grid.bbox[2] - grid.bbox[0]) * 0.4
    ):
        return ()
    return *leads, *names, *roles


def _signature_lines_after_grid(
    grid: Grid,
    outside: Sequence[OriginalPdfRegion],
    footer: OriginalPdfRegion,
) -> tuple[OriginalPdfRegion, ...]:
    """Bind the three printed signatory roles to their adjacent signature lines."""
    tail = [r for r in outside if grid.bbox[3] - 1 <= r.bbox[1] < footer.bbox[1]]
    approval: tuple[OriginalPdfRegion, ...] = ()
    if tail and _BOARD_APPROVAL.fullmatch(_compact(tail[0].quote)):
        approval = (tail.pop(0),)
    roles = [
        (region, match)
        for region in tail
        if (
            match := re.fullmatch(
                r"(公司负责人|法定代表人|主管会计工作负责人|会计机构负责人)[:：](_{6,})?",
                _compact(region.quote),
            )
        )
    ]
    expected = {"主管会计工作负责人", "会计机构负责人"}
    role_names = {match[1] for _, match in roles}
    if len(roles) != 3 or not expected < role_names:
        return ()
    accepted: list[OriginalPdfRegion] = []
    for role, match in roles:
        rules = (
            [
                r
                for r in tail
                if re.fullmatch(r"_{6,}", _compact(r.quote))
                and abs(r.bbox[1] - role.bbox[1]) <= 3
                and 0 <= r.bbox[0] - role.bbox[2] <= 80
            ]
            if not match[2]
            else [role]
        )
        if len(rules) != 1:
            return ()
        (rule,) = rules
        names = [
            r
            for r in tail
            if re.fullmatch(_SIGNATURE_NAME, _compact(r.quote))
            and 0 <= r.bbox[1] - rule.bbox[3] <= 12
            and (
                rule.bbox[0] + 36 <= r.bbox[0] < rule.bbox[2]
                if rule == role
                else abs(rule.bbox[0] - r.bbox[0]) <= 3
            )
        ]
        if len(names) != 1 or rule in accepted or names[0] in accepted:
            return ()
        accepted.extend((role, *(() if rule == role else (rule,)), names[0]))
    seal = [
        r
        for r in tail
        if _compact(r.quote) == "(公司盖章)"
        and any(
            match[1] == "会计机构负责人" and abs(r.bbox[1] - role.bbox[1]) <= 3
            for role, match in roles
        )
    ]
    return (*approval, *accepted, *seal) if set(tail) == {*accepted, *seal} else ()


def _ruled_notes_footer(
    grid: Grid,
    lines: Sequence[OriginalPdfRegion],
    marker: _Footer | None,
) -> OriginalPdfRegion | None:
    if marker is None:
        return None
    candidates = [
        r
        for r in lines
        if max(grid.bbox[3], marker.height * 0.81) <= r.bbox[1]
        and r.bbox[3] + 10 < marker.line.bbox[1]
        and _STATEMENT_NOTES_FOOTER.fullmatch(_compact(r.quote))
    ]
    return candidates[0] if len(candidates) == 1 else None


def _signed_grid_page(
    grid: Grid, outside: Sequence[OriginalPdfRegion]
) -> tuple[OriginalPdfRegion, ...]:
    signatures = tuple(
        line
        for line in outside
        if -1 <= line.bbox[1] - grid.bbox[3] <= 18 and _SIGNATURE.fullmatch(_compact(line.quote))
    )
    if (
        len(signatures) != 3
        or max(r.bbox[1] for r in signatures) - min(r.bbox[1] for r in signatures) > 3
    ):
        return ()
    roles = {re.split(r"[:：]", _compact(line.quote), maxsplit=1)[0] for line in signatures}
    return (
        signatures
        if (
            {"主管会计工作负责人", "会计机构负责人"} < roles
            and roles & {"公司负责人", "法定代表人"}
        )
        else ()
    )


def _detached_grid_signature(lines: Sequence[OriginalPdfRegion]) -> bool:
    if len(lines) not in (1, 2) or not _COMBINED_SIGNATURE.fullmatch(_compact(lines[0].quote)):
        return False
    if len(lines) == 1:
        return True
    first, tail = lines
    return (
        abs(tail.bbox[0] - first.bbox[0]) <= 3
        and 0 <= tail.bbox[1] - first.bbox[3] <= 10
        and re.fullmatch(_SIGNATURE_NAME, _compact(tail.quote)) is not None
    )


def _wrapped_grid_signature(
    grid: Grid,
    outside: Sequence[OriginalPdfRegion],
) -> tuple[OriginalPdfRegion, ...]:
    """Verify a wrapped name against the complete name in the other financial role."""
    candidates = [line for line in outside if grid.bbox[3] - 1 <= line.bbox[1]]
    for first, supervisor, accountant, tail in zip(
        candidates,
        candidates[1:],
        candidates[2:],
        candidates[3:],
        strict=False,
    ):
        roles = (first, supervisor, accountant)
        if (
            first.bbox[1] - grid.bbox[3] > 38
            or max(r.bbox[1] for r in roles) - min(r.bbox[1] for r in roles) > 2
            or not first.bbox[2] < supervisor.bbox[0] < supervisor.bbox[2] < accountant.bbox[0]
            or not 0 <= tail.bbox[1] - max(r.bbox[3] for r in roles) <= 10
            or abs(tail.bbox[0] - first.bbox[0]) > 3
        ):
            continue
        role = re.fullmatch(
            rf"主管会计工作负责人[:：]({_SIGNATURE_NAME})",
            _compact(supervisor.quote),
        )
        name = re.fullmatch(rf"会计机构负责人[:：]({_SIGNATURE_NAME})", _compact(accountant.quote))
        suffix = _compact(tail.quote)
        if (
            role is not None
            and name is not None
            and re.fullmatch(r"[\u3400-\u9fff·]{1,3}", suffix)
            and name[1] + suffix == role[1]
            and _COMBINED_SIGNATURE.fullmatch("".join(_compact(r.quote) for r in (*roles, tail)))
        ):
            return (*roles, tail)
    return ()


def _audit_page_number(page: pymupdf.Page) -> int | None:
    lines = _lines(page)
    if not any(_compact(region.quote).startswith("审计报告") for region in lines):
        return None
    marker = _footer(page, lines)
    if marker is not None:
        return marker.number
    dashed = [
        int(match[1])
        for region in lines
        if region.bbox[1] >= page.rect.height * 0.89
        and page.rect.width * 0.35
        <= (region.bbox[0] + region.bbox[2]) / 2
        <= page.rect.width * 0.65
        and (match := re.fullmatch(r"-([1-9][0-9]?)-", _compact(region.quote)))
    ]
    return dashed[0] if len(dashed) == 1 else None


def _audited_statement_index(
    doc: pymupdf.Document,
    page: pymupdf.Page,
    lines: Sequence[OriginalPdfRegion],
) -> dict[str, tuple[int, int]]:
    """Resolve printed contents against audit-page folios, including a cover leaf."""
    captions = [r for r in lines if _compact(r.quote) == "目录"]
    if len(captions) != 1:
        return {}
    entries: dict[str, tuple[int, int]] = {}
    for title in lines:
        scope = _border(title)
        if scope is None or scope not in _TITLES.values() or title.bbox[1] < captions[0].bbox[3]:
            continue
        references = sorted(
            (
                line
                for line in lines
                if line.bbox[0] > title.bbox[2] + 15 and abs(line.bbox[1] - title.bbox[1]) <= 4
            ),
            key=lambda line: line.bbox[0],
        )
        value = "".join(_compact(line.quote) for line in references)
        match = re.fullmatch(r"([1-9]\d?)(?:[-—–]([1-9]\d?))?", value)
        if match:
            first, last = int(match[1]), int(match[2] or match[1])
            if first <= last < first + _MAX_STATEMENT_PAGES:
                if scope in entries:
                    return {}
                entries[scope] = first, last
    ranges = sorted(entries.values())
    if len(ranges) != len(_TITLES) or any(left[1] >= right[0] for left, right in pairwise(ranges)):
        return {}
    audit_end = ranges[0][0] - 1
    if audit_end < 1:
        return {}
    offsets = []
    for offset in range(page.number + 1, page.number + 4):
        if offset + ranges[-1][1] > len(doc):
            continue
        if _audit_page_number(doc[offset + audit_end - 1]) != audit_end:
            continue
        if offset != page.number + 1 and (
            audit_end < 2 or _audit_page_number(doc[offset + audit_end - 2]) != audit_end - 1
        ):
            continue
        offsets.append(offset)
    if len(offsets) != 1:
        return {}
    (offset,) = offsets
    return {scope: (offset + first, offset + last) for scope, (first, last) in entries.items()}


def _indexed_raster_page(doc: pymupdf.Document, pages: tuple[int, int]) -> int | None:
    first, last = pages
    for number in range(first, last + 1):
        page = doc[number - 1]
        rendered = page.rect
        rotation = page.rotation_matrix
        if any(
            box.y0 < rendered.height * 0.90 and box.y1 > rendered.height * 0.10
            for box in (pymupdf.Rect(region.bbox) * rotation for region in _lines(page))
        ):
            continue
        if any(
            ((pymupdf.Rect(item["bbox"]) * rotation) & rendered).get_area()
            >= rendered.get_area() * 0.90
            for item in page.get_image_info()
        ):
            return number
    return None


def _period_entries(page: pymupdf.Page) -> tuple[OriginalPdfRegion, ...]:
    """Recover complete period entries when a native block joins several glossary rows."""
    entries = []
    unresolved = []
    for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks"):
        if kind != 0:
            continue
        text = _compact(quote)
        if not _REPORT_PERIOD_START.match(text) and not _REPORT_PERIOD_BLOCK.search(
            "\n".join(map(_compact, quote.splitlines()))
        ):
            continue
        region = OriginalPdfRegion(page.number + 1, (x0, y0, x1, y1), quote.strip(), "period")
        if (
            _REPORT_PERIOD.fullmatch(text)
            or _REPORT_TRAILING_YEAR.fullmatch(text)
            or _REPORT_YEAR_LABEL.fullmatch(text)
        ):
            entries.append(region)
        else:
            unresolved.append(region)
    if not unresolved:
        return tuple(entries)

    # Keep the original rejection for blocks that start with a declaration.
    # A mention later in a block enters validation only after row corroboration.
    required = [r for r in unresolved if _REPORT_PERIOD_START.match(_compact(r.quote))]
    first_y = min(region.bbox[1] for region in unresolved)
    glossary_edges = [
        r.bbox[3] for r in _lines(page) if _compact(r.quote) == "释义" and r.bbox[3] <= first_y
    ]
    if not glossary_edges:
        return (*entries, *required)
    grid = _grid(page, max(glossary_edges), page.rect.height)
    if not isinstance(grid, Grid) or len(grid.rows[0].texts) != 3:
        return (*entries, *required)
    rows = _ruled_period_rows(page, grid)
    if not rows:
        return (*entries, *required)

    # A block can include introductory text above the grid. Its contents
    # from the corroborated row onward must stay in the verified grid.
    corroborated = {
        region
        for region in unresolved
        if (
            region.bbox[3] <= grid.bbox[3]
            and any(
                pymupdf.Rect(region.bbox).contains(pymupdf.Rect(row.bbox))
                and _compact(row.quote) in _compact(region.quote)
                for row in rows
            )
        )
    }
    return (
        *entries,
        *(region for region in required if region not in corroborated),
        *(rows if corroborated else ()),
    )


def _ruled_period_rows(page: pymupdf.Page, grid: Grid) -> tuple[OriginalPdfRegion, ...]:
    rows = []
    for row in grid.rows:
        label, verb, definition = row.texts
        if _REPORT_PERIOD_START.match(label):
            return ()  # A declaration crammed into one cell has no three-cell proof.
        if not re.fullmatch(_REPORT_PERIOD_LABEL, label):
            continue
        left, middle, right = row.boxes
        if left is None or middle is None or right is None or verb != "指" or not definition:
            return ()
        boxes = (left, middle, right)
        quotes = tuple(page.get_textbox(pymupdf.Rect(box)).strip() for box in boxes)
        if tuple(map(_compact, quotes)) != row.texts:
            return ()
        rectangle = pymupdf.Rect()
        for tokens in row.tokens:
            for _, bbox in tokens:
                rectangle |= pymupdf.Rect(bbox)
        bbox = (rectangle.x0, rectangle.y0, rectangle.x1, rectangle.y1)
        rows.append(OriginalPdfRegion(row.page, bbox, "\n".join(quotes), "period"))
    return tuple(rows)


def _explicit_report_period(
    doc: pymupdf.Document,
    presentation: ASharePresentation | None,
) -> tuple[int, OriginalPdfRegion | None] | ScanFailure | None:
    """Accept whole glossary entries only; a partial or contradictory range is not a year."""
    witnesses: dict[int, OriginalPdfRegion] = {}
    year_labels: set[int] = set()
    if presentation and presentation.report_period:
        declared_year, witness = presentation.report_period
        witnesses[int(declared_year)] = witness
    for index in range(min(10, len(doc))):
        for region in _period_entries(doc[index]):
            text = _compact(region.quote)
            year_only = _REPORT_YEAR_LABEL.fullmatch(text)
            if year_only:
                # A label such as `报告期指2025年度` cannot prove Jan–Dec, but
                # does not invalidate an existing explicit statement caption.
                year_labels.add(int(year_only[1]))
                continue
            match = _REPORT_PERIOD.fullmatch(text) or _REPORT_TRAILING_YEAR.fullmatch(text)
            if match is None:
                return ScanFailure(
                    "unproven_report_period_declaration",
                    region.page_no,
                    region.bbox,
                    region.quote,
                )
            witnesses[int(match["year"])] = region
    declared = set(witnesses) | year_labels
    if len(declared) > 1:
        return ScanFailure("conflicting_report_period_declarations")
    if not declared:
        return None
    (year,) = declared
    return year, witnesses.get(year)


def _glossary_columns(row: GridRow) -> tuple[float, ...]:
    return tuple(edge for box in row.boxes if box for edge in (box[0], box[2]))


def _fx_policy_body(
    lines: Sequence[OriginalPdfRegion],
    start: int,
) -> tuple[tuple[OriginalPdfRegion, ...], str] | None:
    heading = lines[start]
    body = []
    for region in lines[start + 1 :]:
        distance = region.bbox[1] - heading.bbox[3]
        if distance < 0:
            continue
        if distance > 380 or (
            abs(region.bbox[0] - heading.bbox[0]) <= 4
            and re.match(rf"(?:{_NOTES_NUMBERING}|{_MAJOR_NOTE_NUMBERING})", _compact(region.quote))
            and not _FX_STATEMENTS.fullmatch(_compact(region.quote))
        ):
            break
        body.append(region)
    books = []
    for i, region in enumerate(body):
        text = _compact(region.quote)
        if match := _FX_BOOKS.match(text):
            books.append((region, match["currency"]))
        if not _FX_BOOKS_SUBSECTION.fullmatch(text) or len(body) <= i + 1:
            continue
        first = body[i + 1]
        if not 0 <= first.bbox[1] - region.bbox[3] <= 32:
            continue
        if _FX_FUNCTIONAL_BOOKS.fullmatch(_compact(first.quote)):
            books.append((first, "functional"))
        elif len(body) > i + 2:
            second = body[i + 2]
            if (
                0 <= second.bbox[1] - first.bbox[3] <= 14
                and 0 <= first.bbox[0] - second.bbox[0] <= 32
                and _FX_FUNCTIONAL_BOOKS.fullmatch(_compact(first.quote + second.quote))
            ):
                rectangle = pymupdf.Rect(first.bbox) | pymupdf.Rect(second.bbox)
                joined = replace(
                    first,
                    bbox=tuple(rectangle),
                    quote=f"{first.quote}\n{second.quote}",
                )
                books.append((joined, "functional"))
    translation = [r for r in body if _FX_STATEMENTS.fullmatch(_compact(r.quote))]
    if len(books) == len(translation) == 1 and books[0][0].bbox[3] < translation[0].bbox[1]:
        booking, currency = books[0]
        return (booking, translation[0]), currency
    if len(books) == 1 and not translation:
        booking, currency = books[0]
        # A closing-rate policy corroborates the separately reconciled RMB
        # column for these same monetary items in the consolidated notes.
        closing = [
            (label, clause)
            for label, clause in pairwise(body)
            if booking.bbox[3] < label.bbox[1]
            and _FX_CLOSING_SUBSECTION.fullmatch(_compact(label.quote))
            and 0 <= clause.bbox[1] - label.bbox[3] <= 32
            and _FX_CLOSING_RATE.match(_compact(clause.quote))
        ]
        if len(closing) == 1:
            return (booking, *closing[0]), currency
    return None


def _report_fx_currency_witnesses(
    doc: pymupdf.Document, report_text: Sequence[_PageText], after: int
) -> tuple[OriginalPdfRegion, ...]:
    """Bind bare yuan to the group accounting policy and a reconciled RMB note."""
    functional: list[CurrencyNote] = []
    policies = []
    conversions = []
    section = None
    accounting = None
    explicit = []
    for index in range(after - 1, len(doc)):
        page_text = report_text[index]
        native = page_text.plain
        functional.extend(
            note for note in pdf_currency_notes(doc[index], native) if not note.translation
        )
        if "外币" not in native and "、" not in native:
            continue
        lines = page_text.lines
        for i, line in enumerate(lines):
            text = _compact(line.quote)
            if _ACCOUNTING_POLICIES.fullmatch(text):
                accounting = line
            elif (
                accounting is not None
                and _MAJOR_NOTE_SECTION.fullmatch(text)
                and abs(line.bbox[0] - accounting.bbox[0]) <= 4
            ):
                accounting = None
            if accounting is not None and _FUNCTIONAL_CURRENCY_HEADING.fullmatch(text):
                for declaration in lines[i + 1 : i + 3]:
                    if (
                        0 <= declaration.bbox[1] - line.bbox[3] <= 45
                        and 0 <= declaration.bbox[0] - line.bbox[0] <= 32
                        and (
                            match := _EXPLICIT_PRESENTATION_CURRENCY.match(
                                _compact(declaration.quote)
                            )
                        )
                    ):
                        explicit.append((accounting, line, declaration, match))
            if _GROUP_NOTES_SECTION.fullmatch(text):
                section = line
            elif (
                section is not None
                and _MAJOR_NOTE_SECTION.fullmatch(text)
                and abs(line.bbox[0] - section.bbox[0]) <= 4
                and line.bbox[3] - line.bbox[1] >= (section.bbox[3] - section.bbox[1]) * 0.9
            ):
                section = None
            if _FX_POLICY.fullmatch(text) and (body := _fx_policy_body(lines, i)) is not None:
                policies.append((line, *body))
            if section is None or not _FX_NOTE.fullmatch(text):
                continue
            if "折算人民币余额" not in _compact(native):
                continue
            page = doc[index]
            for table in page.find_tables(strategy="lines_strict").tables:
                if not 0 <= table.bbox[1] - line.bbox[3] <= 90:
                    continue
                grid = _read_grid(page, table)
                if not isinstance(grid, Grid) or grid.rows[0].texts != _FX_TABLE:
                    continue
                for row in grid.rows[1:]:
                    if row.texts[0] and _fx_conversion_reconciles(*row.texts[1:]):
                        header = _row_region(page, grid.rows[0], "currency")
                        proof = _row_region(page, row, "currency")
                        if header is not None and proof is not None:
                            conversions.append((section, line, header, proof))
                        break
    if len(conversions) != 1:
        return ()
    ((section, fx_heading, table, conversion),) = conversions
    if explicit:
        if (
            len(explicit) != 1
            or any(note.currency != "CNY" for note in functional)
            or any(currency not in {"人民币", "functional"} for _, _, currency in policies)
        ):
            return ()
        ((policy, heading, declaration, currencies),) = explicit
        if currencies["functional"] == currencies["reported"] == "人民币" and (
            declaration.page_no,
            declaration.bbox[1],
        ) < (section.page_no, section.bbox[1]):
            return (declaration, policy, heading, section, fx_heading, table, conversion)
        return ()
    if len(functional) != 1 or len(policies) != 1:
        return ()
    (note,) = functional
    ((heading, policy_lines, currency),) = policies
    if (
        note.currency != "CNY"
        or currency not in {"人民币", "functional"}
        or not note.page_no <= heading.page_no < section.page_no
    ):
        return ()
    functional_region = OriginalPdfRegion(
        note.page_no,
        (note.bbox.x0, note.bbox.y0, note.bbox.x1, note.bbox.y1),
        note.text,
        "currency",
    )
    return (
        table,
        functional_region,
        heading,
        *policy_lines,
        section,
        fx_heading,
        conversion,
    )


def _fx_conversion_reconciles(amount_text: str, rate_text: str, converted_text: str) -> bool:
    if (
        not _MONEY.fullmatch(amount_text)
        or not _MONEY.fullmatch(converted_text)
        or not amount_text[:-2].endswith(".")
        or not converted_text[:-2].endswith(".")
        or not _FX_RATE.fullmatch(rate_text)
    ):
        return False
    amount, rate, converted = (parse_number(t) for t in (amount_text, rate_text, converted_text))
    if amount is None or rate is None or converted is None or min(amount, rate, converted) <= 0:
        return False
    # Each printed amount can differ from its unrounded value by half a cent.
    half_cent = Decimal("0.005")
    return (amount - half_cent) * rate <= converted + half_cent and (
        (amount + half_cent) * rate >= converted - half_cent
    )


def _row_region(page: pymupdf.Page, row: GridRow, kind: str) -> OriginalPdfRegion | None:
    boxes = [pymupdf.Rect(box) for box in row.boxes if box is not None]
    if len(boxes) != len(row.boxes):
        return None
    bounds = boxes[0] | boxes[-1]
    return OriginalPdfRegion(row.page, tuple(bounds), page.get_textbox(bounds).strip(), kind)


def _audit_scopes(
    lines: Sequence[OriginalPdfRegion],
) -> list[tuple[re.Match[str], Sequence[OriginalPdfRegion]]]:
    scopes: list[tuple[re.Match[str], Sequence[OriginalPdfRegion]]] = []
    for i, line in enumerate(lines):
        if _compact(line.quote).startswith("我们审计了") and any(
            re.fullmatch(r"(?:一、)?审计意见", _compact(r.quote)) for r in lines[:i]
        ):
            for size in range(1, 5):
                parts = lines[i : i + size]
                match = _AUDIT_SCOPE.fullmatch("".join(_compact(r.quote) for r in parts))
                if match is not None:
                    scopes.append((match, parts))
                    break
    return scopes


def _audited_notes_currency(
    doc: pymupdf.Document, head: OriginalPdfRegion, after: int, year: int
) -> tuple[OriginalPdfRegion, ...]:
    """Join the audited notes cover to the main statements' printed unit reference."""
    units = [
        line
        for line in _lines(doc[head.page_no - 1])
        if _NOTE_YUAN_UNIT.fullmatch(_compact(line.quote))
        and 0 <= head.bbox[1] - line.bbox[3] <= 65
    ]
    if len(units) != 1:
        return ()
    scopes = [
        scope
        for index in range(max(0, head.page_no - 9), head.page_no - 1)
        for scope in _audit_scopes(_lines(doc[index]))
    ]
    if len(scopes) != 1 or scopes[0][0]["year"] != str(year):
        return ()
    ((scope, scope_lines),) = scopes
    covers = []
    for index in range(after - 1, len(doc)):
        page = doc[index]
        native = page.get_text()
        if "财务报表附注" not in native or "金额单位" not in native:
            continue
        lines = _lines(page)
        for chain in zip(lines, lines[1:], lines[2:], lines[3:], strict=False):
            issuer, title, period, unit = chain
            if (
                _compact(issuer.quote) == scope["issuer"]
                and _compact(title.quote) == "财务报表附注"
                and _compact(period.quote) == f"{year}年度"
                and chinese_amount_declaration(unit.quote) == ({"CNY"}, {1})
                and all(0 <= b.bbox[1] - a.bbox[3] <= 40 for a, b in pairwise(chain))
            ):
                covers.append((unit, issuer, title, period))
    if len(covers) != 1:
        return ()
    return *covers[0], units[0], *scope_lines


def _audit_currency_witnesses(
    doc: pymupdf.Document, head: OriginalPdfRegion, year: int
) -> tuple[OriginalPdfRegion, ...]:
    """Use a currency named by the auditor and corroborated in the group notes."""
    units = [
        line
        for line in _lines(doc[head.page_no - 1])
        if _NOTE_YUAN_UNIT.fullmatch(_compact(line.quote))
        and 0 <= head.bbox[1] - line.bbox[3] <= 65
    ]
    if len(units) != 1:
        return ()
    scopes = []
    amounts = []
    for index in range(max(0, head.page_no - 9), head.page_no - 1):
        lines = _lines(doc[index])
        scopes.extend(_audit_scopes(lines))
        for i, line in enumerate(lines):
            text = _compact(line.quote)
            revenue = _AUDIT_REVENUE.match(text)
            if (
                revenue
                and i >= 3
                and _compact(lines[i - 3].quote) == "(一)收入确认"
                and re.fullmatch(r"\d+[.、]事项描述", _compact(lines[i - 2].quote))
                and _compact(lines[i - 1].quote).startswith("相关信息披露详见财务报表附注")
            ):
                amounts.append((revenue, line))
    if len(scopes) != 1 or len(amounts) != 1:
        return ()
    (scope, scope_lines), (amount, declaration) = scopes[0], amounts[0]
    if (
        scope["year"] != amount["year"]
        or amount["year"] != str(year)
        or amount["issuer"] not in {scope["issuer"], scope["alias"]}
        or scope_lines[-1].page_no > declaration.page_no
        or amount["currency"] != "人民币"
    ):
        return ()
    note = _group_revenue_witness(doc, head.page_no, amount["amount"])
    if note is None:
        return ()
    return declaration, *scope_lines, units[0], note


def _group_revenue_witness(
    doc: pymupdf.Document, after: int, printed: str
) -> OriginalPdfRegion | None:
    section: OriginalPdfRegion | None = None
    matches = []
    for index in range(after, len(doc)):
        page = doc[index]
        lines = _lines(page)
        for i, line in enumerate(lines):
            label = _compact(line.quote)
            if _GROUP_NOTES_SECTION.fullmatch(label):
                section = line
            elif (
                section
                and _MAJOR_NOTE_SECTION.fullmatch(label)
                and abs(line.bbox[0] - section.bbox[0]) <= 4
                and line.bbox[3] - line.bbox[1] >= (section.bbox[3] - section.bbox[1]) * 0.9
            ):
                section = None
            if not section or not _NOTE_REVENUE_TITLE.fullmatch(label):
                continue
            if not any(_compact(r.quote) == printed for r in lines[i + 1 :]):
                continue
            for table in page.find_tables(strategy="lines_strict").tables:
                if table.col_count != 5 or table.row_count < 3:
                    continue
                if not 0 < table.bbox[1] - line.bbox[3] <= 55:
                    continue
                local_units = [
                    unit
                    for peer in lines[i + 1 :]
                    if peer.bbox[3] < table.bbox[1]
                    and (unit := chinese_amount_declaration(peer.quote)) is not None
                ]
                if any(currencies - {"CNY"} or scales - {1} for currencies, scales in local_units):
                    continue
                raw = [tuple(_compact(cell or "") for cell in row) for row in table.extract()[:3]]
                if raw[0] != ("项目", "本期发生额", "", "上期发生额", "") or raw[1] != (
                    "",
                    "收入",
                    "成本",
                    "收入",
                    "成本",
                ):
                    continue
                if raw[2][:2] != ("主营业务", printed):
                    continue
                name, cell = table.rows[2].cells[:2]
                if name is None or cell is None:
                    continue
                boxes = pymupdf.Rect(name) | pymupdf.Rect(cell)
                quote = page.get_textbox(boxes).strip()
                if _compact(quote) == f"主营业务{printed}":
                    matches.append(OriginalPdfRegion(index + 1, tuple(boxes), quote, "currency"))
    return matches[0] if len(matches) == 1 else None


def _ruled_glossary_currency(
    doc: pymupdf.Document, before: int, *, report_text: Sequence[_PageText] | None = None
) -> OriginalPdfRegion | ScanFailure | None:
    """Bind a printed currency declaration to a three-column report glossary."""
    limit = min(10, before - 1)
    text = (
        [page.plain for page in report_text[:limit]]
        if report_text is not None
        else [doc[index].get_text() for index in range(limit)]
    )
    possible_anchors = [
        index for index, plain in enumerate(text) if "释义项" in plain and "释义内容" in plain
    ]
    # Every supported unit label needs both glyphs on its own page. Check only
    # for their presence, so spacing, wrapping and reading order stay immaterial.
    if not any(
        "元" in plain and "万" in plain
        for anchor in possible_anchors
        for plain in text[anchor : anchor + _GLOSSARY_CONTINUATION_PAGES + 1]
    ):
        return None
    anchors = []
    for index in possible_anchors:
        page = doc[index]
        grid = _grid(page, 0, page.rect.height)
        if isinstance(grid, Grid) and grid.rows[0].texts == _GLOSSARY_HEADER:
            anchors.append(grid)
    if len(anchors) != 1:
        return None
    (anchor,) = anchors
    columns = _glossary_columns(anchor.rows[0])
    grids = [anchor]
    for index in range(anchor.page, min(anchor.page + _GLOSSARY_CONTINUATION_PAGES, limit)):
        previous = grids[-1]
        if previous.bbox[3] < doc[index - 1].rect.height * 0.78:
            break
        page = doc[index]
        # A report section can start below the final glossary fragment on this page.
        lines = report_text[index].lines if report_text is not None else _lines(page)
        next_section = min(
            (r.bbox[1] for r in lines if _REPORT_SECTION.match(_compact(r.quote))),
            default=page.rect.height,
        )
        grid = _grid(page, 0, next_section)
        if not isinstance(grid, Grid) or grid.bbox[1] > page.rect.height * 0.25:
            break
        edges = _glossary_columns(grid.rows[0])
        if len(edges) != len(columns) or any(
            abs(a - b) > 3 for a, b in zip(edges, columns, strict=True)
        ):
            break
        grids.append(grid)

    declarations = [
        row for grid in grids for row in grid.rows if _CURRENCY_UNITS.fullmatch(row.texts[0])
    ]
    if not declarations:
        return None
    if len(declarations) != 1:
        return ScanFailure("conflicting_ruled_currency", declarations[0].page)
    (row,) = declarations
    if len(row.texts) != 3 or row.texts[1] != "指":
        return ScanFailure("unproven_ruled_currency", row.page)
    units, _, definition = row.texts
    if not (_CURRENCY_DEFAULT.fullmatch(definition) or pdf_glossary_defines_cny(units, definition)):
        return ScanFailure("unproven_ruled_currency", row.page)
    page = doc[row.page - 1]
    boxes = tuple(box for box in row.boxes if box)
    quotes = tuple(page.get_textbox(pymupdf.Rect(box)).strip() for box in boxes)
    if tuple(map(_compact, quotes)) != row.texts:
        return ScanFailure("unproven_ruled_currency", row.page)
    bounds = pymupdf.Rect()
    for parts in row.tokens:
        for _, bbox in parts:
            bounds |= pymupdf.Rect(bbox)
    return OriginalPdfRegion(
        row.page, (bounds.x0, bounds.y0, bounds.x1, bounds.y1), "\n".join(quotes), "currency"
    )


def _early_annual_title(
    doc: pymupdf.Document, before: OriginalPdfRegion
) -> tuple[int, OriginalPdfRegion] | None:
    titles: dict[int, OriginalPdfRegion] = {}
    for index in range(min(2, before.page_no)):
        page = doc[index]
        images = [pymupdf.Rect(image["bbox"]) for image in page.get_image_info()]
        for region in _lines(page):
            _, top, _, bottom = region.bbox
            text = _compact(region.quote)
            match = _ANNUAL_HEADER_LABEL.fullmatch(text) or _CHINESE_ANNUAL_TITLE.fullmatch(text)
            if (
                (top + bottom) / 2 <= page.rect.height * 0.085
                or (index + 1 == before.page_no and bottom >= before.bbox[1])
                or match is None
                or any(box.intersects(pymupdf.Rect(region.bbox)) for box in images)
            ):
                continue
            year = int(match[1].translate(_CHINESE_YEAR_DIGITS))
            if 1900 <= year < 2100:
                titles.setdefault(year, region)
    if len(titles) != 1:
        return None
    return next(iter(titles.items()))


def _accounting_policy_anchors(
    doc: pymupdf.Document, page: pymupdf.Page, lines: Sequence[OriginalPdfRegion]
) -> tuple[OriginalPdfRegion, ...]:
    anchors = tuple(r for r in lines if _ACCOUNTING_POLICIES.fullmatch(_compact(r.quote)))
    if anchors or page.number == 0:
        return anchors
    # A section title can be printed just before a page break, ahead of the
    # first numbered policy subsection on the next page.
    previous = doc[page.number - 1]
    previous_lines = _lines(previous)
    notes_header = (
        len(lines) >= 4
        and bool(_HEADER_COMPANY_NAME.fullmatch(_compact(lines[0].quote)))
        and bool(re.fullmatch(r"截至(?:19|20)\d{2}年12月31日止财务报表", _compact(lines[1].quote)))
        and lines[1].bbox[3] <= page.rect.height * 0.10
        and [_compact(r.quote) for r in lines[2:4]] == ["2、", "会计期间"]
        and len(previous_lines) >= 2
        and _compact(previous_lines[0].quote) == _compact(lines[0].quote)
        and _compact(previous_lines[1].quote) == "财务报表附注"
    )
    if notes_header:
        return tuple(
            r
            for r in previous_lines
            if _ACCOUNTING_POLICIES.fullmatch(_compact(r.quote))
            and any(
                later.bbox[1] > r.bbox[3] and _compact(later.quote) == "遵循企业会计准则的声明"
                for later in previous_lines
            )
        )
    titles = [r for r in lines if _running_title(r, page.rect.height)]
    previous_titles = [r for r in previous_lines if _running_title(r, previous.rect.height)]
    if (
        len(titles) != 1
        or len(previous_titles) != 1
        or _compact(titles[0].quote) != _compact(previous_titles[0].quote)
        or len(lines) < 2
        or _compact(lines[1].quote) != "1、遵循企业会计准则的声明"
    ):
        return ()
    return tuple(
        r
        for r in previous_lines
        if r.bbox[1] >= previous.rect.height * 0.75
        and _ACCOUNTING_POLICIES.fullmatch(_compact(r.quote))
        and not any(
            later.bbox[1] > r.bbox[3] and _ACCOUNTING_SUBSECTION.fullmatch(_compact(later.quote))
            for later in previous_lines
        )
    )


def _group_period_alignment(
    doc: pymupdf.Document, declaration: OriginalPdfRegion
) -> tuple[OriginalPdfRegion, ...]:
    """Require the published consolidation procedure to adopt the parent's period."""
    proofs: list[tuple[OriginalPdfRegion, ...]] = []
    policy = procedure = prior_title = None
    for index in range(declaration.page_no - 1, min(len(doc), declaration.page_no + 2)):
        page = doc[index]
        lines = _lines(page)
        titles = [region for region in lines if _running_title(region, page.rect.height)]
        running_title = _compact(titles[0].quote) if len(titles) == 1 else None
        if running_title is None or running_title != prior_title:
            policy = procedure = None
        prior_title = running_title
        for i, line in enumerate(lines):
            if line.page_no == declaration.page_no and line.bbox[1] < declaration.bbox[3]:
                continue
            text = _compact(line.quote)
            if policy is not None and _CONSOLIDATION_PROCEDURE.fullmatch(text):
                procedure = line
            elif _ACCOUNTING_SUBSECTION.fullmatch(text):
                if _CONSOLIDATION_POLICY.fullmatch(text):
                    policy = line
                elif policy is not None and line.bbox[0] <= policy.bbox[0] + 4:
                    policy = None
                procedure = None
            elif policy is not None and re.match(r"\(\d+\)", text):
                procedure = None
            elif policy is not None:
                continuation: tuple[OriginalPdfRegion, ...] = ()
                if i + 1 < len(lines):
                    following = lines[i + 1]
                    if (
                        0 <= following.bbox[1] - line.bbox[3] <= 16
                        and abs(following.bbox[0] - line.bbox[0]) <= 30
                    ):
                        continuation = (following,)
                same_period = (
                    _SAME_GROUP_PERIOD if procedure is not None else _GROUP_PERIOD_ADJUSTMENT
                )
                witnesses = (policy, procedure) if procedure is not None else (policy,)
                if same_period.match(text):
                    proofs.append((*witnesses, line))
                elif continuation and same_period.match(text + _compact(continuation[0].quote)):
                    proofs.append((*witnesses, line, *continuation))
                elif procedure is not None and text.replace("，", ",") == _CONSOLIDATION_BASE:
                    paragraph = lines[i + 1 : i + 3]
                    if "".join(_compact(r.quote) for r in paragraph).replace(
                        "，", ","
                    ) == _UNIFORM_GROUP_PERIOD and all(
                        0 <= b.bbox[1] - a.bbox[3] <= 16 for a, b in pairwise((line, *paragraph))
                    ):
                        proofs.append((policy, procedure, line, *paragraph))
    return proofs[0] if len(proofs) == 1 else ()


def _annual_title_and_calendar(
    doc: pymupdf.Document, before: OriginalPdfRegion, after: OriginalPdfRegion
) -> tuple[int, OriginalPdfRegion, OriginalPdfRegion, tuple[OriginalPdfRegion, ...]] | None:
    """Pair the annual report year with its consolidated accounting-period policy."""
    report_title = _early_annual_title(doc, before)
    audit_lines: Sequence[OriginalPdfRegion] = ()
    audited_issuer = None
    if report_title is None:
        statement_page = doc[before.page_no - 1]
        statement_lines = _lines(statement_page)
        prefix = _underlined_prefix(
            statement_page, statement_lines[: statement_lines.index(before)]
        )
        if prefix is None:
            return None
        audited_issuer = _compact(prefix[1].quote)
        scopes = [
            (match, parts)
            for index in range(max(0, before.page_no - 20), before.page_no - 1)
            for match, parts in _audit_scopes(_lines(doc[index]))
            if match["issuer"] == audited_issuer
        ]
        if len(scopes) != 1:
            return None
        ((scope, audit_lines),) = scopes
        year, title = int(scope["year"]), audit_lines[0]
    else:
        year, title = report_title
    calendar = None
    support: tuple[OriginalPdfRegion, ...] = ()
    for index in range(after.page_no - 1, len(doc)):
        page = doc[index]
        blocks = [
            OriginalPdfRegion(index + 1, (x0, y0, x1, y1), quote.strip(), "calendar")
            for x0, y0, x1, y1, quote, _, kind in page.get_text("blocks")
            if kind == 0 and (index + 1 > after.page_no or y0 >= after.bbox[3])
        ]
        declarations = []
        for i, block in enumerate(blocks):
            text = _compact(block.quote)
            if _ACCOUNTING_GROUP_YEAR.match(
                _ACCOUNTING_INTERIM_INTRO.sub("", text, 1)
            ) or _PARENT_ACCOUNTING_CALENDAR.fullmatch(text):
                declarations.append(block)
            elif i > 0 and text.startswith("集团会计年度"):
                previous = blocks[i - 1]
                intro = _compact(previous.quote)
                if (
                    intro.endswith("本")
                    and _ACCOUNTING_INTERIM_INTRO.fullmatch(intro[:-1])
                    and abs(previous.bbox[0] - block.bbox[0]) <= 4
                    and 0 <= block.bbox[1] - previous.bbox[3] <= 15
                ):
                    bounds = pymupdf.Rect(previous.bbox) | pymupdf.Rect(block.bbox)
                    declarations.append(
                        OriginalPdfRegion(
                            block.page_no,
                            tuple(bounds),
                            f"{previous.quote}\n{block.quote}",
                            "calendar",
                        )
                    )
        if not declarations and not any("会计年度" in block.quote for block in blocks):
            continue
        lines = _lines(page)
        if audited_issuer is not None and (
            len(lines) < 3
            or _compact(lines[0].quote) != audited_issuer
            or _compact(lines[1].quote) not in {"财务报表附注", "财务报表附注(续)"}
            or _compact(lines[2].quote) != f"{year}年度"
        ):
            continue
        # A PDF paragraph can group several note headings and their declarations
        # in one text block. Keep the independently printed calendar line.
        for line in lines:
            text = _compact(line.quote)
            if (index + 1 == after.page_no and line.bbox[1] < after.bbox[3]) or not (
                _ACCOUNTING_YEAR_DATES.fullmatch(text)
                or CN_ACCOUNTING_YEAR.fullmatch(text.replace("釆用", "采用"))
            ):
                continue
            containing = [region for region in declarations if _inside(region.bbox, line.bbox)]
            if not containing:
                declarations.append(replace(line, kind="calendar"))
            elif len(containing) == 1:
                (block,) = containing
                block_text = _compact(block.quote)
                if block_text.startswith(text) and _ACCOUNTING_SUBSECTION.fullmatch(
                    block_text[len(text) :]
                ):
                    declarations[declarations.index(block)] = replace(line, kind="calendar")
        anchors = _accounting_policy_anchors(doc, page, lines)
        if len(anchors) != 1:
            continue
        (anchor,) = anchors
        lower = anchor.bbox[3] if anchor.page_no == index + 1 else 0
        for declaration in declarations:
            headings = [
                _compact(r.quote)
                for r in lines
                if lower <= r.bbox[1] < declaration.bbox[1]
                and (
                    _ACCOUNTING_SUBSECTION.fullmatch(_compact(r.quote))
                    or _ACCOUNTING_PERIOD.fullmatch(_compact(r.quote))
                )
            ]
            if not headings or not _ACCOUNTING_PERIOD.fullmatch(headings[-1]):
                continue
            text = _ACCOUNTING_INTERIM_INTRO.sub("", _compact(declaration.quote), 1)
            parent_dates = _PARENT_ACCOUNTING_CALENDAR.fullmatch(text)
            group_alignment = _group_period_alignment(doc, declaration) if parent_dates else ()
            if parent_dates is not None and not group_alignment:
                continue
            dates = (
                parent_dates
                or _ACCOUNTING_YEAR_DATES.fullmatch(text)
                or CN_ACCOUNTING_YEAR.fullmatch(text.replace("釆用", "采用"))
            )
            if dates is None:
                return None
            month_days = tuple(int(value) for value in dates.groups() if value is not None)
            if month_days != (1, 1, 12, 31):
                return None
            if calendar is None:
                calendar = declaration
                support = (*audit_lines[1:], anchor, *group_alignment)
    return (year, calendar, title, support) if calendar is not None else None


def _years(
    kind: str,
    headers: tuple[str, str],
    preamble: Sequence[OriginalPdfRegion],
    report_period: tuple[int, OriginalPdfRegion | None] | None,
) -> tuple[tuple[int, int], OriginalPdfRegion] | None:
    pattern = _DATE if kind == "balance_sheet" else _ANNUAL
    cap_pattern = _DATE if kind == "balance_sheet" else _CALENDAR
    witnesses = [
        (r, int(m[1])) for r in preamble if (m := cap_pattern.fullmatch(_compact(r.quote)))
    ]
    if len(witnesses) > 1:
        return None
    captions = [
        int(match[1])
        for region in preamble
        if kind != "balance_sheet" and (match := _ANNUAL.fullmatch(_compact(region.quote)))
    ]
    if kind == "balance_sheet" and headers == ("期末余额", "期初余额"):
        if witnesses:
            witness, year = witnesses[0]
        elif report_period is not None and report_period[1] is not None:
            year = report_period[0]
            witness = report_period[1]
        else:
            return None
    else:
        current, prior = (pattern.fullmatch(label) for label in headers)
        if current is None or prior is None or int(current[1]) - int(prior[1]) != 1:
            return None
        year = int(current[1])
        if witnesses:
            witness, declared = witnesses[0]
            if declared != year:
                return None
        elif (
            report_period is not None and report_period[0] == year and report_period[1] is not None
        ):
            witness = report_period[1]
        else:
            return None
    if report_period is not None and report_period[0] != year:
        return None
    if captions and captions != [year]:
        return None
    return (year, year - 1), witness


def _no_restatement(
    doc: pymupdf.Document, before: int
) -> tuple[OriginalPdfRegion, OriginalPdfRegion] | None:
    """Read either the annual-summary selection or its affirmative prose equivalent."""
    declarations: list[tuple[OriginalPdfRegion, OriginalPdfRegion]] = []
    for index in range(before - 1):
        page = doc[index]
        native = _compact(page.get_text())
        if _RESTATEMENT_QUESTION not in native and "重述以前年度会计数据" not in native:
            continue
        lines = sorted(_lines(page), key=lambda region: (region.bbox[1], region.bbox[0]))
        for i, question in enumerate(lines):
            text = _compact(question.quote)
            if _RESTATEMENT_DECLARATION.fullmatch(text) and i > 0:
                section = lines[i - 1]
                if (
                    i < len(lines) - 1
                    and _FINANCIAL_SUMMARY.fullmatch(_compact(section.quote))
                    and abs(question.bbox[0] - section.bbox[0]) <= 5
                    and 0 <= question.bbox[1] - section.bbox[3] <= 32
                    and _compact(lines[i + 1].quote) == "项目"
                ):
                    declarations.append((section, question))
                continue
            if text != _RESTATEMENT_QUESTION:
                continue
            if i + 1 == len(lines):
                return None
            answer = lines[i + 1]
            if (
                not _NO_RESTATEMENT.fullmatch(_compact(answer.quote))
                or abs(answer.bbox[0] - question.bbox[0]) > 5
                or not 0 <= answer.bbox[1] - question.bbox[3] <= 30
            ):
                return None
            declarations.append((question, answer))
    if len(declarations) == 1:
        return declarations[0]
    return None


def _no_opening_adjustment_selection(
    doc: pymupdf.Document, after: int, year: int
) -> tuple[OriginalPdfRegion, ...]:
    proofs = []
    for index in range(after - 1, len(doc)):
        page = doc[index]
        native = _compact(page.get_text())
        if any(parse_number(m["amount"]) != 0 for m in _OPENING_AMOUNT_ADJUSTMENT.finditer(native)):
            return ()
        if not _OPENING_ADJUSTMENT.search(native):
            continue
        lines = _lines(page)
        sections = [
            i
            for i, line in enumerate(lines)
            if _OPENING_POLICY_SECTION.fullmatch(_compact(line.quote))
        ]
        for i, line in enumerate(lines):
            text = _compact(line.quote)
            if not _OPENING_ADJUSTMENT.search(text):
                continue
            match = _OPENING_ADJUSTMENT_QUESTION.fullmatch(text)
            if match is None or match["year"] not in (None, str(year)) or i + 1 >= len(lines):
                return ()
            answer = lines[i + 1]
            if (
                len(sections) != 1
                or sections[0] >= i
                or not _NOT_APPLICABLE.fullmatch(_compact(answer.quote))
                or abs(answer.bbox[0] - line.bbox[0]) > 5
                or not 0 <= answer.bbox[1] - line.bbox[3] <= 30
            ):
                return ()
            proofs.append((lines[sections[0]], line, answer))
    return proofs[0] if len(proofs) == 1 else ()


def _unadjusted_equity_bridge(
    doc: pymupdf.Document, after: int, year: int
) -> tuple[OriginalPdfRegion, ...]:
    """Verify the current consolidated reconciliation where there is no policy schedule."""
    matches = []
    for index in range(after - 1, len(doc)):
        page = doc[index]
        text = _compact(page.get_text())
        if _OPENING_ADJUSTMENT.search(text) or _POLICY_EFFECT_HEADER[0] in text:
            return ()
        if any(parse_number(m["amount"]) != 0 for m in _OPENING_AMOUNT_ADJUSTMENT.finditer(text)):
            return ()
        if "本年期初余额" not in text or "合并所有者权益变动表" not in text:
            continue
        lines = _lines(page)
        headings = [
            line
            for line in lines
            if re.fullmatch(rf"(?:{_NOTES_NUMBERING})?合并所有者权益变动表", _compact(line.quote))
        ]
        if len(headings) != 1:
            return ()
        for table in page.find_tables(strategy="lines_strict").tables:
            if not 0 <= table.bbox[1] - headings[0].bbox[3] <= 90:
                continue
            raw = [tuple(_compact(cell or "") for cell in row) for row in table.extract()]
            if (
                len(raw) < 7
                or raw[0][:2] != ("项目", f"{year}年度")
                or "归属于母公司所有者权益" not in raw[1]
            ):
                continue
            for i in range(len(raw) - 4):
                closing, policy, error, other, opening = raw[i : i + 5]
                if (
                    closing[0] not in {"一、上年期末余额", "一、上年年末余额"}
                    or policy[0] not in {"加:会计政策变更", "加：会计政策变更"}
                    or (error[0], other[0], opening[0])
                    != ("前期差错更正", "其他", "二、本年期初余额")
                ):
                    continue
                if (
                    closing[1:] != opening[1:]
                    or not _MONEY.fullmatch(opening[-1])
                    or any(value and not _MONEY.fullmatch(value) for value in opening[1:])
                    or any(
                        value and (not _MONEY.fullmatch(value) or parse_number(value) != 0)
                        for row in (policy, error, other)
                        for value in row[1:]
                    )
                ):
                    return ()
                box = (
                    table.bbox[0],
                    table.rows[i].bbox[1],
                    table.bbox[2],
                    table.rows[i + 4].bbox[3],
                )
                quote = page.get_textbox(pymupdf.Rect(box)).strip()
                bridge = OriginalPdfRegion(index + 1, box, quote, "opening_balance")
                matches.append((headings[0], bridge))
    return matches[0] if len(matches) == 1 else ()


def _opening_policy_not_applicable(
    lines: Sequence[OriginalPdfRegion], year: int
) -> tuple[OriginalPdfRegion, ...]:
    """Bind all three printed selections to their accounting-policy subsection."""
    headings = [
        i for i, r in enumerate(lines) if _OPENING_POLICY_SECTION.fullmatch(_compact(r.quote))
    ]
    if len(headings) != 1:
        return ()
    start = headings[0]
    stop = next(
        (
            i
            for i in range(start + 1, len(lines))
            if _ACCOUNTING_SUBSECTION.fullmatch(_compact(lines[i].quote))
        ),
        len(lines),
    )
    if stop - start != 7 or stop == len(lines):
        return ()
    section, policy, policy_answer, estimate, estimate_answer, opening, opening_answer = lines[
        start:stop
    ]
    year_match = _OPENING_ADJUSTMENT_QUESTION.fullmatch(_compact(opening.quote))
    if (
        not _POLICY_CHANGE.fullmatch(_compact(policy.quote))
        or not _ESTIMATE_CHANGE.fullmatch(_compact(estimate.quote))
        or year_match is None
        or year_match["year"] not in {None, str(year)}
    ):
        return ()
    pairs = ((policy, policy_answer), (estimate, estimate_answer), (opening, opening_answer))
    if any(
        not _NOT_APPLICABLE.fullmatch(_compact(answer.quote))
        or abs(question.bbox[0] - section.bbox[0]) > 5
        or abs(answer.bbox[0] - question.bbox[0]) > 5
        or not 0 <= answer.bbox[1] - question.bbox[3] <= 30
        for question, answer in pairs
    ):
        return ()
    return tuple(lines[start:stop])


def _policy_page_spread(
    doc: pymupdf.Document, index: int, lines: Sequence[OriginalPdfRegion]
) -> tuple[OriginalPdfRegion, ...]:
    if index + 1 >= len(doc) or not lines:
        return tuple(lines)
    neighbors = {
        page.number + 1: marker
        for number in range(max(0, index - 1), min(len(doc), index + 3))
        if (marker := _footer(page := doc[number], _lines(page))) is not None
    }
    number = index + 1
    if not _footer_sequence(neighbors, number) or number + 1 not in neighbors:
        return tuple(lines)
    footer = neighbors[number].line
    peer = doc[index + 1]
    following = [line for line in _lines(peer) if not _running_title(line, peer.rect.height)]
    if (
        lines[-1] != footer
        or not following
        or following[0].bbox[1] > peer.rect.height * 0.18
        or not _ACCOUNTING_SUBSECTION.fullmatch(_compact(following[0].quote))
    ):
        return tuple(lines)
    return (*lines[:-1], following[0])


def _zero_policy_effect(
    doc: pymupdf.Document, after: int, year: int
) -> tuple[OriginalPdfRegion, ...]:
    """Read the ruled effect disclosure, including a physically joined continuation."""
    evidence: list[OriginalPdfRegion] = []
    policy_selection: tuple[OriginalPdfRegion, ...] = ()
    previous: Grid | None = None
    for index in range(after - 1, len(doc)):
        page = doc[index]
        page_text = _compact(page.get_text(sort=True))
        if any(
            parse_number(m["amount"]) != 0 for m in _OPENING_AMOUNT_ADJUSTMENT.finditer(page_text)
        ):
            return ()
        if _OPENING_ADJUSTMENT.search(page_text):
            if evidence or policy_selection:
                return ()
            lines = _lines(page)
            policy_selection = _opening_policy_not_applicable(lines, year) or (
                _opening_policy_not_applicable(_policy_page_spread(doc, index, lines), year)
            )
            if not policy_selection:
                return ()
        if not all(label in page_text for label in _POLICY_EFFECT_HEADER):
            continue
        if policy_selection:
            return ()
        lines = _lines(page)
        tables = [
            table
            for table in page.find_tables(strategy="lines_strict").tables
            if tuple(_compact(cell or "") for cell in table.extract()[0]) == _POLICY_EFFECT_HEADER
        ]
        if len(tables) != 1:
            return ()
        grid = _read_grid(page, tables[0])
        if (
            not isinstance(grid, Grid)
            or len(grid.rows) < 2
            or any(box is None for box in grid.rows[0].boxes)
        ):
            return ()
        if previous is None:
            if not any(
                _POLICY_CHANGE.fullmatch(_compact(r.quote)) and 0 < grid.bbox[1] - r.bbox[3] <= 130
                for r in lines
            ):
                return ()
        elif (
            grid.page != previous.page + 1
            or previous.bbox[3] < doc[previous.page - 1].rect.height * 0.75
            or grid.bbox[1] > page.rect.height * 0.2
            or any(
                abs(left - right) > 3
                for left, right in zip(
                    _glossary_columns(grid.rows[0]),
                    _glossary_columns(previous.rows[0]),
                    strict=True,
                )
            )
        ):
            return ()
        for row in grid.rows[1:]:
            reason, affected, impact = row.texts
            if not reason:
                return ()
            if previous is not None and (affected, impact) == ("", ""):
                continue  # The preceding ruled row already identified the effect.
            if affected != "无" or not _MONEY.fullmatch(impact) or parse_number(impact) != 0:
                return ()
        quote = page.get_textbox(pymupdf.Rect(grid.bbox)).strip()
        evidence.append(OriginalPdfRegion(grid.page, grid.bbox, quote, "opening_balance"))
        previous = grid
    return policy_selection or tuple(evidence)


def _opening_balance_witnesses(
    doc: pymupdf.Document,
    head: OriginalPdfRegion,
    end: OriginalPdfRegion,
    header: GridRow,
    year: int,
) -> tuple[OriginalPdfRegion, ...]:
    box = header.boxes[-1]
    if box is None:
        return ()
    restatement = _no_restatement(doc, head.page_no)
    if restatement is None:
        return ()
    policy = _zero_policy_effect(doc, end.page_no, year)
    if not policy and _RESTATEMENT_DECLARATION.fullmatch(_compact(restatement[1].quote)):
        policy = _unadjusted_equity_bridge(doc, end.page_no, year)
    if not policy:
        return ()
    page = doc[header.page - 1]
    original = page.get_textbox(pymupdf.Rect(box)).strip()
    if _compact(original) != header.texts[-1]:
        return ()
    return (OriginalPdfRegion(header.page, box, original, "opening_balance"), *restatement, *policy)


def _reading(row: GridRow, column: int, scale: int) -> AmountWitness | None:
    (tokens, display) = row.tokens[column], row.texts[column]
    if len(tokens) != 1 or not _MONEY.fullmatch(display):
        return None
    raw, bbox = tokens[0]
    if (value := parse_number(raw)) is None:
        return None
    return AmountWitness(row.page, bbox, raw, value * scale)


def _label_fragment(row: GridRow) -> OriginalPdfRegion:
    if row.label_bbox is not None:
        return OriginalPdfRegion(row.page, row.label_bbox, row.label_quote, "line")
    boxes = [box for _, box in row.tokens[0]]
    bbox = (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )
    return OriginalPdfRegion(row.page, bbox, row.label_quote.strip(), "line")


class _GlyphQuotes:
    """Read rectangle quotes from one native character extraction per page."""

    def __init__(self, page: pymupdf.Page) -> None:
        self.page = page
        self.lines: list[tuple[Box, tuple[tuple[str, Box], ...]]] | None = None

    def page_lines(self) -> list[tuple[Box, tuple[tuple[str, Box], ...]]]:
        if self.lines is None:
            self.lines = [
                (
                    tuple(line["bbox"]),
                    tuple(
                        (char["c"], tuple(char["bbox"]))
                        for span in line["spans"]
                        for char in span["chars"]
                    ),
                )
                for block in self.page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
                for line in block.get("lines", ())
            ]
        return self.lines

    def read(self, box: Box) -> str:
        return "\n".join(
            text
            for bounds, chars in self.page_lines()
            if _overlapping_boxes(box, bounds)
            if (text := "".join(char for char, glyph in chars if _overlapping_boxes(box, glyph)))
        )


def _overlapping_boxes(left: Box, right: Box) -> bool:
    return left[0] < right[2] and right[0] < left[2] and left[1] < right[3] and right[1] < left[3]


def _cell_quote_box(glyphs: _GlyphQuotes, box: Box, cell: Box | None, quote: str) -> Box | None:
    """Find an original PDF highlight that isolates a glyph box spilling across a row."""
    if cell is None or box[3] - box[1] <= cell[3] - cell[1] + 4:
        return box
    expected = _compact(quote)
    if _compact(glyphs.read(box)) == expected:
        return box
    left, right = box[0], box[2]
    top, bottom = max(box[1], cell[1]), min(box[3], cell[3])
    if top >= bottom:
        return None
    edges = {top, bottom}
    clip = (left, top, right, bottom)
    for line, chars in glyphs.page_lines():
        if not _overlapping_boxes(clip, line):
            continue
        for _, glyph in chars:
            if _overlapping_boxes(clip, glyph):
                edges.update(edge for edge in (glyph[1], glyph[3]) if top < edge < bottom)
    candidates = sorted(pairwise(sorted(edges)), key=lambda band: band[1] - band[0], reverse=True)
    for start, stop in candidates:
        if stop - start < 0.5:
            continue
        clipped = (left, start + 0.1, right, stop - 0.1)
        if _compact(glyphs.read(clipped)) == expected:
            return clipped
    return None


def _citable_row(row: GridRow, scale: int, glyphs: _GlyphQuotes) -> AuditRow:
    label = _label_fragment(row)
    label_box = _cell_quote_box(glyphs, label.bbox, row.boxes[0], label.quote)
    if label_box is None:
        return AuditRow(row.page, row.texts[0], (None, None))
    amounts: list[AmountWitness | None] = []
    for column in (-2, -1):
        amount = _reading(row, column, scale)
        box = (
            _cell_quote_box(glyphs, amount.bbox, row.boxes[column], amount.raw) if amount else None
        )
        amounts.append(replace(amount, bbox=box) if amount and box else None)
    label = replace(label, bbox=label_box)
    return AuditRow(row.page, row.texts[0], (amounts[0], amounts[1]), (label,))


def _continued_equity_row(
    row: GridRow, following: Grid, header: GridRow, scale: int
) -> AuditRow | None:
    if following.page != row.page + 1 or len(following.rows) < 3:
        return None
    repeated_header, tail, closing = following.rows[:3]
    label = split_equity_total_label(row.texts[0], tail.texts[0], closing.texts[0])
    left, right = row.boxes[0], tail.boxes[0]
    cells = (_reading(row, -2, scale), _reading(row, -1, scale))
    if (
        label is None
        or repeated_header.texts != header.texts
        or any(tail.texts[1:])
        or left is None
        or right is None
        or abs(left[0] - right[0]) > 3
        or None in cells
        or any(_reading(closing, column, scale) is None for column in (-2, -1))
    ):
        return None
    return AuditRow(row.page, label, cells, (_label_fragment(row), _label_fragment(tail)))


def _continued_profit_total(
    row: GridRow, following: Grid, header: GridRow, scale: int
) -> AuditRow | None:
    if following.page != row.page + 1 or len(following.rows) < 3:
        return None
    repeated_header, tail = following.rows[:2]
    left, right = row.boxes[0], tail.boxes[0]
    cells = (_reading(row, -2, scale), _reading(row, -1, scale))
    if (
        repeated_header.texts != header.texts
        or tail.texts[0] != "号填列)"
        or any(tail.texts[1:])
        or left is None
        or right is None
        or abs(left[0] - right[0]) > 3
        or None in cells
    ):
        return None
    return AuditRow(row.page, "利润总额", cells, (_label_fragment(row), _label_fragment(tail)))


def _split_balance_closing(previous: Grid, following: Grid, boundary_page: int) -> str | None:
    """Prove a terminal balance-sheet label whose ruled tail occupies its own page."""
    if following.page != previous.page + 1 or following.page != boundary_page:
        return None
    if len(following.rows) != 1:
        return None
    first, tail = previous.rows[-1], following.rows[0]
    combined = first.texts[0] + tail.texts[0]
    closing = _CLOSINGS["balance_sheet"]
    if (
        not first.texts[0].startswith(("负债和", "负债及"))
        or closing.fullmatch(_metric_label(first.texts[0]))
        or not closing.fullmatch(_metric_label(combined))
        or not tail.texts[0]
        or any(tail.texts[1:])
        or len(first.boxes) != len(tail.boxes)
        or any(
            not left or not right or abs(left[0] - right[0]) > 3 or abs(left[2] - right[2]) > 3
            for left, right in zip(first.boxes, tail.boxes, strict=True)
        )
        or any(_reading(first, column, 1) is None for column in (-2, -1))
    ):
        return None
    return combined


def initialize_pdf_worker() -> None:
    """Initialize the PDF parser in the worker without loading a report."""
    with pymupdf.open() as doc:
        doc.new_page()


def scan_statement(data: bytes, *, digest: str, kind: str) -> CoveredStatement | ScanFailure:
    """Prove the bounded ruled-grid slice from original bytes, not indexed rows."""
    try:
        require_source_digest(data, digest)
    except OriginalSourceDigestError:
        return ScanFailure("source_digest_mismatch")
    if kind not in _TITLES or not data.startswith(b"%PDF-"):
        return ScanFailure("unsupported_source_or_statement")
    key = (digest, kind)
    if (cached := _statement_cache.get(key)) is not None:
        _statement_cache.move_to_end(key)
        return cached
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            scan = _scan(doc, digest, kind)
    except (RuntimeError, ValueError, TypeError):
        return ScanFailure("incomplete_native_read")
    if isinstance(scan, CoveredStatement):
        _statement_cache[key] = scan
        if len(_statement_cache) > _STATEMENT_CACHE_LIMIT:
            _statement_cache.popitem(last=False)
    return scan


def _adjustment_schedule_headings(
    page: pymupdf.Page, lines: Sequence[OriginalPdfRegion]
) -> set[OriginalPdfRegion]:
    """Identify balance sheet headings inside an applicable opening adjustment note."""
    subsections: list[OriginalPdfRegion] = []
    for i, line in enumerate(lines):
        text = _compact(line.quote)
        if _OPENING_ADJUSTMENT.search(text) or _OPENING_ADJUSTMENT_EXPLANATION.fullmatch(text):
            subsections.append(line)
        elif re.match(r"(?:\(\d+\)[.]?)?(?:19|20)\d{2}年起首次执行", text):
            next_line = next(
                (r for r in lines[i + 1 :] if r.bbox[1] >= line.bbox[3] - 1),
                None,
            )
            if (
                next_line
                and next_line.bbox[1] <= line.bbox[3] + 10
                and abs(next_line.bbox[0] - line.bbox[0]) <= 28
                and _OPENING_ADJUSTMENT_EXPLANATION.fullmatch(text + _compact(next_line.quote))
            ):
                bounds = pymupdf.Rect(line.bbox) | pymupdf.Rect(next_line.bbox)
                subsections.append(
                    replace(
                        line,
                        bbox=tuple(bounds),
                        quote=f"{line.quote}\n{next_line.quote}",
                    )
                )
    if len(subsections) != 1:
        return set()
    start = subsections[0].bbox[3]
    applicable = r"[☑✓√\uf052]适用□不适用"
    selections = [
        r
        for r in lines
        if 0 <= r.bbox[1] - start <= 40 and re.fullmatch(applicable, _compact(r.quote))
    ]
    narrative = _OPENING_ADJUSTMENT_EXPLANATION.fullmatch(_compact(subsections[0].quote))
    if narrative:
        if len(selections) > 1 or any(
            0 <= r.bbox[1] - start <= 40 and _NOT_APPLICABLE.fullmatch(_compact(r.quote))
            for r in lines
        ):
            return set()
        previous = selections[0].bbox[3] if len(selections) == 1 else start
        explanations = [
            r
            for r in lines
            if 0 <= r.bbox[1] - previous <= 25
            and _compact(r.quote) == "调整当年年初财务报表的原因说明"
        ]
    elif len(selections) == 1:
        explanations = [
            r
            for r in lines
            if 0 <= r.bbox[1] - selections[0].bbox[3] <= 40
            and re.fullmatch(r"调整情况说明[:：]", _compact(r.quote))
        ]
    else:
        return set()
    if len(explanations) != 1:
        return set()
    headings = [r for r in lines if _border(r)]
    schedules = set()
    tables = page.find_tables(strategy="lines").tables
    for i, heading in enumerate(headings):
        if _compact(heading.quote) not in {"合并资产负债表", "母公司资产负债表"}:
            continue
        if not 0 <= heading.bbox[1] - explanations[0].bbox[3] <= 160:
            continue
        high = headings[i + 1].bbox[1] if i + 1 < len(headings) else page.rect.height
        for table in tables:
            if (
                not heading.bbox[3] - 3 <= table.bbox[1] < min(high, heading.bbox[3] + 70)
                or table.bbox[3] > high
                or table.col_count != 4
                or table.row_count < 2
            ):
                continue
            item, closing, opening, difference = (
                _compact(cell or "") for cell in table.extract()[0]
            )
            closing_date, opening_date = _DATE.fullmatch(closing), _OPENING_DATE.fullmatch(opening)
            if (
                item == "项目"
                and difference == "调整数"
                and closing_date
                and opening_date
                and int(closing_date[1]) + 1 == int(opening_date[1])
                and (not narrative or opening_date[1] in _compact(subsections[0].quote))
            ):
                grid = _read_grid(page, table)
                if not isinstance(grid, Grid):
                    continue
                for row in grid.rows[1:]:
                    before = _reading(row, 1, 1)
                    after = _reading(row, 2, 1)
                    if not row.texts[0] or before is None or after is None:
                        continue
                    # Some schedules leave the difference blank on unchanged
                    # rows and print the first adjustment on a later page.
                    if _reading(row, 3, 1) is not None or (
                        narrative and selections and not row.texts[3] and before.yuan == after.yuan
                    ):
                        schedules.add(heading)
                        break
    return schedules


_OLD_CLOSE_DATE = re.compile(r"((?:19|20)\d{2})-12-31")
_NEW_START_DATE = re.compile(r"((?:19|20)\d{2})-0?1-0?1")


def _restatement_table_titles(
    page: pymupdf.Page, lines: Sequence[OriginalPdfRegion], titles: Sequence[OriginalPdfRegion]
) -> tuple[set[OriginalPdfRegion], set[OriginalPdfRegion]]:
    """Exclude report names physically printed as entries within a restatement schedule."""
    if not titles or not any("调整" in line.quote or "影响金额" in line.quote for line in lines):
        return set(), set()
    affected: set[OriginalPdfRegion] = set()
    restated: set[OriginalPdfRegion] = set()
    for table in page.find_tables(strategy="lines_strict").tables:
        contained = [title for title in titles if _inside(tuple(table.bbox), title.bbox)]
        if not contained or not 3 <= table.col_count <= 6 or table.row_count < 3:
            continue
        raw = [tuple(_compact(value or "") for value in row) for row in table.extract()]
        first = raw[0]
        current_policy_effect = (
            first == ("报表科目", "采用变更后会计政策减少报表项目金额", "")
            and raw[1] == ("", "合并利润表", "母公司利润表")
            and any(
                0 <= table.bbox[1] - line.bbox[3] <= 40
                and re.fullmatch(
                    r"上述会计政策变更对(?:19|20)\d{2}年度合并利润表及母公司利润表"
                    r"各项目的影响汇总如下[:：]",
                    _compact(line.quote),
                )
                for line in lines
            )
        )
        # The schedule groups the same pair of opening dates under each scope.
        opening_dates = raw[1][1:]
        paired_opening_dates = (
            first == ("受重要影响的报表项目名称", "合并资产负债表", "", "母公司资产负债表", "")
            and len(opening_dates) == 4
            and opening_dates[:2] == opening_dates[2:]
            and opening_dates[0] != opening_dates[1]
            and all(_OPENING_DATE.fullmatch(label) for label in opening_dates)
        )
        adjustment_columns = (
            (
                first[0] == "受重要影响的报表项目"
                and bool(re.fullmatch(r"(?:19|20)\d{2}年度影响金额", first[1]))
            )
            or (
                first[0] == "项目"
                and any(label in {"调整", "调整数"} for label in first)
                and any("重述" in label for label in first)
            )
            or paired_opening_dates
            or any("会计政策影响报表项目金额" in cell for cell in first)
            or (raw[1][1:4] == ("调整前", "调整金额", "调整后"))
            or (
                first == ("项目", "合并资产负债表", "母公司资产负债表")
                and any(
                    re.search(r"追溯调整后.{0,25}资产负债表金额如下", _compact(line.quote))
                    and 0 <= table.bbox[1] - line.bbox[3] <= 24
                    for line in lines
                )
            )
        )
        if not (adjustment_columns or current_policy_effect):
            continue
        for title in contained:
            if any(
                cell is not None
                and _inside(tuple(cell), title.bbox)
                and text == _compact(title.quote)
                for row, physical in zip(raw, table.rows, strict=True)
                for text, cell in zip(row, physical.cells, strict=True)
            ):
                affected.add(title)
                if adjustment_columns:
                    restated.add(title)
    return affected, restated


_MULTI_YEAR_SUMMARY = re.compile(r"第[一二三四五六七八九十\d]+节近[三四五345]年主要财务信息摘要")


def _summary_statement_titles(
    lines: Sequence[OriginalPdfRegion],
    titles: Sequence[OriginalPdfRegion],
    in_summary: bool,
) -> set[OriginalPdfRegion]:
    if not in_summary:
        return set()
    result = set()
    for title in titles:
        dates = [
            line
            for line in lines
            if 0 <= line.bbox[1] - title.bbox[3] <= 100
            and re.fullmatch(r"(?:19|20)\d{2}年", _compact(line.quote))
        ]
        if len({_compact(line.quote) for line in dates}) >= 3 and (
            max(line.bbox[1] for line in dates) - min(line.bbox[1] for line in dates) <= 4
        ):
            result.add(title)
    return result


def _dated_restatement_titles(
    lines: Sequence[OriginalPdfRegion], titles: Sequence[OriginalPdfRegion]
) -> set[OriginalPdfRegion]:
    """Bind two scope headings to adjacent old-closing/new-opening date columns."""
    if [_compact(title.quote) for title in titles] != ["合并资产负债表", "母公司资产负债表"]:
        return set()
    anchors = [
        line
        for line in lines
        if re.fullmatch(
            r"上述会计政策变更引起的追溯调整对本公司财务报表的主要影响如下[:：]",
            _compact(line.quote),
        )
    ]
    if len(anchors) != 1 or not 0 <= titles[0].bbox[1] - anchors[0].bbox[3] <= 35:
        return set()
    for title in titles:
        dates = [line for line in lines if 0 <= line.bbox[1] - title.bbox[3] <= 65]
        if not any(
            (before := _OLD_CLOSE_DATE.fullmatch(_compact(left.quote)))
            and (after := _NEW_START_DATE.fullmatch(_compact(right.quote)))
            and int(after[1]) == int(before[1]) + 1
            and left.bbox[2] < right.bbox[0]
            and abs(left.bbox[1] - right.bbox[1]) <= 3
            for left in dates
            for right in dates
        ):
            return set()
    return set(titles)


def _vertical_center(region: OriginalPdfRegion) -> float:
    return (region.bbox[1] + region.bbox[3]) / 2


def _underlined_columns(
    page: pymupdf.Page,
    lines: Sequence[OriginalPdfRegion],
    kind: str,
) -> tuple[GridRow, tuple[OriginalPdfRegion, ...]] | None:
    """Bind individually underlined period labels to separate pairs of subtotal rules."""
    notes = [region for region in lines if _NOTE_HEADER.fullmatch(_compact(region.quote))]
    if len(notes) > 1:
        return None
    note = notes[0] if notes else None
    if not lines:
        return None
    header = [region for region in lines if region.bbox[1] - lines[0].bbox[1] <= 45]
    period_pattern = (
        re.compile(r"(?:19|20)\d{2}年(?:12月31日)?")
        if kind == "balance_sheet"
        else re.compile(r"(?:19|20)\d{2}年(?:度)?")
    )
    years = sorted(
        (region for region in header if period_pattern.fullmatch(_compact(region.quote))),
        key=lambda region: region.bbox[0],
    )
    if len(years) != 2 or (note and note.bbox[2] + 6 >= years[0].bbox[0]):
        return None
    later = re.compile(r"12月31日|\((?:已重述|经重述|重述后|经审计)\)")
    columns = []
    for year in years:
        right = year.bbox[2]
        column = (
            year,
            *(
                region
                for region in header
                if (
                    0 < region.bbox[1] - year.bbox[1] <= 42
                    and abs(region.bbox[2] - right)
                    <= (6 if _compact(region.quote).startswith("(") else 2.5)
                    and later.fullmatch(_compact(region.quote))
                )
            ),
        )
        label = _compact(year.quote)
        if kind != "balance_sheet" and label.endswith("年"):
            label += "度"
        text = label + "".join(_compact(region.quote) for region in column[1:])
        if not (_DATE if kind == "balance_sheet" else _ANNUAL).fullmatch(
            re.sub(r"\((?:已重述|经重述|重述后|经审计)\)$", "", text)
        ):
            return None
        columns.append((column, text))
    section_labels = [
        region
        for region in header
        if kind == "balance_sheet"
        and note is not None
        and abs(_vertical_center(region) - _vertical_center(note)) <= 3
        and region.bbox[2] < note.bbox[0]
        and _UNDERLINED_BALANCE_LABEL.fullmatch(_compact(region.quote))
    ]
    header_lines = (
        *notes,
        *section_labels,
        *(region for column, _ in columns for region in column),
    )
    top = min(region.bbox[1] for region in header_lines)
    bottom = max(region.bbox[3] for region in header_lines)
    if (
        len(section_labels) > 1
        or years[1].bbox[2] - years[0].bbox[2] < 50
        or any(region.bbox[1] < bottom - 1 and region not in header_lines for region in lines)
    ):
        return None
    drawings = page.get_drawings()
    if any(
        d["rect"].width <= 2 and d["rect"].height >= 12 and d["rect"].y0 >= top for d in drawings
    ):
        return None
    rules = [
        drawing["rect"]
        for drawing in drawings
        if drawing["rect"].width >= 18
        and drawing["rect"].height <= 1
        and all(item[0] in {"l", "re"} for item in drawing["items"])
    ]

    def underlined(column: Sequence[OriginalPdfRegion]) -> bool:
        return any(
            abs(rule.x0 - region.bbox[0]) <= 3
            and -1.5 <= region.bbox[2] - rule.x1 <= 11
            and abs(rule.y0 - region.bbox[3]) <= 3
            for region in column
            for rule in rules
        )

    body_rules = [
        [
            rule
            for rule in rules
            if rule.y0 > bottom + 8 and -1.5 <= year.bbox[2] - rule.x1 <= 11 and rule.width >= 35
        ]
        for year in years
    ]
    pairs = [
        (left, right)
        for left in body_rules[0]
        for right in body_rules[1]
        if abs(left.y0 - right.y0) <= 1
        and left.x1 + 1 < right.x0
        and (note is None or left.x0 >= note.bbox[2] - 4)
    ]
    if not pairs or (
        not all(underlined(column) for column, _ in columns)
        and (
            len({round(left.y0 / 3) for left, _ in pairs}) < 3
            or abs(_vertical_center(years[0]) - _vertical_center(years[1])) > 2
        )
    ):
        return None
    first_left = min(pair[0].x0 for pair in pairs)
    second_left = min(pair[1].x0 for pair in pairs)
    note_left = note.bbox[0] - 20 if note is not None else first_left
    if note_left <= 0 or first_left < note_left:
        return None
    bounds = (
        (0.0, top, note_left, bottom),
        (note_left, top, first_left, bottom),
        (first_left, top, years[0].bbox[2], bottom),
        (second_left, top, years[1].bbox[2], bottom),
    )
    tokens = (
        (),
        ((note.quote, note.bbox),) if note else (),
        *(tuple((region.quote, region.bbox) for region in column) for column, _ in columns),
    )
    return (
        GridRow(
            page.number + 1,
            ("", _compact(note.quote) if note else "", *(text for _, text in columns)),
            bounds,
            tokens,
            "",
        ),
        header_lines,
    )


def _underlined_signatures(lines: Sequence[OriginalPdfRegion]) -> tuple[OriginalPdfRegion, ...]:
    """Read three aligned printed names with one role under each name."""
    if len(lines) >= 4:
        lead, *role_lines = lines[-4:]
        roles = sorted(role_lines, key=lambda region: region.bbox[0])
        if (
            _compact(lead.quote) in {"本财务报表由以下人士签署:", "本财务报表由以下人士签署："}
            and max(r.bbox[1] for r in roles) - min(r.bbox[1] for r in roles) <= 3
            and all(
                0 < role.bbox[1] - lead.bbox[3] <= 100
                and re.fullmatch(rf"{label}[:：](?:{_SIGNATURE_NAME})?", _compact(role.quote))
                for label, role in zip(
                    ("(?:公司)?法定代表人", "主管会计工作负责人", "会计机构负责人"),
                    roles,
                    strict=True,
                )
            )
        ):
            return tuple(lines[-4:])
    for size in (7, 6):
        names_and_roles = lines[-size:]
        if len(names_and_roles) != size:
            continue
        names = sorted(names_and_roles[:3], key=lambda region: region.bbox[0])
        roles = sorted(names_and_roles[3:6], key=lambda region: region.bbox[0])
        if (
            max(region.bbox[1] for region in names) - min(region.bbox[1] for region in names) <= 3
            and max(region.bbox[1] for region in roles) - min(region.bbox[1] for region in roles)
            <= 3
            and all(
                re.fullmatch(_SIGNATURE_NAME, _compact(name.quote))
                and abs(name.bbox[0] - role.bbox[0]) <= 2
                and 0 <= role.bbox[1] - name.bbox[3] <= 18
                for name, role in zip(names, roles, strict=True)
            )
            and _compact(roles[0].quote) in {"公司负责人", "法定代表人"}
            and _compact(roles[2].quote) == "会计机构负责人"
            and (
                (size == 6 and _compact(roles[1].quote) == "主管会计工作负责人")
                or (
                    size == 7
                    and _compact(roles[1].quote) == "主管会计工作的"
                    and _compact(lines[-1].quote) == "公司负责人"
                    and abs(lines[-1].bbox[0] - roles[1].bbox[0]) <= 2
                    and 0 <= lines[-1].bbox[1] - roles[1].bbox[3] <= 8
                )
            )
        ):
            return tuple(names_and_roles)
    return ()


def _reconciled_underlined_subtotals(
    page: pymupdf.Page,
    header: GridRow,
    unmatched: Sequence[tuple[int, OriginalPdfRegion]],
    labelled_cells: Sequence[Mapping[int, OriginalPdfRegion]],
) -> bool:
    """Accept unlabeled ruled subtotals only when both published amounts reconcile."""
    if not unmatched:
        return True
    if any(column == 1 or not _MONEY.fullmatch(_compact(line.quote)) for column, line in unmatched):
        return False
    current = [line for column, line in unmatched if column == 2]
    prior = [line for column, line in unmatched if column == 3]
    if len(current) != len(prior):
        return False
    rules = [
        d["rect"] for d in page.get_drawings() if d["rect"].height <= 1 and d["rect"].width >= 35
    ]
    for left, right in zip(current, prior, strict=True):
        if abs(_vertical_center(left) - _vertical_center(right)) > 2:
            return False
        low = min(left.bbox[1], right.bbox[1])
        preceding = [row for row in labelled_cells if row[0].bbox[3] < low]
        if not preceding or not {2, 3} <= preceding[-1].keys():
            return False
        group_start = next(
            (i for i in reversed(range(len(preceding))) if not {2, 3} & preceding[i].keys()),
            None,
        )
        group = preceding[group_start + 1 :] if group_start is not None else []
        values = (left, right)
        repeated = all(
            _compact(preceding[-1][column].quote) == _compact(value.quote)
            for column, value in enumerate(values, start=2)
        )
        if not repeated:
            if len(group) < 2 or any(not {2, 3} <= row.keys() for row in group):
                return False
            for column, value in enumerate(values, start=2):
                operands = tuple(
                    Decimal(0)
                    if _compact(row[column].quote) in {"-", "—", "–"}
                    else parse_number(row[column].quote)
                    for row in group
                )
                if None in operands or parse_number(value.quote) != sum(
                    amount for amount in operands if amount is not None
                ):
                    return False
        for value, column in ((left, 2), (right, 3)):
            original = preceding[-1][column]
            bounds = header.boxes[column]
            if bounds is None:
                return False
            top_rule = [
                rule
                for rule in rules
                if abs(rule.x1 - bounds[2]) <= 6
                and rule.x0 < value.bbox[0]
                and original.bbox[3] - 1 <= rule.y0 <= low
            ]
            bottom_rule = [
                rule
                for rule in rules
                if abs(rule.x1 - bounds[2]) <= 6
                and rule.x0 < value.bbox[0]
                and abs(rule.y0 - value.bbox[3]) <= 5
            ]
            if not 0 < value.bbox[1] - original.bbox[1] <= 24 or not top_rule or not bottom_rule:
                return False
    return True


def _underlined_body(
    page: pymupdf.Page,
    header: GridRow,
    lines: Sequence[OriginalPdfRegion],
) -> tuple[tuple[GridRow, ...], tuple[OriginalPdfRegion, ...]] | ScanFailure:
    """Assign body text only when each note or amount has one unambiguous row."""
    _, note, current, prior = header.boxes
    if note is None or current is None or prior is None:
        return ScanFailure("unproven_underlined_columns", header.page)
    labels = []
    enumerations = []
    supplementary = []
    for region in lines:
        text = _compact(region.quote)
        x0, _, x1, _ = region.bbox
        per_share = _PER_SHARE_AMOUNT.fullmatch(text)
        value_columns = [
            index
            for index, box in enumerate((current, prior), start=2)
            if box[0] - 1 <= x0 and abs(box[2] - x1) <= 7
        ]
        if len(value_columns) == 1 and (
            _MONEY.fullmatch(text) or per_share or text in {"-", "-*", "—", "–"}
        ):
            supplementary.append((value_columns[0], region))
        elif header.texts[1] and note[0] <= x0 < x1 <= note[2] + 3 and _NOTE_INDEX.fullmatch(text):
            supplementary.append((1, region))
        elif (
            x0 < note[0]
            and x1 <= note[2] + 1
            and re.search(r"[\u3400-\u9fff]", text)
            and not text.startswith(("注:", "注：", "单位", "币种", "金额单位"))
        ):
            if re.fullmatch(_NOTES_NUMBERING, text):
                enumerations.append(region)
            else:
                labels.append(region)
        else:
            return ScanFailure(
                "unbound_underlined_table_text", region.page_no, region.bbox, region.quote
            )
    for prefix in enumerations:
        adjacent = [
            i
            for i, label in enumerate(labels)
            if abs(_vertical_center(label) - _vertical_center(prefix)) <= 2
            and 0 <= label.bbox[0] - prefix.bbox[2] <= 22
        ]
        if len(adjacent) != 1:
            return ScanFailure("unbound_underlined_table_text", prefix.page_no, prefix.bbox)
        (index,) = adjacent
        label = labels[index]
        labels[index] = replace(
            label,
            quote=f"{prefix.quote} {label.quote}",
            bbox=(
                prefix.bbox[0],
                min(prefix.bbox[1], label.bbox[1]),
                label.bbox[2],
                max(prefix.bbox[3], label.bbox[3]),
            ),
        )
    cells: list[dict[int, OriginalPdfRegion]] = [{0: label} for label in labels]
    unmatched = []
    for column, region in supplementary:
        per_share = _PER_SHARE_AMOUNT.fullmatch(_compact(region.quote))
        candidates = [
            index
            for index, label in enumerate(labels)
            if abs(_vertical_center(label) - _vertical_center(region)) <= 5
            and (column != 1 or label.bbox[2] < region.bbox[0])
            and (not per_share or "每股收益" in label.quote)
        ]
        if not candidates:
            unmatched.append((column, region))
        elif len(candidates) != 1 or column in cells[candidates[0]]:
            return ScanFailure(
                "ambiguous_underlined_table_row", region.page_no, region.bbox, region.quote
            )
        else:
            cells[candidates[0]][column] = region
    if unmatched and not _reconciled_underlined_subtotals(page, header, unmatched, cells):
        _, first = unmatched[0]
        return ScanFailure("unbound_underlined_amount_row", first.page_no, first.bbox, first.quote)
    rows: list[GridRow] = []
    for label, row in zip(labels, cells, strict=True):
        tokens = tuple(((row[i].quote, row[i].bbox),) if i in row else () for i in range(4))
        texts = tuple(_compact(row[i].quote) if i in row else "" for i in range(4))
        boxes = tuple(
            (box[0], label.bbox[1], box[2], label.bbox[3]) if box is not None else None
            for box in header.boxes
        )
        if (
            rows
            and _WRAPPED_LABEL_TAIL.fullmatch(texts[0])
            and not any(rows[-1].texts[1:])
            and (previous := rows[-1].label_bbox) is not None
            and 5 <= label.bbox[0] - previous[0] <= 55
            and 0 <= label.bbox[1] - previous[3] <= 10
        ):
            lead = rows.pop()
            quote = f"{lead.label_quote}\n{label.quote}"
            label_box = previous[0], previous[1], max(previous[2], label.bbox[2]), label.bbox[3]
            rows.append(
                GridRow(
                    label.page_no,
                    (_compact(quote), *texts[1:]),
                    boxes,
                    (lead.tokens[0] + tokens[0], *tokens[1:]),
                    quote,
                    label_box,
                )
            )
        else:
            rows.append(GridRow(label.page_no, texts, boxes, tokens, label.quote, label.bbox))
    if not any(all(row.texts[-2:]) for row in rows):
        return ScanFailure("missing_underlined_amount_rows", header.page)
    return tuple(rows), tuple(region for _, region in unmatched)


def _underlined_rules_images(
    page: pymupdf.Page,
    header: GridRow,
    body: Sequence[OriginalPdfRegion],
) -> bool:
    """Allow narrow subtotal-rule images between text rows, including attached tips."""
    images = page.get_image_info(xrefs=True)
    if not images:
        return True
    _, _, current, prior = header.boxes
    start, _, current, prior = header.boxes
    if start is None or current is None or prior is None:
        return False
    strips: list[Box] = []
    tips: list[Box] = []
    for info in images:
        box = tuple(info["bbox"])
        left, top, right, bottom = box
        if (
            not current[0] - 12 <= left < right <= prior[2] + 2
            or top <= start[3]
            or not any(line.bbox[3] - 2 <= top <= line.bbox[3] + 12 for line in body)
            or any(_overlapping_boxes((left, top + 1, right, bottom), line.bbox) for line in body)
            or not (0 < bottom - top <= 2.3 and 0 < info["height"] <= 12)
        ):
            return False
        if bottom - top <= 0.75 and right - left <= 5:
            tips.append(box)
        elif left < current[2] and right >= prior[2] - 6 and right - left >= 90:
            strips.append(box)
        else:
            return False
    return all(
        any(left <= x0 <= right and top <= y0 < y1 <= bottom for left, top, right, bottom in strips)
        for x0, y0, _, y1 in tips
    )


def _underlined_prefix(
    page: pymupdf.Page,
    before_title: Sequence[OriginalPdfRegion],
) -> tuple[str, OriginalPdfRegion] | None:
    if len(before_title) not in {1, 2}:
        return None
    issuer = before_title[-1]
    if not _HEADER_COMPANY_NAME.fullmatch(_compact(issuer.quote)):
        return None
    if len(before_title) == 1:
        return "", issuer
    name = _compact(before_title[0].quote)
    return (
        (name, issuer)
        if (
            before_title[0].bbox[1] <= page.rect.height * 0.085
            and _UNDERLINED_RUNNING_TITLE.fullmatch(name)
        )
        else None
    )


def _next_unqualified_balance_title(
    page: pymupdf.Page,
    expected_year: str,
) -> OriginalPdfRegion | None:
    """Some reports group the three company-only statements after the consolidated set."""
    lines = _lines(page)
    for i, line in enumerate(lines[1:3], start=1):
        if (
            _compact(line.quote) == "资产负债表"
            and _underlined_prefix(page, lines[:i])
            and len(lines) >= i + 5
            and _compact(lines[i + 1].quote) == f"{expected_year}年12月31日"
            and chinese_amount_declaration(lines[i + 2].quote) is not None
            and _STATEMENT_NOTES_FOOTER.fullmatch(_compact(lines[-2].quote))
            and _underlined_columns(page, lines[i + 3 : -2], "balance_sheet") is not None
        ):
            return line
    return None


def _header_before_continued_audit(
    page: pymupdf.Page,
    lines: Sequence[OriginalPdfRegion],
    heading: OriginalPdfRegion,
    repeated: OriginalPdfRegion,
) -> tuple[OriginalPdfRegion, ...]:
    """Identify a duplicate page header printed above a continued audit opinion."""
    index = lines.index(heading)
    suffix = lines[index + 1 :]
    if (
        _compact(heading.quote) != _compact(repeated.quote)
        or _underlined_prefix(page, lines[:index]) is None
        or page.get_image_info()
        or len(suffix) < 5
        or not _DATE.fullmatch(_compact(suffix[0].quote))
        or chinese_amount_declaration(suffix[1].quote) is None
        or _compact(suffix[2].quote) != "审计报告(续)"
        or any(_NOTE_HEADER.fullmatch(_compact(region.quote)) for region in suffix)
        or page.find_tables(strategy="lines_strict").tables
    ):
        return ()
    signatures = tuple(
        region
        for region in suffix
        if re.fullmatch(rf"中国注册会计师[:：]{_SIGNATURE_NAME}", _compact(region.quote))
    )
    return (heading, suffix[2], *signatures) if len(signatures) == 2 else ()


def _scan_underlined_section(
    doc: pymupdf.Document,
    report_text: Sequence[_PageText],
    digest: str,
    kind: str,
    head: OriginalPdfRegion,
    end: OriginalPdfRegion,
    continuation: Mapping[int, OriginalPdfRegion],
    opening_adjustment: bool,
    restated: bool,
) -> CoveredStatement | ScanFailure | None:
    first_page = doc[head.page_no - 1]
    first_lines = report_text[head.page_no - 1].lines
    audit_header: tuple[OriginalPdfRegion, ...] = ()
    repeated = continuation.get(head.page_no + 1)
    if kind == "balance_sheet" and repeated is not None:
        audit_header = _header_before_continued_audit(first_page, first_lines, head, repeated)
        if audit_header:
            replay_lines = report_text[repeated.page_no - 1].lines
            previous_index, replay_index = first_lines.index(head), replay_lines.index(repeated)
            previous_masthead = first_lines[previous_index - 1 : previous_index + 3]
            replay_masthead = replay_lines[replay_index - 1 : replay_index + 3]
            if tuple(_compact(r.quote) for r in previous_masthead) != tuple(
                _compact(r.quote) for r in replay_masthead
            ):
                return None
            head, first_lines = repeated, replay_lines
            continuation = {
                number: title for number, title in continuation.items() if title != head
            }
    if not any(_STATEMENT_NOTES_FOOTER.fullmatch(_compact(region.quote)) for region in first_lines):
        return None
    after_continuation = max(continuation, default=head.page_no) + 1
    if kind == "cash_flow" and after_continuation < end.page_no:
        i = first_lines.index(head) + 1
        fiscal_year = (
            _ANNUAL.fullmatch(_compact(first_lines[i].quote)) if i < len(first_lines) else None
        )
        if fiscal_year and (
            parent_title := _next_unqualified_balance_title(
                doc[after_continuation - 1],
                fiscal_year[1],
            )
        ):
            end = parent_title
    if not 1 <= end.page_no - head.page_no <= _MAX_UNDERLINED_PAGES:
        return None
    if set(continuation) != set(range(head.page_no + 1, end.page_no)):
        return None
    grids: list[Grid] = []
    witnesses = list(audit_header)
    markers: list[_Footer] = []
    preamble: tuple[OriginalPdfRegion, ...] = ()
    issuer = ""
    note_footer = ""
    running_title = ""
    for number in range(head.page_no, end.page_no):
        page = doc[number - 1]
        lines = report_text[number - 1].lines
        title = head if number == head.page_no else continuation[number]
        index = lines.index(title)
        prefix = _underlined_prefix(page, lines[:index])
        if page.rotation or prefix is None:
            return None
        native_title, issuer_line = prefix
        caption = lines[index + 1 : index + 3]
        if len(caption) != 2 or not (
            (_DATE if kind == "balance_sheet" else _ANNUAL).fullmatch(_compact(caption[0].quote))
            and chinese_amount_declaration(caption[1].quote)
        ):
            return None
        marker = _footer(page, lines)
        if marker is None or marker.line != lines[-1] or marker.caption is not None:
            return None
        notes_footers = [
            r
            for r in lines[index + 3 : -1]
            if r.bbox[1] >= page.rect.height * 0.70
            and _STATEMENT_NOTES_FOOTER.fullmatch(_compact(r.quote))
        ]
        if len(notes_footers) != 1:
            return None
        (footer,) = notes_footers
        footer_index = lines.index(footer)
        after_footer = lines[footer_index + 1 : -1]
        if after_footer:
            roles = sorted(after_footer, key=lambda region: region.bbox[0])
            if (
                number != end.page_no - 1
                or len(roles) != 3
                or any(abs(role.bbox[1] - roles[0].bbox[1]) > 3 for role in roles)
                or not all(
                    re.fullmatch(rf"{label}[:：]{_SIGNATURE_NAME}", _compact(role.quote))
                    for label, role in zip(
                        ("(?:公司)?法定代表人", "主管会计工作负责人", "会计机构负责人"),
                        roles,
                        strict=True,
                    )
                )
            ):
                return ScanFailure("unverified_text_after_underlined_notes", number)
        elif footer.bbox[1] < page.rect.height * 0.81:
            return None
        native_issuer = _compact(issuer_line.quote)
        if not grids:
            issuer, note_footer, preamble = native_issuer, _compact(footer.quote), caption
            running_title = native_title
        elif (
            native_title != running_title
            or native_issuer != issuer
            or _compact(footer.quote) != note_footer
            or tuple(_compact(r.quote) for r in caption)
            != tuple(_compact(r.quote) for r in preamble)
            or not _matching_footer_page(marker, markers[-1], 1, vertical_tolerance=8)
            or marker.anchor_side != markers[-1].anchor_side
            or abs(marker.anchor_x - markers[-1].anchor_x) > 3
        ):
            return ScanFailure("unproven_underlined_continuation", number)
        table_lines = lines[index + 3 : footer_index]
        if (
            not grids
            and len(table_lines) > 2
            and 0 <= table_lines[1].bbox[1] - table_lines[0].bbox[3] <= 7
            and abs(table_lines[0].bbox[0] - table_lines[1].bbox[0]) <= 3
            and _STATEMENT_SUPPLEMENT_NOTICE.fullmatch(
                _compact(table_lines[0].quote + table_lines[1].quote)
            )
        ):
            witnesses.extend(table_lines[:2])
            table_lines = table_lines[2:]
        bound = _underlined_columns(page, table_lines, kind)
        if bound is None:
            return ScanFailure("unproven_underlined_columns", number) if grids else None
        header, header_lines = bound
        if not grids and not header.texts[1]:
            return None
        if _compact(caption[0].quote) != header.texts[-2].removesuffix("(经审计)") or (
            grids
            and (
                header.texts[-2:] != grids[0].rows[0].texts[-2:]
                or header.texts[1] not in {"", grids[0].rows[0].texts[1]}
            )
        ):
            return ScanFailure("unproven_underlined_continuation", number)
        body = tuple(region for region in table_lines if region not in header_lines)
        signatures = _underlined_signatures(body)
        if signatures and number != end.page_no - 1:
            return ScanFailure("nonterminal_underlined_signoff", number)
        trailing: list[OriginalPdfRegion] = []
        if signatures:
            body = body[: -len(signatures)]
            if body and _BOARD_APPROVAL.fullmatch(_compact(body[-1].quote)):
                trailing.append(body[-1])
                body = body[:-1]
            if kind == "income_statement" and header.texts[-1].endswith("(已重述)"):
                for width in range(1, 4):
                    parts = body[-width:]
                    restatement = _COMMON_CONTROL_RESTATEMENT.fullmatch(
                        "".join(_compact(part.quote) for part in parts)
                    )
                    if (
                        restatement
                        and restatement["year"] == header.texts[-2][:4]
                        and all(
                            abs(a.bbox[0] - b.bbox[0]) <= 3 and 0 <= b.bbox[1] - a.bbox[3] <= 6
                            for a, b in pairwise(parts)
                        )
                    ):
                        trailing.extend(parts)
                        body = body[:-width]
                        break
        if body and _AMOUNT_THRESHOLD_NOTE.fullmatch(_compact(body[-1].quote)):
            trailing.append(body[-1])
            body = body[:-1]
        if not _underlined_rules_images(page, header, body):
            return ScanFailure("image_intersects_statement", number)
        parsed_body = _underlined_body(page, header, body)
        if isinstance(parsed_body, ScanFailure):
            return parsed_body
        rows, subtotal_witnesses = parsed_body
        bbox = (
            min(region.bbox[0] for region in body),
            min(region.bbox[1] for region in header_lines),
            max(region.bbox[2] for region in (*body, *header_lines)),
            max(r.bbox[3] for r in body),
        )
        grids.append(Grid(number, bbox, (header, *rows), underlined_header=True))
        markers.append(marker)
        witnesses.extend(
            (
                title,
                issuer_line,
                *caption,
                *header_lines,
                *subtotal_witnesses,
                *trailing,
                *signatures,
                footer,
                *after_footer,
            )
        )
    end_page = doc[end.page_no - 1]
    boundary_lines = report_text[end.page_no - 1].lines
    boundary_prefix = _underlined_prefix(end_page, boundary_lines[: boundary_lines.index(end)])
    if boundary_prefix is None or (
        boundary_prefix[0] != running_title or _compact(boundary_prefix[1].quote) != issuer
    ):
        return ScanFailure("unproven_underlined_end_boundary", end.page_no)
    return _seal_statement(
        doc,
        report_text,
        digest,
        kind,
        head,
        end,
        grids,
        preamble,
        (tuple(marker.line for marker in markers),),
        (),
        (),
        (),
        (),
        (),
        tuple(witnesses),
        opening_adjustment,
        restated,
    )


def _scan(doc: pymupdf.Document, digest: str, kind: str) -> CoveredStatement | ScanFailure:
    if len(doc) > _MAX_PDF_PAGES:
        return ScanFailure("report_page_budget_exceeded")
    boundaries: list[OriginalPdfRegion] = []
    adjustment_headings: set[OriginalPdfRegion] = set()
    restatements: set[OriginalPdfRegion] = set()
    continuation_titles: dict[int, OriginalPdfRegion] = {}
    indexed_ranges: set[tuple[int, int]] = set()
    previous_title: OriginalPdfRegion | None = None
    scopes = {*_TITLES.values(), "母公司资产负债表", "母公司利润表", "母公司现金流量表"}
    summary = False
    report_text: list[_PageText] = []
    for index in range(len(doc)):
        page = doc[index]
        # Boundaries and later currency checks use the same physical text layer.
        text_page = page.get_textpage(flags=pymupdf.TEXTFLAGS_TEXT)
        lines = _lines(page, text_page)
        report_text.append(_PageText(text_page.extractText(), text_page.extractBLOCKS(), lines))
        for line in lines:
            if "第" not in line.quote or "节" not in line.quote:
                continue
            section_label = _compact(line.quote)
            if _REPORT_SECTION.match(section_label) and not re.search(r"…|\.{4}", section_label):
                summary = _MULTI_YEAR_SUMMARY.fullmatch(section_label) is not None
        boundaries_on_page = [(line, border) for line in lines if (border := _border(line))]
        if any(border == _TITLES[kind] for _, border in boundaries_on_page):
            index_pages = _audited_statement_index(doc, page, lines)
            if index_pages:
                indexed_ranges.add(index_pages[_TITLES[kind]])
                continue
        titles = [line for line, border in boundaries_on_page if border in scopes]
        schedules = set()
        if kind == "balance_sheet":
            dated = _dated_restatement_titles(lines, titles)
            restatements.update(dated)
            schedules = _adjustment_schedule_headings(page, lines) | dated
        adjusted_titles, comparative_titles = _restatement_table_titles(page, lines, titles)
        summary_titles = _summary_statement_titles(lines, titles, summary)
        restatements.update(comparative_titles)
        adjustment_headings.update(schedules)
        for region, border in boundaries_on_page:
            if region in schedules or region in adjusted_titles or region in summary_titles:
                continue
            if (
                border == _TITLES[kind]
                and previous_title is not None
                and _border(previous_title) == border
                and region.page_no == previous_title.page_no + 1
                and region.bbox[1] <= page.rect.height * 0.24
                and (
                    chinese_statement_continuation(region.quote, border)
                    or _compact(previous_title.quote) == _compact(region.quote)
                )
            ):
                continuation_titles[region.page_no] = region
            else:
                boundaries.append(region)
            previous_title = region
    opening = [i for i, r in enumerate(boundaries) if _border(r) == _TITLES[kind]]
    if len(indexed_ranges) == 1:
        (indexed,) = indexed_ranges
        if (len(opening) != 1 or boundaries[opening[0]].page_no == indexed[0]) and (
            raster_page := _indexed_raster_page(doc, indexed)
        ):
            return ScanFailure("raster_statement_requires_text_evidence", raster_page)
    if len(opening) != 1 or opening[0] + 1 >= len(boundaries):
        return ScanFailure("missing_or_ambiguous_boundary")
    head, end = boundaries[opening[0] : opening[0] + 2]
    continuation_titles = {
        number: title
        for number, title in continuation_titles.items()
        if head.page_no < number <= end.page_no
    }
    finished = _scan_underlined_section(
        doc,
        report_text,
        digest,
        kind,
        head,
        end,
        continuation_titles,
        any(r.page_no >= end.page_no for r in adjustment_headings),
        any(_border(r) == _TITLES[kind] for r in restatements),
    )
    if finished is not None:
        return finished
    if end.page_no - head.page_no >= _MAX_STATEMENT_PAGES:
        return ScanFailure("statement_page_budget_exceeded", head.page_no)
    page_lines = {
        pn: report_text[pn - 1].lines
        for pn in range(max(1, head.page_no - 2), min(len(doc), end.page_no + 2) + 1)
    }
    footers = {
        pn: marker
        for pn, lines in page_lines.items()
        if (marker := _footer(doc[pn - 1], lines)) is not None
    }
    heading_page = doc[head.page_no - 1]
    heading_lines = page_lines[head.page_no]
    issuer_anchor = _issuer_page_header(heading_lines, head, heading_page.rect.height)
    title_anchor = _parenthesized_running_title(
        heading_lines, heading_page.rect.height, head.bbox[1]
    )
    heading_images = heading_page.get_image_info(hashes=True)
    header_images = {
        key
        for image in heading_images
        if (key := _running_header_image(heading_page, image, heading_lines)) is not None
        and image["bbox"][3] < head.bbox[1]
    }
    separated_anchor = None
    short_header = any(
        r.bbox[3] <= heading_page.rect.height * 0.085
        and _SHORT_ANNUAL_HEADER.fullmatch(_compact(r.quote))
        for r in heading_lines
    )
    if (
        heading_images
        or short_header
        or any(
            r.bbox[3] <= heading_page.rect.height * 0.085
            and _ANNUAL_HEADER_LABEL.fullmatch(_compact(r.quote))
            for r in heading_lines
        )
    ):
        separated_anchor = _separated_annual_title(heading_page, heading_lines, head.bbox[1])
    separated_anchors = _separated_image_headers(heading_page, heading_images, separated_anchor)
    detached_title = separated_anchor is not None and (
        len(separated_anchor.title) == 2
        or _ANNUAL_HEADER_LABEL.fullmatch(_compact(separated_anchor.title[0].quote)) is not None
    )
    grids: list[Grid] = []
    preamble = list(issuer_anchor[-1:])
    footer_witnesses: list[tuple[OriginalPdfRegion, ...]] = []
    running_title_witnesses = []
    image_header_witnesses: list[ImageHeaderWitness] = []
    separated_title_witnesses: list[SeparatedTitleWitness] = []
    continuation_witnesses: list[OriginalPdfRegion] = []
    rebound_grid_pages: set[int] = set()
    notes_footer_anchor: OriginalPdfRegion | None = None
    common_control_note: tuple[OriginalPdfRegion, ...] = ()
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...] = ()
    detached_signature_page: int | None = None
    for pn in range(head.page_no, end.page_no + 1):
        page = doc[pn - 1]
        lines = page_lines[pn]
        if page.rotation or not lines:
            return ScanFailure("missing_or_rotated_page", pn)
        low = head.bbox[3] if pn == head.page_no else 0
        high = end.bbox[1] if pn == end.page_no else page.rect.height
        grid = _grid(page, low, high, statement=kind)
        if isinstance(grid, ScanFailure):
            return grid
        page_title = continuation_titles.get(pn)
        local_title = page_title or (end if pn == end.page_no and pn != head.page_no else None)
        issuer_header = (
            _paired_issuer_page_header(
                issuer_anchor,
                _issuer_page_header(lines, local_title, page.rect.height),
            )
            if local_title is not None
            else ()
        )
        repeated_caption: tuple[OriginalPdfRegion, ...] = ()
        if page_title is not None:
            if grid is None or not grids:
                return ScanFailure("unproven_page_continuation", pn)
            inherited = (*issuer_anchor, *_heading_caption(heading_lines, head, grids[0]))
            repeated = (*issuer_header, *_heading_caption(lines, page_title, grid))
            if (
                not any(
                    pattern.fullmatch(_compact(r.quote))
                    for r in inherited
                    for pattern in (_DATE, _CALENDAR, _ANNUAL)
                )
                or not (
                    issuer_anchor
                    or any(
                        _compact(r.quote).startswith(("编制单位:", "编制单位：")) for r in inherited
                    )
                )
                or sorted(_compact(r.quote) for r in inherited)
                != sorted(_compact(r.quote) for r in repeated)
                or grid.rows[0].texts != grids[0].rows[0].texts
                or not _footer_sequence(footers, pn - 1)
                or not _footer_sequence(footers, pn)
                or any(_CLOSINGS[kind].fullmatch(_metric_label(r.texts[0])) for r in grids[-1].rows)
            ):
                return ScanFailure("unproven_page_continuation", pn)
            repeated_caption = (page_title, *repeated)
            if not continuation_witnesses:
                continuation_witnesses.extend((head, *inherited))
            continuation_witnesses.extend(repeated_caption)
            if issuer_header and chinese_statement_continuation(page_title.quote, _TITLES[kind]):
                rebound_grid_pages.add(pn)
        if pn == head.page_no and grid is not None:
            caption = _heading_caption(heading_lines, head, grid)
            if grid.framed_header or any(
                line.bbox[1] < low
                and (
                    _DATE.fullmatch(_compact(line.quote))
                    or _CALENDAR.fullmatch(_compact(line.quote))
                )
                for line in caption
            ):
                # PDF font bounds can extend into the physically separate caption.
                low = (head.bbox[1] + head.bbox[3]) / 2
        repeated_title = None
        if (
            title_anchor is not None
            and pn > head.page_no
            and abs(page.rect.width - heading_page.rect.width) <= 2
            and abs(page.rect.height - heading_page.rect.height) <= 2
        ):
            title = _parenthesized_running_title(
                lines, page.rect.height, grid.bbox[1] if grid else high
            )
            if (
                title is not None
                and _compact(title.quote) == _compact(title_anchor.quote)
                and all(
                    abs(left - right) <= 3
                    for left, right in zip(title.bbox, title_anchor.bbox, strict=True)
                )
            ):
                repeated_title = title
        page_images = heading_images if pn == head.page_no else page.get_image_info(hashes=True)
        separated_titles: set[OriginalPdfRegion] = set()
        separated_headers = {}
        if pn > head.page_no and (
            detached_title or short_header or (separated_anchors and page_images)
        ):
            header = _separated_annual_title(page, lines, grid.bbox[1] if grid else high)
            if (
                header is not None
                and separated_anchor is not None
                and separated_anchor.matches_title(header)
                and (not short_header or _footer_sequence(footers, pn))
            ):
                separated_titles.update(header.title)
                if not separated_title_witnesses:
                    separated_title_witnesses.append(separated_anchor)
                separated_title_witnesses.append(header)
            for key, witness in _separated_image_headers(page, page_images, header).items():
                if key in separated_anchors:
                    separated_headers[witness.bbox, witness.image_digest] = (
                        separated_anchors[key],
                        witness,
                    )
        for image in page_images:
            _, y0, _, y1 = image["bbox"]
            if y0 >= high or y1 <= low:
                continue
            image_proof = separated_headers.get((tuple(image["bbox"]), image["digest"].hex()))
            if image_proof is not None and (grid is None or y1 <= grid.bbox[1]):
                separated_titles.update(image_proof[1].title)
                image_header_witnesses.extend(
                    w for w in image_proof if w not in image_header_witnesses
                )
                continue
            if (
                grid is not None
                and y1 + 8 < grid.bbox[1]
                and _running_header_image(page, image, lines) in header_images
            ):
                continue
            if (
                continuation_titles
                and _footer_sequence(footers, pn)
                and (
                    banner := _facing_page_banner(
                        doc,
                        page,
                        image,
                        lines,
                        grid.bbox[1] if grid else high,
                    )
                )
            ):
                image_header_witnesses.append(banner)
                continue
            return ScanFailure("image_intersects_statement", pn, tuple(image["bbox"]))
        outside = [
            r
            for r in lines
            # Adjacent native lines can have slightly overlapping font bounds.
            if low <= r.bbox[1] + 2
            and low <= (r.bbox[1] + r.bbox[3]) / 2
            and r.bbox[1] < high
            and (
                grid is None
                or not (
                    grid.bbox[1] <= (r.bbox[1] + r.bbox[3]) / 2 < grid.bbox[3]
                    or (not grid.framed_header and grid.bbox[1] <= r.bbox[1] <= grid.bbox[3])
                )
            )
        ]
        if kind == "income_statement" and grid is not None and not common_control_note:
            common_control_note = _common_control_note(grid, end, outside)
        last_grid = grid or (grids[-1] if grids else None)
        if (
            kind == "income_statement"
            and grid is None
            and not common_control_note
            and pn == end.page_no
            and last_grid is not None
            and last_grid.page == pn - 1
            and last_grid.bbox[3] >= doc[pn - 2].rect.height * 0.82
            and (footer_sequence := _footer_sequence(footers, pn))
            and any(line.page_no == pn - 1 for line in footer_sequence)
        ):
            footer = footers[pn]
            content = [
                line
                for line in outside
                if line not in separated_titles
                and line not in (footer.line, footer.caption)
                and line != repeated_title
                and not _running_title(line, page.rect.height)
            ]
            common_control_note = _common_control_note(
                last_grid,
                end,
                content,
                next_page_top_limit=page.rect.height * 0.17,
            )
        signatures = (
            _signed_grid_page(grid, outside)
            if grid is not None and (page_title is not None or pn + 1 in continuation_titles)
            else ()
        )
        signature_after_close = bool(
            last_grid and _CLOSINGS[kind].fullmatch(_metric_label(last_grid.rows[-1].texts[0]))
        ) or bool(
            kind == "balance_sheet"
            and grid
            and grids
            and _split_balance_closing(grids[-1], grid, end.page_no)
        )
        role_signoff = (
            _role_signoff(grid, outside) if grid is not None and signature_after_close else ()
        )
        wrapped_signature = (
            _wrapped_grid_signature(grid, outside)
            if grid is not None and signature_after_close
            else ()
        )
        notes_footer = (
            _ruled_notes_footer(grid, outside, footers.get(pn))
            if grid is not None and _footer_sequence(footers, pn)
            else None
        )
        if notes_footer is not None:
            if not grids:
                notes_footer_anchor = notes_footer
            elif (
                notes_footer_anchor is None
                or _compact(notes_footer.quote) != _compact(notes_footer_anchor.quote)
                or abs(notes_footer.bbox[0] - notes_footer_anchor.bbox[0]) > 4
            ):
                notes_footer = None
        signoff_lines = (
            _signature_lines_after_grid(grid, outside, notes_footer)
            if signature_after_close and grid is not None and notes_footer is not None
            else ()
        )
        if notes_footer:
            footer_witnesses.append((notes_footer, *_footer_sequence(footers, pn)))
        if signoff_lines:
            footer_witnesses.append(signoff_lines)
        combined_signoff_anchor = (
            common_control_note[-1].bbox[3]
            if common_control_note and common_control_note[-1].page_no == pn
            else grid.bbox[3]
            if grid is not None
            else None
        )
        detached_signatures: tuple[OriginalPdfRegion, ...] = ()
        if (
            grid is None
            and signature_after_close
            and pn in {end.page_no - 1, end.page_no}
            and last_grid is not None
            and last_grid.page == pn - 1
            and _footer_sequence(footers, pn)
        ):
            footer = footers[pn]
            peers = tuple(
                line
                for line in outside
                if line not in separated_titles
                and line not in (footer.line, footer.caption)
                and line != repeated_title
                and not _running_title(line, page.rect.height)
            )
            if _detached_grid_signature(peers):
                detached_signatures = peers
                detached_signature_page = pn
        for r in outside:
            if (
                r
                in (
                    *common_control_note,
                    *clipped_signature_witnesses,
                    *repeated_caption,
                    *signatures,
                    *role_signoff,
                    *wrapped_signature,
                    *signoff_lines,
                    *issuer_header,
                    *detached_signatures,
                )
                or r == notes_footer
                or _running_title(r, page.rect.height)
            ):
                continue
            if (
                continuation_titles
                and _footer_sequence(footers, pn)
                and _section_masthead(r, heading_lines, page.rect.width, page.rect.height)
            ):
                continue
            if r in separated_titles:
                continue
            if r == repeated_title:
                running_title_witnesses.append(r)
                continue
            if (
                pn in footers
                and r in (footers[pn].line, footers[pn].caption)
                and (grid is None or r.bbox[1] >= grid.bbox[3])
            ):
                footer_proof = _footer_sequence(footers, pn)
                if footer_proof:
                    footer_witnesses.append(footer_proof)
                    continue
            if (
                signature_after_close
                and (grid is None or r.bbox[1] >= grid.bbox[3] - 1)
                and (
                    _SIGNATURE.fullmatch(_compact(r.quote))
                    or (
                        _COMBINED_SIGNATURE.fullmatch(_compact(r.quote))
                        and (
                            (last_grid and last_grid.framed_header)
                            or (
                                combined_signoff_anchor is not None
                                and -1 <= r.bbox[1] - combined_signoff_anchor <= 36
                            )
                        )
                    )
                )
            ):
                continue
            if kind == "income_statement" and grid is not None and signature_after_close:
                signature_proof = _clipped_signature(
                    r,
                    grid,
                    end,
                    outside,
                    {
                        page_no: page_lines[page_no]
                        for page_no in range(end.page_no, min(len(doc), end.page_no + 1) + 1)
                    },
                )
                if signature_proof:
                    clipped_signature_witnesses = signature_proof
                    continue
            if not grids and (grid is None or r.bbox[1] < grid.bbox[1]) and _preamble(r):
                preamble.append(r)
            else:
                return ScanFailure("uncovered_native_text_between_boundaries", pn, r.bbox, r.quote)
        if grid is None:
            # A heading at the end of a page may precede the first grid by exactly one page.
            if pn == head.page_no and pn < end.page_no and head.bbox[1] >= page.rect.height * 0.75:
                continue
            if detached_signatures or (
                pn == end.page_no
                and grids
                and (grids[-1].page == pn - 1 or detached_signature_page == pn - 1)
            ):
                continue
            return ScanFailure("missing_ruled_grid", pn)
        if grids:
            previous = grids[-1]
            continuation = (
                (
                    previous.framed_header
                    and grid.framed_header
                    and previous.rows[0].texts == grid.rows[0].texts
                    and bool(_footer_sequence(footers, previous.page))
                    and bool(_footer_sequence(footers, pn))
                )
                if previous.framed_header or grid.framed_header
                else previous.bbox[3] >= doc[previous.page - 1].rect.height * 0.78
            )
            if (
                pn != previous.page + 1
                or grid.bbox[1] > page.rect.height * 0.25
                or not (continuation or repeated_caption)
            ):
                return ScanFailure("unproven_page_continuation", pn)
        elif pn == head.page_no:
            if grid.bbox[1] > head.bbox[3] + 130:
                return ScanFailure("grid_not_near_statement_heading", pn)
        elif grid.bbox[1] > page.rect.height * 0.25:
            return ScanFailure("detached_heading_has_no_early_grid", pn)
        grids.append(grid)
    if not grids:
        return ScanFailure("missing_ruled_grid")
    return _seal_statement(
        doc,
        report_text,
        digest,
        kind,
        head,
        end,
        grids,
        preamble,
        tuple(footer_witnesses),
        common_control_note,
        clipped_signature_witnesses,
        (title_anchor, *running_title_witnesses)
        if title_anchor is not None and running_title_witnesses
        else (),
        tuple(image_header_witnesses),
        tuple(separated_title_witnesses),
        tuple(continuation_witnesses),
        any(r.page_no >= end.page_no for r in adjustment_headings),
        any(_border(r) == _TITLES[kind] for r in restatements),
        rebound_grid_pages,
    )


def _seal_statement(
    doc: pymupdf.Document,
    report_text: Sequence[_PageText],
    digest: str,
    kind: str,
    head: OriginalPdfRegion,
    end: OriginalPdfRegion,
    grids: Sequence[Grid],
    preamble: Sequence[OriginalPdfRegion],
    footer_witnesses: tuple[tuple[OriginalPdfRegion, ...], ...],
    common_control_note: tuple[OriginalPdfRegion, ...],
    clipped_signature_witnesses: tuple[OriginalPdfRegion, ...],
    running_title_witnesses: tuple[OriginalPdfRegion, ...],
    image_header_witnesses: tuple[ImageHeaderWitness, ...],
    separated_title_witnesses: tuple[SeparatedTitleWitness, ...],
    continuation_witnesses: tuple[OriginalPdfRegion, ...],
    has_opening_adjustment: bool,
    restated_comparison: bool,
    rebound_grid_pages: set[int] | frozenset[int] = frozenset(),
) -> CoveredStatement | ScanFailure:
    first = grids[0].rows[0]
    underlined = grids[0].underlined_header
    header_label = "" if underlined else "项目"
    if (
        first.texts[0] != header_label
        or (len(first.texts) == 4 and not _NOTE_HEADER.fullmatch(first.texts[1]))
        or any(box is None for box in first.boxes)
    ):
        return ScanFailure("missing_or_unsupported_header", first.page)
    first_data = next(
        (row for grid in grids for row in grid.rows if row.texts[0] and row.texts[0] != "项目"),
        None,
    )
    openings = {
        "balance_sheet": {"流动资产", "流动资产:", "流动资产：", "货币资金"},
        "cash_flow": {
            "经营活动产生的现金流量",
            "经营活动产生的现金流量:",
            "经营活动产生的现金流量：",
            "销售商品、提供劳务收到的现金",
        },
        "income_statement": {"营业总收入", "营业收入"},
    }
    if first_data is None or _metric_label(first_data.texts[0]) not in openings[kind]:
        return ScanFailure("statement_opening_not_verified", first.page)
    headers = (first.texts[-2], first.texts[-1])
    presentation = read_a_share_presentation(
        (doc[index], page_text.blocks) for index, page_text in enumerate(report_text)
    )
    report_period = _explicit_report_period(doc, presentation)
    if isinstance(report_period, ScanFailure):
        return report_period
    prior_header = re.sub(r"\((?:已重述|经重述|重述后)\)$", "", headers[1])
    binding_headers = headers[0].removesuffix("(经审计)"), prior_header.removesuffix("(经审计)")
    if kind != "balance_sheet" and all(_ANNUAL_YEAR.fullmatch(label) for label in binding_headers):
        if not any(_ANNUAL.fullmatch(_compact(region.quote)) for region in preamble):
            return ScanFailure("unproven_calendar_columns", first.page)
        binding_headers = binding_headers[0] + "度", binding_headers[1] + "度"
    restated_comparison = restated_comparison or prior_header != headers[1]
    opening_witnesses: tuple[OriginalPdfRegion, ...] = ()
    opening_comparison_blocked = False
    if kind == "balance_sheet" and (opening_date := _OPENING_DATE.fullmatch(binding_headers[1])):
        opening_year = int(opening_date[1])
        if opening_year <= 1900 or binding_headers[0] != f"{opening_year}年12月31日":
            return ScanFailure("unproven_opening_balance_equivalence", first.page)
        binding_headers = binding_headers[0], f"{opening_year - 1}年12月31日"
        if not has_opening_adjustment:
            opening_witnesses = _opening_balance_witnesses(doc, head, end, first, opening_year)
        opening_comparison_blocked = not opening_witnesses
    years = _years(kind, binding_headers, preamble, report_period)
    report_title_witness = None
    period_support: tuple[OriginalPdfRegion, ...] = ()
    dated_column = _DATE if kind == "balance_sheet" else _ANNUAL
    if (
        years is None
        and all(dated_column.fullmatch(label) for label in binding_headers)
        and (report_period is None or report_period[1] is None)
    ):
        binding = _annual_title_and_calendar(doc, head, end)
        if binding is not None and (report_period is None or binding[0] == report_period[0]):
            year, calendar, report_title_witness, period_support = binding
            years = _years(kind, binding_headers, preamble, (year, calendar))
    if years is None:
        return ScanFailure("unproven_calendar_columns", first.page)
    resolved_years, period_witness = years
    if has_opening_adjustment and headers == ("期末余额", "期初余额"):
        opening_comparison_blocked = True
    if headers == ("期末余额", "期初余额") and period_witness not in preamble:
        restatement = None if has_opening_adjustment else _no_restatement(doc, head.page_no)
        policy = (
            ()
            if restatement is None
            else _no_opening_adjustment_selection(doc, end.page_no, resolved_years[0])
        )
        if restatement and policy:
            opening_witnesses = (*restatement, *policy)
        else:
            opening_comparison_blocked = True
    declarations = [
        (r, d) for r in preamble if (d := chinese_amount_declaration(r.quote)) is not None
    ]
    scales = set().union(*(d[1] for _, d in declarations))
    currencies = set().union(*(d[0] for _, d in declarations))
    if len(scales) != 1 or currencies - {"CNY"}:
        return ScanFailure("missing_or_conflicting_unit", first.page)
    scale = scales.pop()
    currency = next((r for r, d in declarations if d[0] == {"CNY"}), None)
    currency_support: tuple[OriginalPdfRegion, ...] = ()
    if currency is None and presentation:
        currency = presentation.currency
        currency_support = presentation.currency_support
        if currency is None and scale in (1, 10_000):
            glossary = presentation.glossary_currency
            glossary_proof = (
                glossary
                if glossary and glossary.page_no < head.page_no
                else _ruled_glossary_currency(doc, head.page_no, report_text=report_text)
            )
            if isinstance(glossary_proof, ScanFailure):
                return glossary_proof
            currency = glossary_proof
    if currency is None and presentation is not None and kind == "balance_sheet" and scale == 1:
        audit_currency = _audited_notes_currency(doc, head, end.page_no, resolved_years[0]) or (
            _audit_currency_witnesses(doc, head, resolved_years[0])
        )
        if audit_currency:
            currency, *support = audit_currency
            currency_support = tuple(support)
    if (
        currency is None
        and presentation is not None
        and scale == 1
        and (witnesses := _report_fx_currency_witnesses(doc, report_text, end.page_no))
    ):
        currency, *support = witnesses
        currency_support = tuple(support)
    if currency is None:
        return ScanFailure("missing_cny_witness", first.page)
    rows = []
    joined_tail_page = None
    split_closing = (
        _split_balance_closing(grids[-2], grids[-1], end.page_no)
        if kind == "balance_sheet" and len(grids) >= 2
        else None
    )
    for grid_index, grid in enumerate(grids):
        glyphs = _GlyphQuotes(doc[grid.page - 1])
        standard_header = grid.rows[0] if grid.page in rebound_grid_pages else first
        for i, row in enumerate(grid.rows):
            reference = standard_header
            if (
                (peer := grid.paired_header) is not None
                and peer.boxes[0] is not None
                and row.boxes[0] is not None
                and row.boxes[0][0] >= peer.boxes[0][0] - 1
            ):
                reference = peer
            if len(row.texts) != len(first.texts):
                return ScanFailure("column_count_change", row.page)
            # Ruled amount cells may be merged on a section-label row; wherever
            # an amount column exists, it must follow its verified column header.
            for later, start in zip(row.boxes[-2:], reference.boxes[-2:], strict=True):
                if (
                    not underlined
                    and later
                    and start
                    and (abs(later[0] - start[0]) > 3 or abs(later[2] - start[2]) > 3)
                ):
                    return ScanFailure("amount_column_geometry_changed", row.page)
            if row.texts[0] == "项目" or (underlined and i == 0):
                if i != 0 or (not underlined and row.texts != first.texts):
                    return ScanFailure("period_header_changed", row.page)
                continue
            if not row.texts[0] and any(row.texts[-2:]):
                return ScanFailure("amount_row_without_printed_label", row.page)
            if i == 1 and row.page == joined_tail_page:
                continue
            if split_closing:
                if grid_index == len(grids) - 1:
                    continue  # The sole tail was bound to the preceding amount row.
                if grid_index == len(grids) - 2 and i == len(grid.rows) - 1:
                    rows.append(
                        AuditRow(
                            row.page,
                            split_closing,
                            (_reading(row, -2, scale), _reading(row, -1, scale)),
                            (_label_fragment(row), _label_fragment(grids[-1].rows[0])),
                        )
                    )
                    continue
            if (
                kind == "balance_sheet"
                and i == len(grid.rows) - 1
                and is_split_equity_total_start(row.texts[0])
            ):
                continuation = (
                    _continued_equity_row(row, grids[grid_index + 1], first, scale)
                    if grid_index + 1 < len(grids)
                    else None
                )
                if continuation is None:
                    return ScanFailure("unproven_split_equity_total", row.page)
                rows.append(continuation)
                joined_tail_page = row.page + 1
                continue
            if (
                kind == "income_statement"
                and i == len(grid.rows) - 1
                and _SPLIT_PROFIT_TOTAL.fullmatch(row.texts[0])
            ):
                continuation = (
                    _continued_profit_total(row, grids[grid_index + 1], first, scale)
                    if grid_index + 1 < len(grids)
                    else None
                )
                if continuation is None:
                    return ScanFailure("unproven_split_profit_total", row.page)
                rows.append(continuation)
                joined_tail_page = row.page + 1
                continue
            if row.texts[0]:
                if underlined and kind == "income_statement" and "每股收益" in row.texts[0]:
                    rows.append(AuditRow(row.page, row.texts[0], (None, None)))
                else:
                    rows.append(_citable_row(row, scale, glyphs))
    if len(rows) > _MAX_ROWS:
        return ScanFailure("statement_row_budget_exceeded")
    closings = [
        i
        for i, row in enumerate(rows)
        if _CLOSINGS[kind].fullmatch(_metric_label(row.label))
        or (
            underlined
            and kind == "income_statement"
            and _BASIC_AND_DILUTED.fullmatch(_metric_label(row.label))
        )
    ]
    if closings != [len(rows) - 1] or not rows:
        return ScanFailure("missing_repeated_or_nonterminal_closing", grids[-1].page)
    return CoveredStatement(
        digest,
        kind,
        head,
        end,
        rows[-1].page,
        headers,
        resolved_years,
        scale,
        period_witness,
        currency,
        tuple(g.page for g in grids),
        footer_witnesses,
        common_control_note,
        clipped_signature_witnesses,
        tuple(rows),
        running_title_witnesses,
        image_header_witnesses,
        separated_title_witnesses,
        continuation_witnesses,
        report_title_witness,
        opening_witnesses,
        currency_support,
        opening_comparison_blocked,
        restated_comparison,
        period_support,
    )
