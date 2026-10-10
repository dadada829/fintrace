"""私有原件上的辅助草案与自动回读；不签独立复核、不运行候选、不返回逐题内容。"""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal
from xml.etree.ElementTree import Element

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf

from app.ingest.parser import parse_document
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_annotation_source_parts import (
    SourcePart,
    assignment_documents,
    documents_preserved,
    shared_resources,
    validated_parts,
    verify_part_link,
)
from scripts.p3_evidence_match import SourceCatalog, SourceContext, SourceUnit
from scripts.p3_gold_contract import (
    AccessManifest,
    Case,
    Document,
    FactTruth,
    FinancialIdentity,
    GoldManifest,
    Locator,
    NegativeControl,
    Source,
    canonical_sha256,
    content_sha256,
    normalize_quote,
)
from scripts.p3_owner_annotation_workspace import (
    content_valid,
    prepare_root,
    read_object,
)
from scripts.p3_seal_contract import private_path
from scripts.p3_seal_holdout import owner_file
from scripts.p3_split_gold import write_new

ORIGIN = "AI 辅助原件草案；DOM/PDF 原生字层自动回读；独立语义/人工复核待完成。"
METRICS: dict[str, tuple[str, list[str], Literal["point_in_time", "duration"]]] = {
    "total_assets": (
        "Assets",
        ["资产总计", "资产合计", "totalassets"],
        "point_in_time",
    ),
    "total_liabilities": (
        "Liabilities",
        ["负债合计", "负债总计", "totalliabilities"],
        "point_in_time",
    ),
    "total_revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax|Revenues|SalesRevenueNet",
        [
            "营业收入",
            "营业总收入",
            "totalrevenue",
            "totalrevenues",
            "netrevenues",
            "revenues",
            "revenue",
        ],
        "duration",
    ),
    "net_income": (
        "NetIncomeLoss|ProfitLoss",
        ["净利润", "netincome", "netincomeloss"],
        "duration",
    ),
    "operating_income": (
        "OperatingIncomeLoss",
        ["营业利润", "operatingincome"],
        "duration",
    ),
}
TOPICS = (
    ("cybersecurity", "cybersecurity", "cybersecurity risks", "网络安全"),
    ("competition", "competition", "competition", "竞争"),
    ("credit", "credit risk", "credit risk", "信用风险"),
    ("liquidity", "liquidity risk", "liquidity risk", "流动性风险"),
    ("market", "market risk", "market risk", "市场风险"),
    ("exchange", "exchange rate", "exchange rate risk", "汇率风险"),
)


def compact(text: str) -> str:
    return re.sub(r"[\s:：、，,.。()（）\-—]+", "", text).lower()


def original_number(text: str) -> Decimal:
    raw = re.sub(r"[\s,$￥¥]", "", text)
    if raw.startswith("(") and raw.endswith(")"):
        raw = "-" + raw[1:-1]
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", raw):
        raise ValueError("not_an_original_numeric_cell")
    return Decimal(raw)


def original_date(text: str) -> str:
    value = re.sub(r"\s+", " ", text).strip()
    for pattern in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    raise ValueError("original_date_not_parseable")


def metric_from_label(text: str) -> str | None:
    value = re.sub(r"^[一二三四五六七八九十]+", "", compact(text))
    for key, spec in METRICS.items():
        if any(
            value == alias or (not alias.isascii() and value.startswith(alias)) for alias in spec[1]
        ):
            return key
    return None


def locator(kind: str, **values: Any) -> Locator:
    return Locator.model_validate(
        dict.fromkeys(("source_anchor", "page", "bbox", "table_ordinal", "row", "col"))
        | {"kind": kind}
        | values
    )


def dom_chain(dom: OriginalDOM, node: Element) -> str:
    parts = []
    while node is not dom.root:
        parent = dom.parents[node]
        siblings = list(parent)
        ordinal = sum(s.tag == node.tag for s in siblings[: siblings.index(node)]) + 1
        parts.append(f"{node.tag}[{ordinal}]")
        node = parent
    return ">".join(reversed(parts))


def native_paragraphs(page: Any) -> list[tuple[list[float], str]]:
    blocks = [b for b in page.get_text("blocks") if len(b) >= 7 and b[6] == 0]
    result = []
    for index, block in enumerate(blocks):
        box = [float(x) for x in block[:4]]
        quote = str(block[4]).strip()
        for following in blocks[index + 1 : index + 9]:
            if quote.endswith("。") or len(quote) >= 4500:
                break
            next_box = [float(x) for x in following[:4]]
            height = max(1.0, next_box[3] - next_box[1])
            if not (0 <= next_box[1] - box[3] <= height * 1.5 and abs(next_box[0] - box[0]) <= 18):
                break
            quote += "\n" + str(following[4]).strip()
            box = [
                min(box[0], next_box[0]),
                min(box[1], next_box[1]),
                max(box[2], next_box[2]),
                max(box[3], next_box[3]),
            ]
        if 90 <= len(quote) <= 4500 and quote.endswith("。"):
            # 同页连续字层只产生草案；跨块语义边界必须由独立复核者确认。
            clipped = page.get_text("text", clip=pymupdf.Rect(box)).strip()
            if normalize_quote(clipped) == normalize_quote(quote):
                result.append((box, quote))
    return result


