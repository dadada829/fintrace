"""从已见 Apple HTML/平安银行 PDF 生产重放构建 Task 2 golden；不访问新来源。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import __version__
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceContext,
    SourceUnit,
    evaluate_groups,
)
from scripts.p3_gold_contract import (
    AnswerSlot,
    Calculation,
    Document,
    FactTruth,
    FinancialIdentity,
    GoldManifest,
    Locator,
    Source,
    content_sha256,
    load_gold,
    normalize_quote,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "backend/tests/fixtures/p3"


def dump(path: Path, payload: object) -> None:
    path.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode())


def table_units(parsed, document: Document, wanted: dict[int, set[int]]) -> list[SourceUnit]:
    units = []
    for table in parsed.tables:
        if table.ordinal not in wanted:
            continue
        for row, col, text, row_span, col_span, bbox in table.iter_cells():
            if not text or (row >= table.header_rows and row not in wanted[table.ordinal]):
                continue
            quote = table.raw_text_at(row, col)
            if not quote or not normalize_quote(quote):
                continue
            page = (
                None
                if document.source_kind == "html_filing"
                else (table.row_pages[row][0] if table.row_pages else table.page_no)
            )
            units.append(
                SourceUnit(
                    document_id=document.document_id,
                    source_sha256=document.source_sha256,
                    locator=Locator(
                        kind="table_cell",
                        source_anchor=None,
                        page=page,
                        bbox=bbox.as_list() if bbox is not None else None,
                        table_ordinal=table.ordinal,
                        row=row,
                        col=col,
                    ),
                    quote=quote,
                    quote_sha256=content_sha256(normalize_quote(quote).encode()),
                    is_header=row < table.header_rows,
                    row_span=row_span,
                    col_span=col_span,
                )
            )
    return units


def fact_from_production(
    parsed,
    units: list[SourceUnit],
    document: Document,
    table: int,
    row: int,
    col: int,
    contexts: list[SourceContext] | None = None,
) -> FactTruth:
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    fact = next(
        c for c in candidates if c.source_table_ordinal == table and c.source_cell == (row, col)
    )
    if not fact.is_complete():
        raise ValueError("公开生产事实口径不完整")
    cell = next(
        u
        for u in units
        if u.document_id == document.document_id
        and (u.locator.table_ordinal, u.locator.row, u.locator.col) == (table, row, col)
    )
    label = next(
        u
        for u in units
        if u.document_id == document.document_id
        and not u.is_header
        and u.locator.table_ordinal == table
        and u.locator.row == row
        and u.locator.col == 0
    )
    header = next(
        u
        for u in units
        if u.document_id == document.document_id
        and u.is_header
        and u.locator.table_ordinal == table
        and u.locator.col == col
        and any(ch.isdigit() for ch in u.quote)
    )
    row_label, period_header = label.quote, header.quote
    mapping = next((item for item in contexts or [] if item.cell_key == cell.key), None)
    if mapping is not None:
        index = {unit.key: unit for unit in units}
        row_label = mapping.row_label_joiner.join(
            index[key].quote for key in mapping.row_label_keys
        )
        period_header = mapping.period_header_joiner.join(
            index[key].quote for key in mapping.period_header_keys
        )
    source = Source(
        document_id=document.document_id,
        source_sha256=document.source_sha256,
        locator=cell.locator,
        quote=cell.quote,
        quote_sha256=cell.quote_sha256,
        normalization_version="quote-norm-v1",
        row_label=row_label,
        period_header=period_header,
    )
    identity = FinancialIdentity.model_validate(
        {
            "document_id": document.document_id,
            "entity_key": document.entity_key,
            "metric_code": fact.metric_code,
            "scope": fact.scope.value,
            "period_type": fact.period_type.value,
            "period_start": fact.period_start.isoformat() if fact.period_start else None,
            "period_end": fact.period_end.isoformat(),
            "unit": fact.unit,
            "scale": fact.scale,
            "currency": fact.currency,
            "authority": fact.source_authority,
        }
    )
    return FactTruth(identity=identity, value=str(fact.value), sources=[source])


def pdf_contexts(
    raw: bytes, parsed, units: list[SourceUnit], document: Document
) -> list[SourceContext]:
    """按真实字形补回网格丢失的上下文；不改 P1 网格、不猜测缺失页或年份。"""
    import pymupdf

    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    selected = {(268, (41, 2)), (264, (25, 3)), (264, (25, 2))}
    contexts = []
    with pymupdf.open(stream=raw, filetype="pdf") as source:
        for fact in candidates:
            if (fact.source_table_ordinal, fact.source_cell) not in selected:
                continue
            cell = next(
                u
                for u in units
                if u.document_id == document.document_id
                and (u.locator.table_ordinal, (u.locator.row, u.locator.col))
                == (fact.source_table_ordinal, fact.source_cell)
            )
            if cell.locator.page is None or cell.locator.bbox is None or fact.period_end is None:
                raise ValueError("缺失 PDF 原格定位或期间，不补上下文")
            page = source[cell.locator.page - 1]
            if page.rotation != 0:
                raise ValueError("本版字形重放不隐式转换旋转页")
            cx0, cy0, cx1, cy1 = cell.locator.bbox
            labels, headers = [], []
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [s for s in line["spans"] if s["text"].strip()]
                    if not spans:
                        continue
                    text = "".join(s["text"] for s in spans)
                    x0, y0, x1, y1 = line["bbox"]
                    if fact.label in text and x1 <= cx0 and y0 < cy1 and cy0 < y1:
                        labels.append(spans)
                    if (
                        text.startswith(str(fact.period_end.year))
                        and "年" in text
                        and y1 <= cy0
                        and x0 < cx1
                        and cx0 < x1
                    ):
                        headers.append(spans)
            if len(labels) != 1 or len(headers) != 1:
                raise ValueError("原页行标签或期间不唯一，不任选一个出处")
            keys = []
            for group in (labels[0], headers[0]):
                group_keys = []
                for span in group:
                    unit = SourceUnit(
                        document_id=document.document_id,
                        source_sha256=document.source_sha256,
                        locator=Locator(
                            kind="pdf_region",
                            source_anchor=None,
                            page=cell.locator.page,
                            bbox=list(span["bbox"]),
                            table_ordinal=None,
                            row=None,
                            col=None,
                        ),
                        quote=span["text"],
                        quote_sha256=content_sha256(normalize_quote(span["text"]).encode()),
                        is_header=False,
                        row_span=1,
                        col_span=1,
                    )
                    if unit.key not in {u.key for u in units}:
                        units.append(unit)
                    group_keys.append(unit.key)
                keys.append(group_keys)
            contexts.append(
                SourceContext(
                    cell_key=cell.key,
                    row_label_keys=keys[0],
                    period_header_keys=keys[1],
                    row_label_joiner="",
                    period_header_joiner="",
                )
            )
    return contexts


def build() -> dict:
    original, original_hash = load_gold(
        FIXTURES / "public-gold-v1.json",
        FIXTURES / "public-gold-v1.access.json",
        operator="engineer",
    )
    apple = original.documents[0]
    raw = (ROOT / "backend/var/samples/html/aapl-10k.htm").read_bytes()
    if content_sha256(raw) != apple.source_sha256:
        raise ValueError("公开 Apple 源字节漂移")
    parsed = parse_document(raw, filename="aapl-10k.htm")
    units = table_units(parsed, apple, {22: {19}})
    block = next(b for b in parsed.blocks if b.source_anchor == "html[1]>body[1]>div[108]#1")
    units.append(
        SourceUnit(
            document_id=apple.document_id,
            source_sha256=apple.source_sha256,
            locator=Locator(
                kind="html_anchor",
                source_anchor=block.source_anchor,
                page=None,
                bbox=None,
                table_ordinal=None,
                row=None,
                col=None,
            ),
            quote=block.text,
            quote_sha256=content_sha256(normalize_quote(block.text).encode()),
            is_header=False,
            row_span=1,
            col_span=1,
        )
    )
    first = fact_from_production(parsed, units, apple, 22, 19, 3)
    second = fact_from_production(parsed, units, apple, 22, 19, 9)
    metadata = json.loads((ROOT / "backend/var/samples/a-share/000001-annual.json").read_bytes())
    pdf_raw = (ROOT / "backend/var/samples/a-share/000001-annual.pdf").read_bytes()
    if content_sha256(pdf_raw) != metadata["sha256"]:
        raise ValueError("已见平安银行 PDF 源字节漂移")
    bank = Document(
        document_id="ashare-000001-2024",
        entity_key="sz000001",
        market="A_SHARE",
        language="zh",
        source_kind="native_pdf",
        source_sha256=metadata["sha256"],
        source_url=metadata["source_url"],
        family_id="ashare-000001-fy2024",
        split="train",
        exposure="seen",
    )
    pdf = parse_document(pdf_raw, filename="000001-annual.pdf")
    units.extend(table_units(pdf, bank, {264: {25}, 268: {41}}))
    contexts = pdf_contexts(pdf_raw, pdf, units, bank)
    inputs = [
        fact_from_production(pdf, units, bank, t, r, c, contexts)
        for t, r, c in ((268, 41, 2), (264, 25, 3), (264, 25, 2))
    ]
    paragraph = next(
        b
        for b in pdf.blocks
        if b.block_type.value == "para" and len(b.text) > 60 and b.bbox is not None
    )
    pdf_unit = SourceUnit(
        document_id=bank.document_id,
        source_sha256=bank.source_sha256,
        locator=Locator(
            kind="pdf_region",
            source_anchor=None,
            page=paragraph.page_no,
            bbox=paragraph.bbox.as_list(),
            table_ordinal=None,
            row=None,
            col=None,
        ),
        quote=paragraph.text,
        quote_sha256=content_sha256(normalize_quote(paragraph.text).encode()),
        is_header=False,
        row_span=1,
        col_span=1,
    )
    units.append(pdf_unit)
    catalog = SourceCatalog(
        schema_version="p3-match-source-v1",
        parser_version=__version__,
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        documents=[apple, bank],
        units=units,
        contexts=contexts,
    )
    # 修订已见 pilot 的错标上下文：原格包含逗号后的空格，不放宽规范化规则。
    revised = original.model_dump(mode="json")
    revised["dataset_id"] = "p3-public-match-pilot-v2"

    def correct(value):
        if isinstance(value, dict):
            if value.get("period_header") in ("September 27,2025", "September 28,2024"):
                value["period_header"] = value["period_header"].replace(",", ", ")
            for item in value.values():
                correct(item)
        elif isinstance(value, list):
            for item in value:
                correct(item)

    correct(revised)
    revised["documents"].append(bank.model_dump(mode="json"))
    roa = json.loads((FIXTURES / "real-roa-v1.json").read_bytes())
    revised["cases"].append(
        {
            "gold_id": "public-pingan-roa",
            "kind": "structured",
            "annotation_stage": "acceptance_ready",
            "query": "平安银行 2024 年度合并 ROA 是多少？",
            "query_family": "pingan-roa-2024",
            "split": "train",
            "document_ids": [bank.document_id],
            "allowed_document_ids": [bank.document_id],
            "intent": "compute",
            "route": "calculation",
            "requirements": ["numeric", "calc_inputs"],
            "evidence_groups": [
                {"group_id": f"roa-{i}", "space": "calc", "alternatives": fact["sources"]}
                for i, fact in enumerate(roa["calculation"]["inputs"])
            ],
            "financial_identities": [f["identity"] for f in roa["calculation"]["inputs"]],
            "binding": {
                "state": "unbound",
                "corpus_sha256": None,
                "current_chunk_ids": [],
                "current_fact_ids": [],
                "current_cell_ids": [],
            },
            "expected_sufficiency": "sufficient",
            "answer_slots": [roa],
            "annotation_origin": "已批准旧 P2 三源格 ROA；仅作公开契约回归，不是正式题集",
        }
    )
    pdf_source = Source(
        document_id=bank.document_id,
        source_sha256=bank.source_sha256,
        locator=pdf_unit.locator,
        quote=pdf_unit.quote[:40],
        quote_sha256=content_sha256(normalize_quote(pdf_unit.quote[:40]).encode()),
        normalization_version="quote-norm-v1",
        row_label=None,
        period_header=None,
    )
    revised["cases"].append(
        {
            "gold_id": "public-pingan-narrative",
            "kind": "narrative_single_hop",
            "annotation_stage": "acceptance_ready",
            "query": "平安银行 2024 年分红方案的原文是什么？",
            "query_family": "pingan-dividend-2024",
            "split": "train",
            "document_ids": [bank.document_id],
            "allowed_document_ids": [bank.document_id],
            "intent": "text_evidence",
            "route": "text_retrieval",
            "requirements": ["text"],
            "evidence_groups": [
                {
                    "group_id": "dividend-region",
                    "space": "narrative",
                    "alternatives": [pdf_source.model_dump(mode="json")],
                }
            ],
            "financial_identities": [],
            "binding": {
                "state": "unbound",
                "corpus_sha256": None,
                "current_chunk_ids": [],
                "current_fact_ids": [],
                "current_cell_ids": [],
            },
            "expected_sufficiency": "sufficient",
            "answer_slots": [],
            "annotation_origin": "已见 PDF 生产原文子引用，非正式人工题集",
        }
    )
    gold = GoldManifest.model_validate(revised)
    delta = Calculation(
        formula_version="absolute-delta-v1",
        formula="current - base",
        inputs=[first, second],
        input_roles=["current", "base"],
    )
    delta_slot = AnswerSlot(
        slot_id="delta",
        carrier="deterministic_calc",
        value=str(delta.expected_value()),
        unit="million",
        scale=1000000,
        currency="USD",
        fact=None,
        calculation=delta,
        cell_source=None,
    )
    roa_calc = Calculation(
        formula_version="metric-roa-v1",
        formula="net_income / ((opening_total_assets + ending_total_assets) / 2)",
        inputs=inputs,
        input_roles=["net_income", "opening_total_assets", "ending_total_assets"],
    )
    roa_slot = AnswerSlot(
        slot_id="roa",
        carrier="deterministic_calc",
        value=str(roa_calc.expected_value()),
        unit="ratio",
        scale=1,
        currency=None,
        fact=None,
        calculation=roa_calc,
        cell_source=None,
    )

    def candidate(name, space, doc, fact=None, calc=None):
        context_keys = {
            key
            for context in contexts
            for key in context.row_label_keys + context.period_header_keys
        }
        return MatchCandidate(
            candidate_id=name,
            catalog_sha256=catalog.fingerprint,
            parser_version=catalog.parser_version,
            locator_version=catalog.locator_version,
            normalization_version=catalog.normalization_version,
            space=space,
            table_kind="row" if space == "table" else None,
            references=[
                {"unit_key": u.key, "quote": u.quote}
                for u in units
                if u.document_id == doc
                and (
                    u.locator.kind != "table_cell" and u.key not in context_keys
                    if space == "narrative"
                    else u.locator.kind == "table_cell" or u.key in context_keys
                )
            ],
            fact=fact,
            calculation=calc,
        )

    candidates = {
        "public-aapl-operating-income": [
            candidate("apple-fact", "fact", apple.document_id, fact=first)
        ],
        "public-aapl-operating-income-delta": [
            candidate("apple-delta", "calc", apple.document_id, calc=delta_slot)
        ],
        "public-aapl-table": [candidate("apple-row", "table", apple.document_id)],
        "public-aapl-narrative": [candidate("apple-paragraph", "narrative", apple.document_id)],
        "public-aapl-diagnostic": [
            candidate("apple-fact", "fact", apple.document_id, fact=first),
            candidate("apple-paragraph", "narrative", apple.document_id),
        ],
        "public-pingan-roa": [candidate("pingan-roa", "calc", bank.document_id, calc=roa_slot)],
        "public-pingan-narrative": [candidate("pingan-paragraph", "narrative", bank.document_id)],
    }
    results = [evaluate_groups(candidates[c.gold_id], case=c, catalog=catalog) for c in gold.cases]
    if not all(result["complete"] for result in results):
        raise ValueError("公开重放未覆盖全部必需来源组，不封存正向 golden")
    dump(FIXTURES / "public-gold-v2.json", gold.model_dump(mode="json"))
    dump(
        FIXTURES / "public-gold-v2.access.json",
        {
            "schema_version": "p3-gold-access-v1",
            "artifact_sha256": content_sha256((FIXTURES / "public-gold-v2.json").read_bytes()),
            "visibility": "public_train_dev",
            "prepared_by": "engineer",
        },
    )
    dump(FIXTURES / "match-source-v1.json", catalog.model_dump(mode="json"))
    dump(
        FIXTURES / "match-candidates-v1.json",
        {key: [c.model_dump(mode="json") for c in value] for key, value in candidates.items()},
    )
    expected = {
        "schema_version": "p3-match-golden-v1",
        "match_version": "evidence-match-v1",
        "cases": results,
        "source_replay": {
            "original_public_gold_sha256": original_hash,
            "source_hashes": [d.source_sha256 for d in catalog.documents],
            "producer": "parse_document + extract_facts + Decimal Calculation",
            "gold_injected_as_candidate_values": False,
        },
        "formal_acceptance": False,
    }
    dump(FIXTURES / "match-golden-v1.json", expected)
    return {
        "cases": len(results),
        "complete": sum(r["complete"] for r in results),
        "groups": sum(r["denominator"] for r in results),
        "matched": sum(r["numerator"] for r in results),
        "formal_acceptance": False,
    }


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
