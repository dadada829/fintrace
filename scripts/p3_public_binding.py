"""公开标注绑定到真实源格/段落及完整事实；保留全部固定分母与失败。"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
import pymupdf
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.ingest.normalize import normalize_text
from scripts.p3_evidence_match import SourceCatalog, SourceUnit
from scripts.p3_gold_contract import (
    AccessManifest,
    Binding,
    Case,
    FactTruth,
    GoldManifest,
    content_sha256,
    normalize_quote,
)
from scripts.p3_public_corpus import inventory, runtime_dsn, snapshot, verified_bytes
from scripts.p3_split_gold import write_new

PACKET = ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1"


def contains_box(actual: list[float] | None, expected: list[float] | None) -> bool:
    return bool(
        actual
        and expected
        and actual[0] <= expected[0]
        and actual[1] <= expected[1]
        and actual[2] >= expected[2]
        and actual[3] >= expected[3]
    )


def unique_subquote(actual: str, expected: str) -> str | None:
    left, right = normalize_quote(actual), normalize_quote(expected)
    return (
        left[left.index(right) : left.index(right) + len(right)]
        if right and left.count(right) == 1
        else None
    )


def original_region_cells(
    page: Any, box: list[float], quote: str, cells: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """核对被表格列界切开的正文：原页逐字回读与源格拼接必须同时成立。

    中文字形可跨越抽取列界，不能要求整个 word 只落在一个格内。
    只连接与原区域相交的真实文字格；允许版面空白差异，不删除标点或负号。
    原页 quote 本身仍按冻结 quote-norm-v1 保留，不改覆盖函数。
    """
    region = pymupdf.Rect(box)
    original = page.get_text("text", clip=region).strip()
    if normalize_quote(original) != normalize_quote(quote):
        return []
    selected = [
        c
        for c in cells
        if c["bbox"] and c["raw_text"] and region.intersects(pymupdf.Rect(c["bbox"]))
    ]
    selected.sort(key=lambda c: (c["bbox"][1], c["bbox"][0], c["row_idx"], c["col_idx"]))
    compact = lambda text: "".join(normalize_quote(text).split())  # noqa: E731
    if compact("".join(c["raw_text"] for c in selected)) != compact(quote):
        return []
    raw = page.get_text("rawdict", clip=region)
    glyphs = [
        char
        for block in raw["blocks"]
        if block["type"] == 0
        for line in block["lines"]
        for span in line["spans"]
        for char in span["chars"]
        if char["c"].strip()
    ]
    if not glyphs or any(
        not any(
            pymupdf.Rect(c["bbox"]).intersects(pymupdf.Rect(char["bbox"]))
            and char["c"] in c["raw_text"]
            for c in selected
        )
        for char in glyphs
    ):
        return []
    return selected


class LiveSources:
    def __init__(self, conn: Any, catalog: SourceCatalog) -> None:
        self.conn, self.catalog = conn, catalog
        self.documents = {
            d["file_hash"]: d
            for d in conn.execute("SELECT doc_id::text,file_hash,version FROM documents").fetchall()
        }
        self.document_ids = {
            d.document_id: self.documents.get(d.source_sha256) for d in catalog.documents
        }
        self.units: dict[str, dict[str, Any]] = {}
        self.missing: dict[str, str] = {}
        self.fact_rows: dict[str, dict[str, Any]] = {}
        self._blocks: dict[tuple[str, int], list[dict[str, Any]]] = {}
        self.context_keys = {
            key
            for context in catalog.contexts
            for key in context.row_label_keys + context.period_header_keys
        }

    def cell(self, unit: SourceUnit, doc_id: str) -> dict[str, Any] | None:
        loc = unit.locator
        rows = self.conn.execute(
            "SELECT c.cell_id::text,c.raw_text,c.value_num,c.bbox,c.page_no,c.row_idx,c.col_idx,"
            "t.table_id::text,t.ordinal,t.unit,t.scale,t.currency,c.row_span,c.col_span "
            "FROM table_cells c JOIN tables t USING(table_id) "
            "WHERE t.doc_id=%s AND t.ordinal=%s AND c.row_idx=%s AND c.col_idx=%s",
            (doc_id, loc.table_ordinal, loc.row, loc.col),
        ).fetchall()
        valid = [
            r
            for r in rows
            if normalize_quote(r["raw_text"] or "") == normalize_quote(unit.quote)
            and (
                loc.page is None or (r["page_no"] == loc.page and contains_box(r["bbox"], loc.bbox))
            )
        ]
        relocated = False
        if not valid and loc.page is not None and loc.bbox is not None:
            # 跨页合并可改变逻辑表序号/行号；只接受同原页、逐字引文与逐坐标相等的唯一格。
            rows = self.conn.execute(
                "SELECT c.cell_id::text,c.raw_text,c.value_num,c.bbox,c.page_no,"
                "c.row_idx,c.col_idx,"
                "t.table_id::text,t.ordinal,t.unit,t.scale,t.currency,c.row_span,c.col_span "
                "FROM table_cells c JOIN tables t USING(table_id) "
                "WHERE t.doc_id=%s AND c.page_no=%s",
                (doc_id, loc.page),
            ).fetchall()
            valid = [
                r
                for r in rows
                if r["bbox"] == loc.bbox
                and normalize_quote(r["raw_text"] or "") == normalize_quote(unit.quote)
            ]
            relocated = True
        if len(valid) != 1:
            return None
        row = valid[0]
        chunks = self.conn.execute(
            "SELECT chunk_id::text FROM chunks WHERE table_id=%s "
            "AND row_idx=%s AND chunk_type='row'",
            (row["table_id"], row["row_idx"]),
        ).fetchall()
        return {
            "quote": normalize_quote(row["raw_text"]),
            "cell_ids": [row["cell_id"]],
            "chunk_ids": [r["chunk_id"] for r in chunks],
            "block_ids": [],
            "mapping_kind": "exact_original_geometry_relocation" if relocated else "live_cell",
            "cell": {
                **row,
                "value_num": str(row["value_num"]) if row["value_num"] is not None else None,
            },
        }

    def paragraph(self, unit: SourceUnit, doc_id: str) -> dict[str, Any] | None:
        loc = unit.locator
        if loc.kind == "html_anchor":
            blocks = self.conn.execute(
                "SELECT block_id::text,order_index,text,bbox FROM blocks "
                "WHERE doc_id=%s AND source_anchor=%s ORDER BY order_index",
                (doc_id, loc.source_anchor),
            ).fetchall()
            candidates = [blocks] if len(blocks) == 1 else []
        else:
            key = (doc_id, loc.page or 0)
            if key not in self._blocks:
                self._blocks[key] = self.conn.execute(
                    "SELECT block_id::text,order_index,text,bbox FROM blocks "
                    "WHERE doc_id=%s AND page_no=%s AND text IS NOT NULL ORDER BY order_index",
                    (doc_id, loc.page),
                ).fetchall()
            blocks = self._blocks[key]
            candidates = []
            for start in range(len(blocks)):
                for end in range(start, min(start + 12, len(blocks))):
                    part = blocks[start : end + 1]
                    boxes = [r["bbox"] for r in part if r["bbox"]]
                    area = (
                        [
                            min(b[0] for b in boxes),
                            min(b[1] for b in boxes),
                            max(b[2] for b in boxes),
                            max(b[3] for b in boxes),
                        ]
                        if boxes
                        else None
                    )
                    if contains_box(area, loc.bbox) and unique_subquote(
                        "\n".join(r["text"] or "" for r in part), normalize_text(unit.quote)
                    ):
                        candidates.append(part)
                        break
        if not candidates:
            if loc.kind != "pdf_region":
                return None
            # 原页正文有时位于说明性表格内，生产解析会将其存成文字格。
            cells = self.conn.execute(
                "SELECT c.cell_id::text,c.raw_text,c.bbox,c.row_idx,t.table_id::text "
                "FROM table_cells c JOIN tables t USING(table_id) "
                "WHERE t.doc_id=%s AND c.page_no=%s",
                (doc_id, loc.page),
            ).fetchall()
            found = [
                r
                for r in cells
                if contains_box(r["bbox"], loc.bbox)
                and unique_subquote(r["raw_text"] or "", normalize_text(unit.quote))
            ]
            if len(found) != 1:
                return None
            row = found[0]
            chunks = self.conn.execute(
                "SELECT chunk_id::text FROM chunks WHERE table_id=%s "
                "AND ((row_idx=%s AND chunk_type='row') OR chunk_type='intro')",
                (row["table_id"], row["row_idx"]),
            ).fetchall()
            quote = unique_subquote(row["raw_text"], normalize_text(unit.quote))
            return {
                "quote": quote,
                "cell_ids": [row["cell_id"]],
                "block_ids": [],
                "chunk_ids": [r["chunk_id"] for r in chunks],
                "mapping_kind": "narrative_in_live_table_cell",
                "live_quote_exact": quote == normalize_quote(unit.quote),
            }
        shortest = min(candidates, key=len)
        quote = unique_subquote(
            "\n".join(r["text"] or "" for r in shortest), normalize_text(unit.quote)
        )
        if quote is None:
            return None
        low, high = shortest[0]["order_index"], shortest[-1]["order_index"]
        chunks = self.conn.execute(
            "SELECT chunk_id::text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
            "AND min_block_order<=%s AND max_block_order>=%s",
            (doc_id, low, high),
        ).fetchall()
        if not chunks:
            return None
        return {
            "quote": quote,
            "cell_ids": [],
            "block_ids": [r["block_id"] for r in shortest],
            "chunk_ids": [r["chunk_id"] for r in chunks],
            "mapping_kind": "live_block",
            "live_quote_exact": quote == normalize_quote(unit.quote),
        }

    def load(self) -> None:
        for unit in self.catalog.units:
            if unit.key in self.context_keys:
                continue
            doc = self.document_ids[unit.document_id]
            found = (
                None
                if doc is None
                else (
                    self.cell(unit, doc["doc_id"])
                    if unit.locator.kind == "table_cell"
                    else self.paragraph(unit, doc["doc_id"])
                )
            )
            if found is None:
                self.missing[unit.key] = "live_original_source_not_found"
            else:
                self.units[unit.key] = found

    def load_original_contexts(self, sources: list[Any]) -> None:
        """原页字形绑定到已核对的金额所在真实表；不宣称字形已存入数据库。"""
        paths = {s.document.document_id: s for s in sources}
        units = {u.key: u for u in self.catalog.units}
        self.load_original_html_blocks(paths)
        pdf_documents = {u.document_id for u in self.catalog.units if u.locator.page is not None}
        for document_id in pdf_documents:
            raw = verified_bytes(paths[document_id])
            with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                doc = self.document_ids[document_id]
                if doc is None:
                    continue
                for unit in self.catalog.units:
                    if (
                        unit.document_id != document_id
                        or unit.key in self.units
                        or unit.key in self.context_keys
                        or unit.locator.kind != "pdf_region"
                    ):
                        continue
                    page, box = unit.locator.page, unit.locator.bbox
                    if page is None or box is None:
                        continue
                    quote = pdf[page - 1].get_text("text", clip=pymupdf.Rect(box)).strip()
                    if normalize_quote(quote) != normalize_quote(unit.quote):
                        continue
                    words = pdf[page - 1].get_text("words", clip=pymupdf.Rect(box))
                    blocks = self.conn.execute(
                        "SELECT block_id::text AS container_id,text,bbox,order_index,"
                        "NULL::text AS cell_id,NULL::text AS table_id,NULL::int AS row_idx "
                        "FROM blocks "
                        "WHERE doc_id=%s AND page_no=%s AND text IS NOT NULL",
                        (doc["doc_id"], page),
                    ).fetchall()
                    blocks += self.conn.execute(
                        "SELECT c.cell_id::text AS container_id,c.raw_text AS text,c.raw_text,"
                        "c.col_idx,c.bbox,"
                        "NULL::int AS order_index,c.cell_id::text,t.table_id::text,c.row_idx "
                        "FROM table_cells c JOIN tables t USING(table_id) "
                        "WHERE t.doc_id=%s AND c.page_no=%s AND c.raw_text IS NOT NULL",
                        (doc["doc_id"], page),
                    ).fetchall()
                    selected: dict[str, dict[str, Any]] = {}
                    split_cells = original_region_cells(
                        pdf[page - 1],
                        box,
                        unit.quote,
                        [r for r in blocks if r["cell_id"]],
                    )
                    if split_cells:
                        selected = {r["container_id"]: r for r in split_cells}
                        words = []  # 下方走相同 chunk 溯源；原页字形/格拼接已独立核验。
                    for word in words:
                        found = [
                            r
                            for r in blocks
                            if contains_box(r["bbox"], list(word[:4]))
                            and "".join(normalize_quote(word[4]).split())
                            in "".join(normalize_quote(r["text"]).split())
                        ]
                        if not found:
                            break
                        selected.update({r["container_id"]: r for r in found})
                    else:
                        if (not words and not split_cells) or not selected:
                            continue
                        chunks: set[str] = set()
                        for block in selected.values():
                            if block["cell_id"]:
                                rows = self.conn.execute(
                                    "SELECT chunk_id::text FROM chunks WHERE table_id=%s "
                                    "AND ((chunk_type='row' AND row_idx=%s) OR chunk_type='intro')",
                                    (block["table_id"], block["row_idx"]),
                                ).fetchall()
                            else:
                                rows = self.conn.execute(
                                    "SELECT chunk_id::text FROM chunks WHERE doc_id=%s "
                                    "AND chunk_type='text' AND min_block_order<=%s "
                                    "AND max_block_order>=%s",
                                    (doc["doc_id"], block["order_index"], block["order_index"]),
                                ).fetchall()
                            if not rows and not block["cell_id"]:
                                break
                            chunks.update(r["chunk_id"] for r in rows)
                        else:
                            self.units[unit.key] = {
                                "quote": normalize_quote(quote),
                                "cell_ids": sorted(
                                    b["cell_id"] for b in selected.values() if b["cell_id"]
                                ),
                                "block_ids": sorted(
                                    b["container_id"] for b in selected.values() if not b["cell_id"]
                                ),
                                "chunk_ids": sorted(chunks),
                                "mapping_kind": "original_pdf_region_to_live_containers",
                                "original_glyphs_verified": len(words),
                                "split_cell_original_region_verified": bool(split_cells),
                                "live_quote_exact": False,
                                "binding_text_comparison": "glyph_geometry_and_layout_whitespace",
                            }
                            self.missing.pop(unit.key, None)
                for context in self.catalog.contexts:
                    target = self.units.get(context.cell_key)
                    if target is None or units[context.cell_key].document_id != document_id:
                        continue
                    for key in context.row_label_keys + context.period_header_keys:
                        unit = units[key]
                        page = unit.locator.page
                        box = unit.locator.bbox
                        if page is None or box is None:
                            raise ValueError("approved_context_geometry_missing")
                        quote = pdf[page - 1].get_text("text", clip=pymupdf.Rect(box)).strip()
                        if normalize_quote(quote) != normalize_quote(unit.quote):
                            self.missing[key] = "original_context_replay_mismatch"
                            continue
                        self.units[key] = {
                            "quote": normalize_quote(quote),
                            "cell_ids": [],
                            "block_ids": [],
                            "chunk_ids": target["chunk_ids"],
                            "mapping_kind": "original_pdf_context_for_live_table",
                            "live_quote_exact": False,
                            "table_id": target["cell"]["table_id"],
                            "context_for_cell_key": context.cell_key,
                        }
        for key in self.context_keys - self.units.keys():
            self.missing.setdefault(key, "live_context_parent_cell_missing")

    def load_original_html_blocks(self, paths: dict[str, Any]) -> None:
        """原 DOM 引文与已写入的规范化块分别重放，精确连接同一真实锚点。"""
        from app.ingest.layout import html_blocks
        from app.ingest.parser import _decode_html
        from app.rag.original_html import read_html_regions

        documents = {
            u.document_id
            for u in self.catalog.units
            if u.locator.kind == "html_anchor" and u.key not in self.units
        }
        for document_id in documents:
            doc = self.document_ids[document_id]
            if doc is None:
                continue
            raw = verified_bytes(paths[document_id])
            native = {
                r.source_anchor: r
                for r in read_html_regions(
                    raw, source_sha256=paths[document_id].document.source_sha256
                )
                if r.source_anchor
            }
            decoded, warnings = _decode_html(raw)
            if warnings:
                raise ValueError("original_html_binding_lossy_decode_refused")
            canonical = {b.source_anchor: b for b in html_blocks(decoded) if b.source_anchor}
            for unit in self.catalog.units:
                if unit.document_id != document_id or unit.key in self.units:
                    continue
                anchor = unit.locator.source_anchor
                if unit.locator.kind != "html_anchor" or anchor is None:
                    continue
                original, replay = native.get(anchor), canonical.get(anchor)
                if (
                    original is None
                    or replay is None
                    or normalize_quote(original.quote) != normalize_quote(unit.quote)
                ):
                    continue
                blocks = self.conn.execute(
                    "SELECT block_id::text,order_index,text,bbox FROM blocks "
                    "WHERE doc_id=%s AND source_anchor=%s ORDER BY order_index",
                    (doc["doc_id"], anchor),
                ).fetchall()
                if len(blocks) != 1 or normalize_quote(blocks[0]["text"] or "") != normalize_quote(
                    replay.text
                ):
                    continue
                chunks = self.conn.execute(
                    "SELECT chunk_id::text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
                    "AND min_block_order<=%s AND max_block_order>=%s",
                    (doc["doc_id"], blocks[0]["order_index"], blocks[0]["order_index"]),
                ).fetchall()
                if not chunks:
                    continue
                self.units[unit.key] = {
                    "quote": normalize_quote(original.quote),
                    "cell_ids": [],
                    "block_ids": [blocks[0]["block_id"]],
                    "chunk_ids": [r["chunk_id"] for r in chunks],
                    "mapping_kind": "original_html_context_for_live_block",
                    "live_quote_exact": False,
                    "native_anchor_verified": anchor,
                    "canonical_block_replay_exact": True,
                }
                self.missing.pop(unit.key, None)

    def fact(self, expected: FactTruth) -> tuple[dict[str, Any] | None, str | None]:
        identity = expected.identity
        doc = self.document_ids.get(identity.document_id)
        if doc is None:
            return None, "live_document_missing"
        rows = self.conn.execute(
            "SELECT f.*,e.cik,e.ticker,e.market,c.raw_text,t.doc_id::text,d.file_hash "
            "FROM facts f JOIN entities e USING(entity_id) "
            "JOIN table_cells c ON c.cell_id=f.source_cell_id "
            "JOIN tables t USING(table_id) JOIN documents d ON d.doc_id=t.doc_id "
            "WHERE t.doc_id=%s AND f.metric_code=%s AND f.scope=%s AND f.period_type=%s "
            "AND f.period_end=%s AND f.period_start IS NOT DISTINCT FROM %s "
            "AND f.unit=%s AND f.scale=%s AND f.currency IS NOT DISTINCT FROM %s "
            "AND f.source_authority=%s ORDER BY f.fact_id",
            (
                doc["doc_id"],
                identity.metric_code,
                identity.scope,
                identity.period_type,
                identity.period_end,
                identity.period_start,
                identity.unit,
                identity.scale,
                identity.currency,
                identity.authority,
            ),
        ).fetchall()
        matched = []
        for row in rows:
            if (row["cik"] if row["market"] == "SEC" else row["ticker"]) != identity.entity_key:
                continue
            if row["value_num"] != Decimal(expected.value):
                continue
            if row["source_chunk_id"] is None:
                continue
            same = [
                u
                for u in self.catalog.units
                if u.document_id == identity.document_id
                and u.locator.kind == "table_cell"
                and u.key in self.units
                and str(row["source_cell_id"]) in self.units[u.key]["cell_ids"]
            ]
            if not same:
                continue
            if not any(
                s.locator == u.locator and normalize_quote(s.quote) == normalize_quote(u.quote)
                for s in expected.sources
                for u in same
            ):
                continue
            matched.append(row)
        if len(matched) != 1:
            return None, "live_fact_identity_value_or_original_source_mismatch"
        row = matched[0]
        self.fact_rows[str(row["fact_id"])] = row
        return row, None


def required_units(case: Case, catalog: SourceCatalog) -> set[str]:
    required: set[str] = set()
    for source in case.sources():
        eligible = [
            u
            for u in catalog.units
            if u.document_id == source.document_id
            and u.source_sha256 == source.source_sha256
            and u.locator == source.locator
            and normalize_quote(source.quote) in normalize_quote(u.quote)
        ]
        if not eligible:
            raise ValueError("approved_source_catalog_incomplete")
        required.update(u.key for u in eligible)
    for context in catalog.contexts:
        if context.cell_key in required:
            required.update(context.row_label_keys + context.period_header_keys)
    return required


def bind_case(case: Case, live: LiveSources, corpus_sha256: str) -> tuple[Case, dict[str, Any]]:
    required = required_units(case, live.catalog)
    missing = required - live.units.keys()
    fact_ids = set()
    cells = set()
    chunks = set()
    errors = []
    for key in required & live.units.keys():
        cells.update(live.units[key]["cell_ids"])
        chunks.update(live.units[key]["chunk_ids"])
    for slot in case.answer_slots or []:
        truths = [slot.fact] if slot.fact else slot.calculation.inputs if slot.calculation else []
        for fact in truths:
            row, error = live.fact(fact)
            if error or row is None:
                errors.append(error or "live_fact_missing")
            else:
                fact_ids.add(str(row["fact_id"]))
                cells.add(str(row["source_cell_id"]))
                chunks.add(str(row["source_chunk_id"]))
    if missing:
        errors.append("live_source_or_context_missing")
    ready = not errors and bool(chunks or fact_ids or cells)
    binding = (
        Binding(
            state="bound",
            corpus_sha256=corpus_sha256,
            current_chunk_ids=sorted(chunks),
            current_fact_ids=sorted(fact_ids),
            current_cell_ids=sorted(cells),
        )
        if ready
        else case.binding
    )
    updated = Case.model_validate(
        {**case.model_dump(mode="json"), "binding": binding.model_dump(mode="json")}
    )
    return updated, {
        "gold_id": case.gold_id,
        "split": case.split,
        "kind": case.kind,
        "bound": ready,
        "required_units": len(required),
        "missing_unit_keys": sorted(missing),
        "errors": errors,
        "fact_ids": sorted(fact_ids),
        "cell_ids": sorted(cells),
        "chunk_ids": sorted(chunks),
    }


def bind(output: Path, *, source_corrections: Path | None = None) -> dict[str, Any]:
    sources, plan = inventory()
    for source in sources:
        verified_bytes(source)
    raw = (PACKET / "gold.json").read_bytes()
    review = json.loads(
        (
            ROOT
            / "docs/evaluation/p3/public-train-dev-160-reviewed-v1/annotation-review-receipt.json"
        ).read_bytes()
    )
    if review["status"] != "reviewed" or review["gold_sha256"] != content_sha256(raw):
        raise ValueError("approved_public_gold_review_binding_drift")
    gold = GoldManifest.model_validate_json(raw)
    catalog = SourceCatalog.model_validate_json((PACKET / "sources.json").read_bytes())
    correction_receipt = None
    if source_corrections is not None:
        from scripts.p3_public_source_corrections import apply_source_corrections

        gold, catalog, correction_receipt = apply_source_corrections(
            gold, catalog, raw, source_corrections, sources
        )
    before = snapshot(runtime_dsn("reader"), sources=sources)
    dsn = (
        make_url(runtime_dsn("reader"))
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )
    with psycopg.connect(dsn, connect_timeout=10, row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        live = LiveSources(conn, catalog)
        live.load()
        live.load_original_contexts(sources)
        cases = []
        records = []
        for case in gold.cases:
            bound, record = bind_case(case, live, before["corpus_sha256"])
            cases.append(bound)
            records.append(record)
    after = snapshot(runtime_dsn("reader"), sources=sources)
    if after["corpus_sha256"] != before["corpus_sha256"]:
        raise ValueError("live_corpus_changed_during_binding")
    bound_gold = GoldManifest.model_validate(
        {**gold.model_dump(mode="json"), "cases": [c.model_dump(mode="json") for c in cases]}
    )
    write_new(output / "gold.json", bound_gold.model_dump(mode="json"))
    write_new(
        output / "gold.access.json",
        AccessManifest(
            schema_version="p3-gold-access-v1",
            artifact_sha256=content_sha256((output / "gold.json").read_bytes()),
            visibility="public_train_dev",
            prepared_by="engineer",
        ).model_dump(mode="json"),
    )
    write_new(output / "sources.json", catalog.model_dump(mode="json"))
    write_new(output / "corpus.json", after)
    write_new(output / "case-bindings.json", records)
    write_new(output / "unit-bindings.json", {"matched": live.units, "missing": live.missing})
    result = {
        "status": "public_binding_complete"
        if all(r["bound"] for r in records)
        else "public_binding_incomplete",
        "questions": len(records),
        "questions_bound": sum(r["bound"] for r in records),
        "original_units": len(catalog.units),
        "live_units_matched": len(live.units),
        "original_context_units": sum(
            u.get("mapping_kind") == "original_pdf_context_for_live_table"
            for u in live.units.values()
        ),
        "original_html_context_units": sum(
            u.get("mapping_kind") == "original_html_context_for_live_block"
            for u in live.units.values()
        ),
        "live_block_quote_transformed": sum(
            u.get("mapping_kind") == "live_block" and not u["live_quote_exact"]
            for u in live.units.values()
        ),
        "errors": {r["gold_id"]: r["errors"] for r in records if not r["bound"]},
        "corpus_sha256": after["corpus_sha256"],
        "document_plan_sha256": plan.fingerprint,
        "approved_gold_sha256": content_sha256(raw),
        "bound_gold_sha256": content_sha256((output / "gold.json").read_bytes()),
        "source_corrections": correction_receipt,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "binding.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-corrections", type=Path)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = bind(args.output, source_corrections=args.source_corrections)
    except Exception as exc:  # noqa: BLE001 — 数据库异常不可输出可能携带凭证的原始信息。
        print(
            json.dumps(
                {
                    "status": "public_binding_failed",
                    "error_type": type(exc).__name__,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["questions_bound"] == 160 else 2


if __name__ == "__main__":
    raise SystemExit(main())