def statement_headings(page: Any) -> list[tuple[float, float, str]]:
    result = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = compact("".join(span["text"] for span in line["spans"]))
            if len(text) > 80:
                continue
            title = re.sub(r"^[一二三四五六七八九十\d]+", "", text)
            if not re.fullmatch(
                r"(?:合并(?:(?:及|和)(?:本)?(?:银行|行|公司|母公司))?|母公司)(?:资产负债表|利润表)(?:续)?",
                title,
            ):
                continue
            if "合并" in text and ("资产负债表" in text or "利润表" in text):
                result.append((float(line["bbox"][1]), float(line["bbox"][3]), "consolidated"))
            elif "母公司资产负债表" in text or "母公司利润表" in text:
                result.append((float(line["bbox"][1]), float(line["bbox"][3]), "parent"))
    return result


class NativeReplay:
    """源格真值来自原 DOM 或 PDF clip；生产解析仅用于 HTML 正文锚点。"""

    def __init__(self) -> None:
        self.units: dict[str, SourceUnit] = {}
        self.contexts: dict[str, SourceContext] = {}
        self.origins: dict[str, dict[str, Any]] = {}
        self.raw: dict[str, bytes] = {}
        self.doms: dict[str, OriginalDOM] = {}
        self.pdfs: dict[str, Any] = {}
        self.diagnostics: Counter[str] = Counter()
        self.native_pdf_only = False
        self.part_declarations: list[dict[str, Any]] = []

    def add(
        self,
        doc: Document,
        loc: Locator,
        quote: str,
        *,
        header: bool = False,
        row_span: int = 1,
        col_span: int = 1,
        origin: dict[str, Any] | None = None,
    ) -> SourceUnit:
        unit = SourceUnit(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=loc,
            quote=quote,
            quote_sha256=content_sha256(normalize_quote(quote).encode()),
            is_header=header,
            row_span=row_span,
            col_span=col_span,
        )
        stable = canonical_sha256([doc.document_id, loc.model_dump(mode="json")])
        prior = self.units.get(stable)
        if prior is not None and prior != unit:
            raise ValueError("source_location_conflict")
        self.units[stable] = unit
        self.origins[unit.key] = origin or {"kind": "pdf_clip"}
        return unit

    def source(
        self,
        doc: Document,
        unit: SourceUnit,
        label: str | None = None,
        header: str | None = None,
    ) -> Source:
        return Source(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=unit.locator,
            quote=unit.quote,
            quote_sha256=unit.quote_sha256,
            normalization_version="quote-norm-v1",
            row_label=label,
            period_header=header,
        )

    def collect(
        self, doc: Document, raw: bytes, year: int
    ) -> tuple[list[FactTruth], list[tuple[str, Source]]]:
        if content_sha256(raw) != doc.source_sha256:
            raise ValueError("frozen_source_sha256_mismatch")
        self.raw[doc.document_id] = raw
        if doc.source_kind == "html_filing":
            return self.html(doc, raw, year)
        return self.pdf(doc, raw, year)

    def html(
        self,
        doc: Document,
        raw: bytes,
        year: int,
        *,
        parent_period: str | None = None,
        parent_dom: OriginalDOM | None = None,
    ) -> tuple[list[FactTruth], list[tuple[str, Source]]]:
        dom = OriginalDOM(raw)
        self.doms[doc.document_id] = dom
        tables = list(dom.root.iter("table"))
        positions = {}
        for ordinal, table in enumerate(tables):
            for node, rc in dom.table_locations(table).items():
                positions[node] = (ordinal, rc, table)
        contexts = {
            n.attrib["id"]: n
            for n in dom.root.iter()
            if n.tag.split(":")[-1] == "context" and n.get("id")
        }
        units = {
            n.attrib["id"]: n
            for n in dom.root.iter()
            if n.tag.split(":")[-1] == "unit" and n.get("id")
        }
        if parent_dom is not None:
            resources = shared_resources(parent_dom, dom)
            contexts, units = resources["context"], resources["unit"]
        ends = [
            text_of(n)
            for n in dom.root.iter()
            if n.get("name", "").lower() == "dei:documentperiodenddate"
        ]
        if not ends and parent_period is not None:
            ends = [parent_period]
        if len(set(ends)) != 1:
            raise ValueError("report_period_end_not_unique")
        report_end = original_date(ends[0])
        years = [
            text_of(n)
            for n in dom.root.iter()
            if n.get("name", "").lower() == "dei:documentfiscalyearfocus"
        ]
        if (parent_period is None or years) and set(years) != {str(year)}:
            raise ValueError("report_year_mismatch")
        if parent_period is not None and report_end != parent_period:
            raise ValueError("source_part_period_conflicts_with_parent")
        found: dict[tuple[str, str], FactTruth] = {}
        for tag in dom.root.iter("ix:nonfraction"):
            name = tag.get("name", "").split(":")[-1]
            codes = [key for key, spec in METRICS.items() if name in spec[0].split("|")]
            context = contexts.get(tag.get("contextref") or "")
            unit = units.get(tag.get("unitref") or "")
            cell = dom.ancestor(tag, {"td", "th"})
            if not codes or context is None or unit is None or cell not in positions:
                continue
            if any(
                n.tag.split(":")[-1] in {"explicitmember", "typedmember"} for n in context.iter()
            ):
                continue
            currency = next(
                (
                    text_of(n).split(":")[-1]
                    for n in unit.iter()
                    if n.tag.split(":")[-1] == "measure"
                ),
                None,
            )
            if currency != "USD":
                continue
            dates = {n.tag.split(":")[-1]: text_of(n) for n in context.iter()}
            end = dates.get("instant") or dates.get("enddate")
            start = dates.get("startdate")
            if not end or end > report_end or int(end[:4]) < int(report_end[:4]) - 1:
                continue
            ordinal, rc, table = positions[cell]
            siblings = dom.table_locations(table)
            labels = [
                (n, p)
                for n, p in siblings.items()
                if p[0] == rc[0] and p[1] < rc[1] and re.search(r"[A-Za-z]", text_of(n))
            ]
            if not labels:
                continue
            label, label_rc = min(labels, key=lambda x: x[1][1])
            code = codes[0]
            if not any(alias in compact(text_of(label)) for alias in METRICS[code][1]):
                continue
            if (METRICS[code][2] == "point_in_time") != (start is None):
                continue
            if start and (date.fromisoformat(end) - date.fromisoformat(start)).days < 350:
                continue
            headers = [
                (n, p)
                for n, p in siblings.items()
                if p[0] < rc[0]
                and p[1] <= rc[1] < p[1] + int(n.get("colspan", "1"))
                and end[:4] in text_of(n)
            ]
            if not headers:
                continue
            header, header_rc = max(headers, key=lambda x: x[1][0])
            try:
                value = original_number(text_of(cell))
                ix_value = original_number(text_of(tag)) * (-1 if tag.get("sign") == "-" else 1)
                if value != ix_value:
                    continue
                scale = 10 ** int(tag.get("scale", "0"))
                if scale not in (1, 1000, 1000000, 1000000000):
                    continue
                src = self.add(
                    doc,
                    locator("table_cell", table_ordinal=ordinal, row=rc[0], col=rc[1]),
                    text_of(cell),
                    row_span=int(cell.get("rowspan", "1")),
                    col_span=int(cell.get("colspan", "1")),
                    origin={
                        "kind": "html_cell",
                        "ordinal": ordinal,
                        "row": rc[0],
                        "col": rc[1],
                    },
                )
                for node, coord, is_header in (
                    (label, label_rc, False),
                    (header, header_rc, True),
                ):
                    self.add(
                        doc,
                        locator(
                            "table_cell",
                            table_ordinal=ordinal,
                            row=coord[0],
                            col=coord[1],
                        ),
                        text_of(node),
                        header=is_header,
                        row_span=int(node.get("rowspan", "1")),
                        col_span=int(node.get("colspan", "1")),
                        origin={
                            "kind": "html_cell",
                            "ordinal": ordinal,
                            "row": coord[0],
                            "col": coord[1],
                        },
                    )
                identity = FinancialIdentity(
                    document_id=doc.document_id,
                    entity_key=doc.entity_key,
                    metric_code=code,
                    scope="consolidated",
                    period_type=METRICS[code][2],
                    period_start=start,
                    period_end=end,
                    unit={
                        1: "USD",
                        1000: "thousand",
                        1000000: "million",
                        1000000000: "billion",
                    }[scale],
                    scale=scale,
                    currency="USD",
                    authority="statement",
                )
                truth = FactTruth(
                    identity=identity,
                    value=format(value, "f"),
                    sources=[self.source(doc, src, text_of(label), text_of(header))],
                )
                found.setdefault((code, end), truth)
            except (ValueError, InvalidOperation):
                self.diagnostics["html_cell_rejected"] += 1
        parsed = parse_document(raw, filename=doc.document_id + ".htm")
        emitted = {
            b.source_anchor.rpartition("#")[0]: b.source_anchor
            for b in parsed.blocks
            if b.source_anchor
        }
        texts = []
        for node in dom.root.iter():
            if node.tag not in {"div", "p"} or dom.ancestor(node, {"table"}) is not None:
                continue
            if any(c.tag in {"div", "p"} for c in node.iter() if c is not node):
                continue
            quote = text_of(node)
            if not 140 <= len(quote) <= 6000 or not quote.rstrip().endswith((".", ".\u201d", '."')):
                continue
            for key, term, _, _ in TOPICS:
                if term not in quote.lower() or not re.search(
                    r"risk|adverse|may|could", quote, re.IGNORECASE
                ):
                    continue
                chain = dom_chain(dom, node)
                anchor = emitted.get(chain)
                if not anchor:
                    continue
                paragraph_unit = self.add(
                    doc,
                    locator("html_anchor", source_anchor=anchor),
                    quote,
                    origin={"kind": "html_paragraph", "chain": chain},
                )
                texts.append((key, self.source(doc, paragraph_unit)))
                break
        return sorted(
            found.values(),
            key=lambda f: (f.identity.metric_code, f.identity.period_end),
            reverse=True,
        ), texts

    def collect_part(
        self, parent: Document, parent_raw: bytes, part: SourcePart, raw: bytes
    ) -> tuple[list[FactTruth], list[tuple[str, Source]]]:
        ends, years = verify_part_link(parent, parent_raw, part, raw)
        if len(set(ends)) != 1 or set(years) != {str(part.report_year)}:
            raise ValueError("source_part_parent_period_not_unique")
        period = original_date(ends[0])
        self.raw[part.document.document_id] = raw
        parent_dom = OriginalDOM(parent_raw)
        pool = self.html(
            part.document, raw, part.report_year, parent_period=period, parent_dom=parent_dom
        )
        self.part_declarations.append(
            {
                "document_id": part.document.document_id,
                "source_sha256": part.document.source_sha256,
                "declaring_parent_document_id": parent.document_id,
                "declaring_parent_source_sha256": parent.source_sha256,
                "report_period_end": period,
                "original_fiscal_year_focus": years[0],
                "original_parent_link_verified": True,
                "original_shared_resources_verified": True,
                "qualification_status": part.qualification_status,
            }
        )
        return pool

    def pdf(
        self, doc: Document, raw: bytes, year: int
    ) -> tuple[list[FactTruth], list[tuple[str, Source]]]:
        pdf = pymupdf.open(stream=raw, filetype="pdf")
        self.pdfs[doc.document_id] = pdf
        all_text = "\n".join(pdf.load_page(i).get_text("text") for i in range(len(pdf)))
        if str(year) not in pdf[0].get_text("text"):
            raise ValueError("pdf_cover_year_mismatch")
        if self.native_pdf_only:
            return self.pdf_native(doc, pdf, year)
        facts: dict[tuple[str, str], FactTruth] = {}
        texts = []
        ordinal = 0
        for page_index in range(len(pdf)):
            page = pdf.load_page(page_index)
            page_text = page.get_text("text")
            for box, quote in native_paragraphs(page):
                for key, _, _, term in TOPICS:
                    if term in compact(quote) and any(
                        w in compact(quote) for w in ("风险", "可能", "影响")
                    ):
                        unit = self.add(
                            doc,
                            locator(
                                "pdf_region",
                                page=page.number + 1,
                                bbox=box,
                            ),
                            quote,
                        )
                        texts.append((key, self.source(doc, unit)))
                        break
            headings = statement_headings(page)
            finder = page.find_tables()
            for table in finder.tables:
                current_ordinal = ordinal
                ordinal += 1
                preceding = [h for h in headings if h[1] <= table.bbox[1] + 2]
                if not preceding or max(preceding)[2] != "consolidated":
                    continue
                unit_match = re.search(
                    r"单位(?:均为|为|[:：])((?:人民币)?(?:百万元|千元|万元|元))",
                    re.sub(r"\s+", "", page_text),
                )
                if not unit_match or "人民币" not in all_text:
                    self.diagnostics["pdf_unit_missing"] += 1
                    continue
                unit_label = unit_match[1].removeprefix("人民币")
                scale = {"元": 1, "千元": 1000, "万元": 10000, "百万元": 1000000}[unit_label]
                grid = [
                    [
                        page.get_text("text", clip=pymupdf.Rect(box)).strip() if box else ""
                        for box in row.cells
                    ]
                    for row in table.rows
                ]
                for ri, row in enumerate(grid):
                    if not row:
                        continue
                    label_col = next(
                        (
                            ci
                            for ci, value in enumerate(row)
                            if metric_from_label(value) is not None
                        ),
                        None,
                    )
                    if label_col is None:
                        continue
                    label_text = row[label_col]
                    code = metric_from_label(label_text)
                    if code is None:
                        continue
                    for ci in range(label_col + 1, len(row)):
                        try:
                            value = original_number(row[ci])
                        except ValueError:
                            continue
                        possible_headers = [
                            (r, grid[r][ci])
                            for r in range(ri)
                            if ci < len(grid[r]) and re.search(r"20\d{2}", compact(grid[r][ci]))
                        ]
                        if not possible_headers:
                            continue
                        hi, header_text = possible_headers[-1]
                        years = re.findall(r"20\d{2}", compact(header_text))
                        if len(set(years)) != 1 or int(years[0]) not in (
                            year,
                            year - 1,
                        ):
                            continue
                        financial_year = int(years[0])
                        label_box, header_box, value_box = (
                            table.rows[ri].cells[label_col],
                            table.rows[hi].cells[ci],
                            table.rows[ri].cells[ci],
                        )
                        if not label_box or not header_box or not value_box:
                            continue
                        if not (label_box[2] <= value_box[0] and header_box[3] <= value_box[1]):
                            continue
                        try:
                            cell = self.add(
                                doc,
                                locator(
                                    "table_cell",
                                    page=page.number + 1,
                                    bbox=[float(x) for x in value_box],
                                    table_ordinal=current_ordinal,
                                    row=ri,
                                    col=ci,
                                ),
                                row[ci],
                            )
                            label = self.add(
                                doc,
                                locator(
                                    "pdf_region",
                                    page=page.number + 1,
                                    bbox=[float(x) for x in label_box],
                                ),
                                label_text,
                            )
                            header = self.add(
                                doc,
                                locator(
                                    "pdf_region",
                                    page=page.number + 1,
                                    bbox=[float(x) for x in header_box],
                                ),
                                header_text,
                            )
                            self.contexts[cell.key] = SourceContext(
                                cell_key=cell.key,
                                row_label_keys=[label.key],
                                period_header_keys=[header.key],
                                row_label_joiner="",
                                period_header_joiner="",
                            )
                            identity = FinancialIdentity(
                                document_id=doc.document_id,
                                entity_key=doc.entity_key,
                                metric_code=code,
                                scope="consolidated",
                                period_type=METRICS[code][2],
                                period_start=None
                                if METRICS[code][2] == "point_in_time"
                                else f"{financial_year}-01-01",
                                period_end=f"{financial_year}-12-31",
                                unit=unit_label,
                                scale=scale,
                                currency="CNY",
                                authority="statement",
                            )
                            truth = FactTruth(
                                identity=identity,
                                value=format(value, "f"),
                                sources=[self.source(doc, cell, label_text, header_text)],
                            )
                            facts.setdefault((code, identity.period_end), truth)
                        except ValueError:
                            self.diagnostics["pdf_cell_rejected"] += 1
        from scripts.p3_native_statement_cells import collect_native_statement

        for page_index in range(len(pdf)):
            page = pdf.load_page(page_index)
            for truth in collect_native_statement(self, doc, page, year, ordinal):
                facts.setdefault((truth.identity.metric_code, truth.identity.period_end), truth)
            ordinal += len(statement_headings(page))
        return sorted(
            facts.values(),
            key=lambda f: (f.identity.metric_code, f.identity.period_end),
            reverse=True,
        ), texts

    def pdf_native(
        self, doc: Document, pdf: Any, year: int
    ) -> tuple[list[FactTruth], list[tuple[str, Source]]]:
        from scripts.p3_native_statement_cells import collect_native_statement

        facts: dict[tuple[str, str], FactTruth] = {}
        texts = []
        ordinal = 0
        for page_index in range(len(pdf)):
            page = pdf.load_page(page_index)
            for box, quote in native_paragraphs(page):
                for key, _, _, term in TOPICS:
                    if term in compact(quote) and any(
                        w in compact(quote) for w in ("风险", "可能", "影响")
                    ):
                        unit = self.add(
                            doc,
                            locator("pdf_region", page=page.number + 1, bbox=box),
                            quote,
                        )
                        texts.append((key, self.source(doc, unit)))
                        break
            for truth in collect_native_statement(self, doc, page, year, ordinal):
                facts.setdefault((truth.identity.metric_code, truth.identity.period_end), truth)
            ordinal += len(statement_headings(page))
        return sorted(
            facts.values(),
            key=lambda f: (f.identity.metric_code, f.identity.period_end),
            reverse=True,
        ), texts

    def verify(self) -> dict[str, int]:
        checked = failed = 0
        fresh_doms = {key: OriginalDOM(self.raw[key]) for key in self.doms}
        paragraph_index = {
            key: {dom_chain(dom, n): n for n in dom.root.iter() if n is not dom.root}
            for key, dom in fresh_doms.items()
        }
        for unit in self.units.values():
            doc_id = unit.document_id
            origin = self.origins[unit.key]
            if origin["kind"] == "html_cell":
                dom = fresh_doms[doc_id]
                table = list(dom.root.iter("table"))[origin["ordinal"]]
                nodes = [
                    n
                    for n, rc in dom.table_locations(table).items()
                    if rc == (origin["row"], origin["col"])
                ]
                raw_quote = text_of(nodes[0]) if len(nodes) == 1 else ""
            elif origin["kind"] == "html_paragraph":
                node = paragraph_index[doc_id].get(origin["chain"])
                raw_quote = text_of(node) if node is not None else ""
            else:
                loc = unit.locator
                if loc.page is None or loc.bbox is None:
                    raise ValueError("pdf_source_location_missing")
                raw_quote = (
                    self.pdfs[doc_id][loc.page - 1]
                    .get_text("text", clip=pymupdf.Rect(loc.bbox))
                    .strip()
                )
            checked += 1
            failed += normalize_quote(raw_quote) != normalize_quote(unit.quote)
        return {"source_units_replayed": checked, "source_unit_mismatches": failed}


