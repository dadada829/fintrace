"""Report identity from persisted P1 text and tables, never query/file-name guesses."""

from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition.contracts import AcquisitionIntent, digest
from app.db.models.ingest import Block, Document, Table, TableCell
from app.facts.issuer import (
    IdentityNamespace,
    IssuerEvidence,
    IssuerIdentity,
    IssuerResolution,
    identify_issuer,
)
from app.ingest.models import BlockKind, PageData, ParseResult, SourceKind, StatementKind

VERSION = "acquisition-content-v1"


def _company_section(blocks: list[Block]) -> list[Block]:
    section = []
    active = False
    for block in blocks:
        compact = re.sub(r"\s", "", block.text or "")
        if block.block_type is BlockKind.TITLE:
            company_heading = r"公司(?:简介(?:和主要财务指标)?|概况|信息|资料)"
            if re.fullmatch(
                rf"(?:第[一二三四五六七八九十0-9]+[章节])?{company_heading}", compact
            ) or re.search(
                rf"\s第[一二三四五六七八九十0-9]+[章节]\s*{company_heading}\s*$",
                block.text or "",
            ):
                active = True
            elif re.match(r"第[一二三四五六七八九十0-9]+[章节]", compact):
                active = False
        if active:
            section.append(block)
    return section


def _stock_overviews(
    section: list[Block], table_texts: dict[int, str]
) -> list[tuple[str, int | None]]:
    """Keep a split stock table within its explicit heading, subsection and page."""

    def block_text(block: Block) -> str:
        return table_texts.get(block.source_table_ordinal, block.text or "")  # type: ignore[arg-type]

    views = [(block_text(block), block.page_no) for block in section]
    for index, heading in enumerate(section):
        if not re.fullmatch(
            r"(?:[一二三四五六七八九十0-9]+、)?公司股票简况",
            re.sub(r"\s", "", heading.text or ""),
        ):
            continue
        parts = [heading.text or ""]
        for block in section[index + 1 :]:
            if block.page_no != heading.page_no:
                break
            compact = re.sub(r"\s", "", block.text or "")
            if block.block_type is BlockKind.TITLE or re.match(
                r"[一二三四五六七八九十0-9]+、", compact
            ):
                break
            if block.block_type not in {BlockKind.HEADER, BlockKind.FOOTER}:
                parts.append(block_text(block))
        views.append(("\n".join(parts), heading.page_no))
    return views


def report_issuer(
    blocks: list[Block], source_kind: SourceKind, *, table_texts: dict[int, str] | None = None
) -> IssuerResolution:
    """Use the cover and explicitly titled company-information section only.

    Text and retained table cells share the same section boundary. A numeric
    enterprise-information table must not hide its explicit exchange field.
    """
    section = _company_section(blocks)
    table_texts = table_texts or {}
    resolutions = []
    for region in ([b for b in blocks if b.page_no is not None and b.page_no <= 5], section):
        pages: dict[int, list[str]] = {}
        for block in region:
            text = table_texts.get(block.source_table_ordinal, block.text)  # type: ignore[arg-type]
            if block.page_no is not None and text:
                pages.setdefault(block.page_no, []).append(text)
        resolutions.append(
            identify_issuer(
                b"",
                ParseResult(
                    source_kind=source_kind,
                    pages=[
                        PageData(page_no=no, text="\n".join(text))
                        for no, text in sorted(pages.items())
                    ],
                ),
            )
        )
    identities = {(r.identity.namespace, r.identity.value) for r in resolutions if r.identity}
    evidence = [e for r in resolutions for e in r.evidence]
    for overview, page_no in _stock_overviews(section, table_texts):
        compact = re.sub(r"\s", "", overview)
        if not (
            "公司股票简况" in compact
            and "股票种类" in compact
            and "股票上市交易所" in compact
            and "股票代码" in compact
            and "A股" in compact
        ):
            continue
        exchanges: dict[str, IdentityNamespace] = {
            "上海证券交易所": "cn-sse",
            "深圳证券交易所": "cn-szse",
            "北京证券交易所": "cn-bse",
        }
        markets = {namespace for exchange, namespace in exchanges.items() if exchange in compact}
        # Preserve boundaries between source blocks: a trailing security code
        # followed by a page number must not become a seven-digit identifier.
        codes = set(re.findall(r"(?<!\d)[0-9]{6}(?!\d)", overview))
        evidence.append(IssuerEvidence("cn-stock-overview", overview, page_no))
        if len(markets) != 1 or len(codes) != 1:
            return IssuerResolution(None, "issuer_conflict", tuple(evidence))
        identities.add((next(iter(markets)), next(iter(codes))))
    if len(identities) > 1 or any(r.reason == "issuer_conflict" for r in resolutions):
        return IssuerResolution(None, "issuer_conflict", tuple(evidence))
    if not identities:
        return IssuerResolution(None, "issuer_identifier_missing", tuple(evidence))
    namespace, code = next(iter(identities))
    # Names are optional; identity comes from the explicit exchange and code.
    return IssuerResolution(
        IssuerIdentity(namespace, code, None),
        "explicit_report_company_information",
        tuple(evidence),
    )