def numeric_slot(fact: FactTruth, *, table: bool = False) -> dict[str, Any]:
    return {
        "slot_id": "amount",
        "carrier": "table_cell" if table else "committed_fact",
        "value": fact.value,
        "unit": fact.identity.unit,
        "scale": fact.identity.scale,
        "currency": fact.identity.currency,
        "fact": None if table else fact.model_dump(mode="json"),
        "calculation": None,
        "cell_source": fact.sources[0].model_dump(mode="json") if table else None,
    }


def make_case(
    assignment: dict[str, Any],
    doc: Document,
    fact: FactTruth | None,
    passage: tuple[str, Source] | None,
) -> Case:
    kind = assignment["kind"]
    groups = []
    if fact is not None:
        groups.append(
            {
                "group_id": "numeric-source",
                "space": "table" if kind == "table_single_hop" else "fact",
                "alternatives": [s.model_dump(mode="json") for s in fact.sources],
            }
        )
    if passage is not None:
        groups.append(
            {
                "group_id": "complete-disclosure",
                "space": "narrative",
                "alternatives": [passage[1].model_dump(mode="json")],
            }
        )
    financial = fact.identity if fact else None
    qualifier = "as of" if financial and financial.period_start is None else "for the period ending"
    qualifier_zh = "截至" if financial and financial.period_start is None else "年度截至"
    numeric_query = (
        f"For {doc.document_id}, give consolidated {financial.metric_code} "
        f"{qualifier} {financial.period_end} in the original reporting unit."
        if doc.language == "en" and financial
        else f"请给出{doc.document_id}合并口径{financial.metric_code}，"
        f"{qualifier_zh}{financial.period_end}，保留原报告单位。"
        if financial
        else ""
    )
    topic = next(
        (t[2] if doc.language == "en" else t[3] for t in TOPICS if passage and t[0] == passage[0]),
        "",
    )
    passage_document_id = passage[1].document_id if passage else doc.document_id
    text_query = (
        f"Quote the complete disclosure about {topic} in {passage_document_id}."
        if doc.language == "en"
        else f"引用{passage_document_id}对{topic}的一段完整披露。"
    )
    query = (
        numeric_query + (" Also " + text_query if doc.language == "en" else "同时" + text_query)
        if kind == "diagnostic"
        else text_query
        if kind == "narrative_single_hop"
        else numeric_query
    )
    return Case.model_validate(
        {
            "gold_id": assignment["assignment_id"],
            "kind": kind,
            "annotation_stage": "acceptance_ready",
            "query": query,
            "query_family": canonical_sha256([doc.document_id, kind, groups]),
            "split": doc.split,
            "document_ids": list(
                dict.fromkeys([doc.document_id] + ([passage[1].document_id] if passage else []))
            ),
            "allowed_document_ids": list(
                dict.fromkeys([doc.document_id] + ([passage[1].document_id] if passage else []))
            ),
            "intent": "diagnostic"
            if kind == "diagnostic"
            else "fact_query"
            if kind == "structured"
            else "text_evidence",
            "route": "composite"
            if kind == "diagnostic"
            else "facts"
            if kind == "structured"
            else "table_fallback"
            if kind == "table_single_hop"
            else "text_retrieval",
            "requirements": ["numeric", "text"]
            if kind == "diagnostic"
            else ["numeric", "table"]
            if kind == "table_single_hop"
            else ["numeric"]
            if fact
            else ["text"],
            "evidence_groups": groups,
            "financial_identities": [financial.model_dump(mode="json")] if financial else [],
            "binding": {
                "state": "unbound",
                "corpus_sha256": None,
                "current_chunk_ids": [],
                "current_fact_ids": [],
                "current_cell_ids": [],
            },
            "expected_sufficiency": "sufficient",
            "answer_slots": [numeric_slot(fact, table=kind == "table_single_hop")] if fact else [],
            "annotation_origin": ORIGIN,
        }
    )


def choose_cases(
    metadata: dict[str, Any],
    pools: dict[str, Any],
    existing: dict[str, Case] | None = None,
) -> tuple[list[Case], dict[str, str]]:
    docs = {d["document_id"]: Document.model_validate(d) for d in metadata["documents"]}
    offsets: Counter[tuple[str, str]] = Counter()
    result = []
    unresolved = {}
    for assignment in metadata["assignments"]:
        if assignment["kind"] is None:
            continue
        key, kind = assignment["document_id"], assignment["kind"]
        facts, texts = pools[key]
        current = max((f.identity.period_end for f in facts), default="")
        selected = [f for f in facts if f.identity.period_end == current]
        selected.sort(key=lambda f: list(METRICS).index(f.identity.metric_code))
        selected.extend(f for f in facts if f.identity.period_end != current)
        unique_texts = list({topic: (topic, source) for topic, source in reversed(texts)}.values())
        unique_texts.sort(key=lambda t: [x[0] for x in TOPICS].index(t[0]))
        index = offsets[(key, kind)]
        offsets[(key, kind)] += 1
        if existing and assignment["assignment_id"] in existing:
            result.append(existing[assignment["assignment_id"]])
            continue
        offset = 2 if kind == "table_single_hop" and len(selected) >= index + 3 else 0
        fact = (
            selected[index + offset]
            if kind != "narrative_single_hop" and len(selected) > index + offset
            else None
        )
        passage = (
            unique_texts[index]
            if kind in {"narrative_single_hop", "diagnostic"} and len(unique_texts) > index
            else None
        )
        if (kind != "narrative_single_hop" and fact is None) or (
            kind in {"narrative_single_hop", "diagnostic"} and passage is None
        ):
            unresolved[assignment["assignment_id"]] = "original_fact_or_complete_passage_not_found"
            continue
        result.append(
            make_case(
                assignment,
                docs[fact.identity.document_id] if fact else docs[key],
                fact,
                passage,
            )
        )
    return result, unresolved