def report_cover_titles(blocks: list[Block]) -> list[dict[str, Any]]:
    pages: dict[int, list[Block]] = {}
    for block in blocks:
        if block.page_no in {1, 2} and block.text:
            pages.setdefault(block.page_no, []).append(block)
    titles = []
    for page_no, region in pages.items():
        lines = [re.sub(r"\s", "", b.text or "") for b in region]
        compact = "".join(lines)
        for title in re.finditer(r"(?<!\d)((?:19|20)\d{2})年?(?:年度报告|年报)(?!摘要)", compact):
            if "摘要" not in compact[title.start() : title.end() + 4]:
                titles.append({"page": page_no, "text": title[0], "fiscal_year": int(title[1])})
        # Covers can place the year below a standalone report title. Keep the
        # original block boundaries so a page number cannot become a fifth digit.
        if any(line in {"年度报告", "年报"} for line in lines) and "摘要" not in compact:
            for block, line in zip(region, lines, strict=True):
                if year := re.fullmatch(r"((?:19|20)\d{2})年?", line):
                    titles.append(
                        {
                            "page": page_no,
                            "text": line,
                            "fiscal_year": int(year[1]),
                            "year_block_id": str(block.block_id),
                            "layout": "split_cover",
                        }
                    )
    return titles


async def verify_document(
    session: AsyncSession, document: Document, intent: AcquisitionIntent
) -> dict[str, Any]:
    blocks = (
        await session.scalars(
            select(Block).where(Block.doc_id == document.doc_id).order_by(Block.order_index)
        )
    ).all()
    pages: dict[int, list[str]] = {}
    for block in blocks:
        if block.page_no is not None and block.page_no <= 5 and block.text:
            pages.setdefault(block.page_no, []).append(block.text)
    ordinals = [
        b.source_table_ordinal
        for b in _company_section(list(blocks))
        if b.source_table_ordinal is not None
    ]
    cells = (
        (
            await session.execute(
                select(Table.ordinal, Table.table_id, Table.page_no, TableCell)
                .join(TableCell, TableCell.table_id == Table.table_id)
                .where(Table.doc_id == document.doc_id, Table.ordinal.in_(ordinals))
                .order_by(Table.ordinal, TableCell.row_idx, TableCell.col_idx)
            )
        ).all()
        if ordinals
        else []
    )
    rows: dict[int, dict[int, list[str]]] = {}
    issuer_tables = []
    for ordinal, table_id, page_no, cell in cells:
        rows.setdefault(ordinal, {}).setdefault(cell.row_idx, []).append(cell.norm_text or "")
        issuer_tables.append(
            {
                "table_id": str(table_id),
                "ordinal": ordinal,
                "page": page_no,
                "cell_id": str(cell.cell_id),
                "row": cell.row_idx,
                "col": cell.col_idx,
                "raw_text": cell.raw_text,
            }
        )
    table_texts = {
        ordinal: "\n".join(" ".join(row) for row in table_rows.values())
        for ordinal, table_rows in rows.items()
    }
    identity = report_issuer(list(blocks), document.source_kind, table_texts=table_texts)
    titles = report_cover_titles(list(blocks))
    statements = (
        await session.execute(
            select(Table.table_id, Table.statement_kind, Table.page_no)
            .where(
                Table.doc_id == document.doc_id,
                Table.statement_kind.in_(
                    [
                        StatementKind.BALANCE_SHEET,
                        StatementKind.INCOME_STATEMENT,
                        StatementKind.CASH_FLOW,
                    ]
                ),
            )
            .order_by(Table.ordinal)
        )
    ).all()
    required = {
        StatementKind.BALANCE_SHEET,
        StatementKind.INCOME_STATEMENT,
        StatementKind.CASH_FLOW,
    }
    headings = (
        await session.scalars(
            select(Block)
            .where(
                Block.doc_id == document.doc_id,
                or_(
                    *(Block.text.contains(term) for term in ("资产负债表", "利润表", "现金流量表"))
                ),
            )
            .order_by(Block.order_index)
        )
    ).all()
    heading_evidence: list[dict[str, Any]] = []
    for block in headings:
        compact = re.sub(r"\s", "", block.text or "")
        for label, kind in (
            ("合并资产负债表", StatementKind.BALANCE_SHEET),
            ("合并利润表", StatementKind.INCOME_STATEMENT),
            ("合并现金流量表", StatementKind.CASH_FLOW),
        ):
            if label in compact:
                heading_evidence.append(
                    {
                        "block_id": str(block.block_id),
                        "page": block.page_no,
                        "text": label,
                        "kind": kind.value,
                    }
                )
    reasons = []
    if document.source_kind not in (SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF):
        reasons.append("report_source_unsupported")
    if identity.identity is None or (identity.identity.namespace, identity.identity.value) != (
        intent.issuer.namespace,
        intent.issuer.value,
    ):
        reasons.append("issuer_identity_unproven_or_conflicting")
    if {title["fiscal_year"] for title in titles} != {intent.fiscal_year}:
        reasons.append("cover_fiscal_year_unproven_or_conflicting")
    if {row.statement_kind for row in statements} | {
        StatementKind(e["kind"]) for e in heading_evidence
    } != required:
        reasons.append("full_annual_statements_unproven")
    return {
        "version": VERSION,
        "qualified": not reasons,
        "reasons": reasons,
        "doc_id": str(document.doc_id),
        "file_sha256": document.file_hash,
        "issuer": asdict(identity),
        "issuer_tables": issuer_tables,
        "cover_titles": titles,
        "statements": [
            {"table_id": str(row.table_id), "kind": row.statement_kind.value, "page": row.page_no}
            for row in statements
        ],
        "statement_headings": heading_evidence,
        "source_text": [
            {
                "block_id": str(b.block_id),
                "page": b.page_no,
                "bbox": b.bbox,
                "text": b.text,
                "text_sha256": digest(b.text),
            }
            for b in blocks
            if b.text
            and (b.page_no in pages or any(e.page == b.page_no for e in identity.evidence))
        ],
        "meaning": "report identity only; facts and retrieval readiness remain separate",
    }