def controls(
    metadata: dict[str, Any],
    pools: dict[str, Any],
    existing: dict[str, NegativeControl] | None = None,
) -> tuple[list[NegativeControl], list[dict[str, Any]]]:
    docs = [Document.model_validate(d) for d in metadata["documents"]]
    result = []
    proofs = []
    per_category: Counter[str] = Counter()
    for assignment in metadata["assignments"]:
        category = assignment["category"]
        if category is None:
            continue
        index = per_category[category]
        per_category[category] += 1
        if existing and assignment["assignment_id"] in existing:
            result.append(existing[assignment["assignment_id"]])
            continue
        doc = docs[index * 2]
        facts = pools[doc.document_id][0]
        assets = sorted(
            [f for f in facts if f.identity.metric_code == "total_assets"],
            key=lambda f: f.identity.period_end,
            reverse=True,
        )
        revenue = next((f for f in facts if f.identity.metric_code == "total_revenue"), None)
        if not assets or revenue is None:
            continue
        first = assets[0]
        second = assets[1] if len(assets) > 1 else revenue
        temporal = f"{doc.document_id}: consolidated total_assets at {first.identity.period_end}"
        queries = {
            "ambiguous": (
                f"{doc.document_id}: give one consolidated total_assets value for either "
                f"{first.identity.period_end} or {second.identity.period_end}; "
                "I have not selected the date."
            ),
            "no_evidence": (
                f"Quote the audited FY2028 market-risk disclosure using only {doc.document_id}."
            ),
            "missing_fact": (
                f"Using only {doc.document_id}, give the actual "
                "consolidated total_assets as of 2028-12-31."
            ),
            "unknown_metric": (
                f"{doc.document_id}: retrieve the committed metric "
                f"owner_unsupported_metric_{index + 1} for the report year; "
                "do not map it to another metric."
            ),
            "zero_denominator": (
                f"{temporal}: divide this amount by "
                f"({first.identity.metric_code} at {first.identity.period_end} "
                "minus the same amount at the same date)."
            ),
            "unknown_unit": (
                f"{temporal}: convert to unit owner_unregistered_unit_{index + 1}; "
                "no conversion definition has been supplied."
            ),
            "incomparable_period": (
                f"{doc.document_id}: calculate the growth rate treating "
                f"point-in-time total_assets at {first.identity.period_end} "
                f"and period total_revenue ending {revenue.identity.period_end} "
                "as comparable observations."
            ),
        }
        if category == "ambiguous" and len(assets) < 2:
            queries["ambiguous"] = (
                f"{doc.document_id}：请给出本报告的一个财务金额，"
                "资产总计或营业收入都可以；我尚未选择指标。"
            )
        reason = {
            "ambiguous": "两份原件资产时点均存在，用户明确未选日期；不得代选。",
            "no_evidence": "要求此冻结旧年度报告中的未来已审计披露；完整 corpus 前提待核验。",
            "missing_fact": "指定未来实际时点不属于已冻结报告期间；完整 corpus 前提待核验。",
            "unknown_metric": "明确请求未登记指标且禁止别名映射；实际指标字典/corpus 前提待核验。",
            "zero_denominator": "分母由同一原件真实输入减自身，Decimal 结果为零；"
            "不是把空白源格标成零。",
            "unknown_unit": "用户指定未定义的单位，不存在可验证换算规则；"
            "实际 registry/corpus 前提待核验。",
            "incomparable_period": "资产时点与收入发生期间、指标不同，不能充作同口径跨期增长输入。",
        }[category]
        if category == "ambiguous" and len(assets) < 2:
            reason = "原件资产总计和营业收入均有真实输入，用户未选择指标；不得代选。"
        control = NegativeControl(
            control_id=assignment["assignment_id"],
            category=category,
            query=queries[category],
            query_family=canonical_sha256([doc.document_id, category]),
            split="holdout",
            document_ids=[doc.document_id],
            expected_sufficiency="ambiguous" if category == "ambiguous" else "insufficient",
            reason=reason,
            annotation_origin=ORIGIN,
        )
        result.append(control)
        proofs.append(
            {
                "control_id": control.control_id,
                "category": category,
                "seed_inputs": list(
                    {
                        canonical_sha256(f.model_dump(mode="json")): f.model_dump(mode="json")
                        for f in (first, second, revenue)
                    }.values()
                ),
                "derived_denominator": format(Decimal(first.value) - Decimal(first.value), "f")
                if category == "zero_denominator"
                else None,
                "source_scope_only": True,
                "live_corpus_predicate_verified": False,
                "independent_review_complete": False,
            }
        )
    return result, proofs


def build(
    root: Path,
    workspace_name: str,
    run_name: str,
    *,
    predecessor: str = "annotation-ai-draft-v4",
) -> dict[str, Any]:
    root = prepare_root(root)
    workspace = private_path(root, workspace_name)
    metadata = read_object(owner_file(root, workspace / "workspace.json"))
    output = private_path(root, run_name)
    if output.exists():
        raise FileExistsError("annotation_assist_version_exists")
    output.mkdir(mode=0o700)
    docs = [Document.model_validate(d) for d in metadata["documents"]]
    parts = {p.document.document_id: p for p in validated_parts(metadata)}
    predecessor_path = private_path(root, metadata.get("predecessor_run", predecessor))
    existing_cases: dict[str, Case] = {}
    existing_controls: dict[str, NegativeControl] = {}
    prior_catalog = None
    prior_origins = {}
    if (workspace / "sources.json").exists():
        prior_catalog = SourceCatalog.model_validate_json(
            owner_file(root, workspace / "sources.json")
        )
        prior_origins = read_object(owner_file(root, predecessor_path / "source-origins.json"))
        for assignment in metadata["assignments"]:
            item = read_object(
                owner_file(root, workspace / (assignment["assignment_id"] + ".json"))
            )
            value = content_valid(
                item,
                assignment,
                source_documents=assignment_documents(metadata, assignment["document_id"])
                if assignment["kind"]
                else None,
            )
            if isinstance(value, Case):
                existing_cases[value.gold_id] = value
            elif isinstance(value, NegativeControl):
                existing_controls[value.control_id] = value
    replay = NativeReplay()
    replay.native_pdf_only = prior_catalog is not None
    pools = {}
    for doc in docs:
        if doc.document_id in parts:
            part = parts[doc.document_id]
            parent = next(d for d in docs if d.document_id == part.parent_document_id)
            raw = owner_file(root, private_path(root, part.private_source_path))
            pools[doc.document_id] = replay.collect_part(
                parent, replay.raw[parent.document_id], part, raw
            )
        else:
            suffix = ".htm" if doc.source_kind == "html_filing" else ".PDF"
            raw = owner_file(root, root / "incoming" / (doc.document_id + suffix))
            year = int(doc.document_id.rsplit("-", 1)[1])
            pools[doc.document_id] = replay.collect(doc, raw, year)
        write_new(
            output / (doc.document_id + "-selection.json"),
            {
                "facts": [f.model_dump(mode="json") for f in pools[doc.document_id][0]],
                "passages": [
                    {"topic": t, "source": s.model_dump(mode="json")}
                    for t, s in pools[doc.document_id][1]
                ],
            },
        )
    for part in parts.values():
        parent_pool = pools[part.parent_document_id]
        parent_pool[0].extend(pools[part.document.document_id][0])
        # 保留主文件的风险原文，诊断题可在同一家族的主文件与财务附件之间取证。
    cases, unresolved = choose_cases(metadata, pools, existing_cases)
    negatives, proofs = controls(metadata, pools, existing_controls)
    if existing_controls:
        old_proofs = json.loads(
            owner_file(root, predecessor_path / "negative-source-predicates.json")
        )
        if {p["control_id"] for p in old_proofs} != set(existing_controls):
            raise ValueError("existing_control_source_proof_drift")
        proofs = old_proofs + proofs
    if prior_catalog is not None:
        if not documents_preserved(prior_catalog.documents, docs, metadata):
            raise ValueError("existing_catalog_document_drift")
        for unit in prior_catalog.units:
            stable = canonical_sha256([unit.document_id, unit.locator.model_dump(mode="json")])
            if stable in replay.units and replay.units[stable] != unit:
                raise ValueError("existing_source_location_drift")
            replay.units[stable] = unit
            replay.origins[unit.key] = prior_origins[unit.key]
        for context in prior_catalog.contexts:
            if context.cell_key in replay.contexts and replay.contexts[context.cell_key] != context:
                raise ValueError("existing_source_context_drift")
            replay.contexts[context.cell_key] = context
    catalog = SourceCatalog(
        schema_version="p3-match-source-v1",
        parser_version="owner-native-source-draft-v2",
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        documents=docs,
        units=list(replay.units.values()),
        contexts=list(replay.contexts.values()),
    )
    verified = replay.verify()
    if verified["source_unit_mismatches"]:
        raise ValueError("automatic_original_source_replay_mismatch")
    write_new(output / "sources.json", catalog.model_dump(mode="json"))
    write_new(output / "source-origins.json", replay.origins)
    write_new(output / "source-part-declarations.json", replay.part_declarations)
    write_new(output / "negative-source-predicates.json", proofs)
    write_new(output / "unresolved.json", unresolved)
    if cases:
        gold = GoldManifest(
            schema_version="p3-gold-v1",
            dataset_id="p3-private-ai-draft-v1",
            purpose="pilot",
            quote_normalization_version="quote-norm-v1",
            documents=docs,
            cases=cases,
            negative_controls=negatives,
        )
        write_new(output / "gold.json", gold.model_dump(mode="json"))
        digest = content_sha256(owner_file(root, output / "gold.json"))
        access = AccessManifest(
            schema_version="p3-gold-access-v1",
            artifact_sha256=digest,
            visibility="sealed_holdout",
            prepared_by="project_owner",
        )
        write_new(output / "gold.access.json", access.model_dump(mode="json"))
    else:
        digest = None
    result = {
        "schema_version": "p3-private-annotation-assist-result-v1",
        "status": "automated_drafts_prepared",
        "positive_drafts": len(cases),
        "negative_drafts": len(negatives),
        "existing_positive_drafts_preserved": len(existing_cases),
        "existing_negative_drafts_preserved": len(existing_controls),
        "new_positive_drafts": len(cases) - len(existing_cases),
        "new_negative_drafts": len(negatives) - len(existing_controls),
        "positive_types": dict(Counter(c.kind for c in cases)),
        "unresolved_positive_assignments": len(unresolved),
        "source_documents_sha256_checked": len(docs),
        "supplementary_source_parts": len(parts),
        "supplementary_source_qualification_complete": not bool(parts),
        **verified,
        "private_draft_gold_sha256": digest,
        "independent_review_complete": False,
        "live_corpus_predicates_verified": False,
        "candidate_executed": False,
        "formal_acceptance": False,
        "engineering_privileged_isolation_verified": False,
        "private_content_returned": False,
        "selection_counts": {
            key: {
                "financial_inputs": len(pool[0]),
                "complete_passage_candidates": len(pool[1]),
            }
            for key, pool in pools.items()
        },
        "selection_diagnostics": dict(replay.diagnostics),
    }
    write_new(output / "aggregate.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--workspace", default="annotation-workspace-v1")
    parser.add_argument("--run", default="annotation-ai-draft-v1")
    parser.add_argument("--predecessor", default="annotation-ai-draft-v4")
    args = parser.parse_args()
    run_preexisted = False
    try:
        root = prepare_root(args.root)
        run_preexisted = private_path(root, args.run).exists()
        result = build(args.root, args.workspace, args.run, predecessor=args.predecessor)
    except Exception as exc:  # noqa: BLE001 — 私有原件异常必须全部脱敏，状态/退出码仍失败。
        result = {
            "status": "private_annotation_assist_failed",
            "error_type": type(exc).__name__,
            "private_content_returned": False,
            "independent_review_complete": False,
            "formal_acceptance": False,
        }
        # 标注错误的原始输入/逐题 traceback 不进入工程 stdout；详细诊断留私有目录。
        try:
            root = prepare_root(args.root)
            output = private_path(root, args.run)
            if output.is_dir() and not run_preexisted:
                write_new(output / "private-error.json", {"traceback": traceback.format_exc()})
                write_new(output / "aggregate.json", result)
        except (OSError, ValueError) as diagnostic_exc:
            result["private_diagnostic_write_failed"] = type(diagnostic_exc).__name__
        print(json.dumps(result, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["positive_drafts"] == 40 and result["negative_drafts"] == 21 else 2


if __name__ == "__main__":
    raise SystemExit(main())
