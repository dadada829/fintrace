"""统一 P2 评测：冻结输入 → 生产解析/真库提交/查询 → 固定分母与硬门。"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import importlib.metadata
import json
import platform
import re
import shlex
import shutil
import subprocess
import sys
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import Select, String, func, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact, FactGap, MetricDict, XbrlFact
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.a_share import normalize_sina_report
from app.facts.models import (
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.facts.pipeline import run_facts_pipeline
from app.facts.query import query_facts
from app.facts.validation import OfficialObservation, validate_candidate
from app.facts.xbrl import parse_companyfacts
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p2_consumption import Claim, ConsumptionRegistry, freshness_reasons, sha
from scripts.p2_gold_contract import (
    Approval,
    GoldDocument,
    GoldFact,
    GoldManifest,
    at_least,
    load_manifest,
    metrics,
    timestamp,
)

IDENTITY = (
    "metric_code",
    "scope",
    "period_type",
    "period_start",
    "period_end",
    "unit",
    "scale",
    "currency",
)
MODELS = (
    Document,
    Page,
    Block,
    Table,
    TableCell,
    Chunk,
    Entity,
    Fact,
    FactGap,
    MetricDict,
    XbrlFact,
)
REQUIRED_GATES = ("PDF真实人工网格两通道", "严格真库：来源/版本链/并发/冲突账目")


@dataclass(frozen=True)
class PDFWord:
    bbox: tuple[float, float, float, float]
    text: str


@dataclass(frozen=True)
class PDFSourceProof:
    """从冻结 PDF 字节独立读取原页文字；不采用生产表格或 gold 值生成坐标。"""

    document_id: str
    document_sha256: str
    words_by_page: dict[int, tuple[PDFWord, ...]]

    @classmethod
    def from_pdf(
        cls, data: bytes, *, document_id: str, expected_sha256: str, pages: set[int]
    ) -> PDFSourceProof:
        import pymupdf

        digest = hashlib.sha256(data).hexdigest()
        if digest != expected_sha256:
            raise ValueError("独立 PDF 来源核验的原文 hash 不匹配")
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            words = {
                page: tuple(
                    PDFWord(tuple(word[:4]), word[4]) for word in pdf[page - 1].get_text("words")
                )
                for page in sorted(pages)
            }
        return cls(document_id, digest, words)


def _numeric_word_in_box(
    words: tuple[PDFWord, ...], box: list | tuple | None
) -> tuple[int, PDFWord] | None:
    if box is None or len(box) != 4:
        return None
    bounds = tuple(Decimal(str(value)) for value in box)
    if not all(value.is_finite() for value in bounds):
        return None
    x0, y0, x1, y1 = bounds
    if x0 >= x1 or y0 >= y1:
        return None
    hits = []
    for index, word in enumerate(words):
        x, y = (
            (Decimal(str(word.bbox[0])) + Decimal(str(word.bbox[2]))) / 2,
            (Decimal(str(word.bbox[1])) + Decimal(str(word.bbox[3]))) / 2,
        )
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        number = parse_number(word.text)
        if number is not None and number.is_finite():
            hits.append((index, word))
    return hits[0] if len(hits) == 1 else None


def pdf_source_equivalence(
    source: dict, gold: GoldFact, proof: PDFSourceProof | None
) -> dict | None:
    """两套表格坐标必须各自唯一落到同一个原页数值单词；同金额/矩形相交不足为证。"""
    if (
        proof is None
        or proof.document_id != gold.document_id
        or source.get("document_sha256") != proof.document_sha256
    ):
        return None
    page = source.get("page")
    if not isinstance(page, int):
        return None
    words = proof.words_by_page.get(page, ())
    actual_word = _numeric_word_in_box(words, source.get("bbox"))
    if actual_word is None:
        return None
    for frozen in gold.sources:
        if frozen.page != page:
            continue
        gold_word = _numeric_word_in_box(words, frozen.bbox)
        if (
            gold_word is not None
            and actual_word[0] == gold_word[0]
            and gold.value is not None
            and parse_number(gold_word[1].text) == Decimal(gold.value)
        ):
            return {
                "method": "same_unique_original_pdf_word",
                "document_sha256": proof.document_sha256,
                "page": page,
                "word_index": actual_word[0],
                "word_text": actual_word[1].text,
                "word_bbox": actual_word[1].bbox,
                "gold_source": frozen.model_dump(),
            }
    return None


def evaluator_hash() -> str:
    paths = sorted([*(ROOT / "scripts").glob("*.py"), *(ROOT / "backend/tests").glob("*.py")])
    digest = hashlib.sha256()
    for path in paths:
        digest.update(
            path.relative_to(ROOT).as_posix().encode() + b"\0" + path.read_bytes() + b"\0"
        )
    return digest.hexdigest()


def as_candidate(fact: dict, *, ordinal: int = 0, row: int = 0, col: int = 0) -> FactCandidate:
    from datetime import date

    return FactCandidate(
        metric_code=fact["metric_code"],
        value=Decimal(fact["value"]),
        source_table_ordinal=ordinal,
        source_cell=(row, col),
        period_type=PeriodType(fact["period_type"]),
        period_start=date.fromisoformat(fact["period_start"]) if fact["period_start"] else None,
        period_end=date.fromisoformat(fact["period_end"]),
        scope=Scope(fact["scope"]),
        unit=fact["unit"],
        scale=fact["scale"],
        currency=fact["currency"],
        period_precision=PeriodPrecision.EXACT,
        unit_source=UnitSource.TABLE,
    )


def score_case(
    gold: GoldFact, actual: list[dict], *, pdf_proof: PDFSourceProof | None = None
) -> dict:
    base: dict[str, Any] = {
        "case_id": gold.case_id,
        "document_id": gold.document_id,
        "metric_code": gold.metric_code,
        "expected": gold.value,
        "actual": None,
        "serious_errors": [],
        "reason": None,
    }
    if gold.availability == "source_unavailable":
        return {**base, "status": "unscored", "reason": gold.unavailable_reason}
    if gold.value is None:
        raise ValueError("可评分 gold 缺少冻结真值")
    broad = [
        f
        for f in actual
        if f["metric_code"] == gold.metric_code and f["period_end"] == gold.period_end
    ]
    expected = gold.model_dump()
    same = [f for f in broad if all(f[k] == expected[k] for k in IDENTITY)]
    if not same:
        # 错绑判定必须扫描**全部**返回事实：原格被绑到任何其他身份都是严重错口径。
        # 只扫 broad 会漏掉 period_end 本身错绑的事实——它不在 broad 里，
        # 却正是"gold 原格存在、但回答了错误期间"的形态（2026-10-03 双向回归要求）。
        misbound = [
            f
            for f in actual
            if (source := f.get("source")) is not None
            and source_matches_gold(source, gold, pdf_proof=pdf_proof)
        ]
        if misbound:
            return {
                **base,
                "status": "mismatch",
                "reason": "返回事实的完整口径不匹配",
                "serious_errors": ["caliber_mismatch"],
                "actual": misbound[0]["value"],
            }
        return {
            **base,
            "status": "no_data",
            "reason": "生产查询未返回相同指标/期间事实",
        }
    if len(same) != 1:
        return {
            **base,
            "status": "mismatch",
            "reason": "存在多个当前有效完整身份",
            "serious_errors": ["duplicate_active_identity"],
        }
    fact = same[0]
    base["actual"] = fact["value"]
    if not Decimal(fact["value"]).is_finite():
        return {**base, "status": "mismatch", "serious_errors": ["nonfinite"]}
    if Decimal(fact["value"]) != Decimal(gold.value):
        a, b = abs(Decimal(fact["value"])), abs(Decimal(gold.value))
        severe = ["value_magnitude_1000"] if min(a, b) > 0 and max(a, b) / min(a, b) >= 1000 else []
        return {
            **base,
            "status": "mismatch",
            "reason": "原格数值与 gold 不同",
            "serious_errors": severe,
        }
    source = fact["source"]
    exact = source_matches_gold(source, gold)
    equivalence = None if exact else pdf_source_equivalence(source, gold, pdf_proof)
    located = exact or equivalence is not None
    if fact["source_errors"] or not located:
        return {
            **base,
            "status": "mismatch",
            "reason": "来源绑定/原格几何与 gold 不同",
            "serious_errors": fact["source_errors"] or ["gold_source_mismatch"],
        }
    row = {**base, "status": "match", "fact_id": fact["fact_id"], "source": source}
    if equivalence is not None:
        row["source_equivalence"] = equivalence
    return row


def source_matches_gold(
    source: dict, gold: GoldFact, *, pdf_proof: PDFSourceProof | None = None
) -> bool:
    """全身份查询的其他合法口径不代表回答了 gold；原格错绑仍是严重错误。

    金标准的来源坐标有两套并行合法的约定：逻辑格（续表合并后的当前位置——v3 金标准
    930/930 独立原格回读用的就是它）与原格（续表持久化映射回物理页的位置——已消费
    AAPL 续表回归用的就是它）。同一条物理格在两套约定下坐标不同，evaluator 曾只认
    原格，把 100 条"值与格都对"的旧确认事实误判成严重错口径（2026-10-03 首次正式
    验收）。这里任一约定命中即认定同一物理格；page 与 bbox 仍逐位核对——绑到别的
    物理格在两套坐标下都不命中，错绑防线不因兼容而放松。
    """
    original = source.get("original_coordinates")
    views = [source] if original is None else [source, {**source, **original}]
    exact = any(
        (
            view["table_ordinal"],
            view["row"],
            view["col"],
            source["page"],
        )
        == (s.table_ordinal, s.row, s.col, s.page)
        and (
            s.bbox is None
            or (
                source["bbox"] is not None
                and all(
                    abs(Decimal(str(a)) - Decimal(str(b))) <= Decimal("0.01")
                    for a, b in zip(source["bbox"], s.bbox, strict=True)
                )
            )
        )
        for view in views
        for s in gold.sources
    )
    return exact or pdf_source_equivalence(source, gold, pdf_proof) is not None


async def counts(session: AsyncSession) -> dict[str, int]:
    return {
        model.__tablename__: int(await session.scalar(select(func.count()).select_from(model)) or 0)
        for model in MODELS
    }


def source_query(document_id: uuid.UUID, cell_ids: Sequence[uuid.UUID]) -> Select[Any]:
    # 整 Table 包含跨页大 JSON；只能投影事实引用格的必要元数据。
    return (
        select(
            TableCell,
            Table.ordinal,
            Table.extractor,
            Chunk.chunk_id,
            Chunk.doc_id,
            Chunk.row_idx,
            Table.source_pages["rows"][sql_cast(TableCell.row_idx, String)]["origin"].label(
                "source_origin"
            ),
        )
        .join(Table, Table.table_id == TableCell.table_id)
        .outerjoin(
            Chunk,
            (Chunk.table_id == Table.table_id)
            & (Chunk.row_idx == TableCell.row_idx)
            & (Chunk.chunk_type == "row"),
        )
        .where(
            Table.doc_id == document_id,
            TableCell.cell_id.in_(cell_ids),
        )
    )


async def read_actual(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    document_id: uuid.UUID,
    document_hash: str,
) -> list[dict]:
    views = await query_facts(session, entity_id=entity_id)
    if not views:
        return []
    rows = (
        await session.execute(
            source_query(
                document_id,
                [v.source.cell_id for v in views if v.source.cell_id is not None],
            )
        )
    ).all()
    cells = {
        cell.cell_id: (cell, ordinal, extractor, chunk_id, chunk_doc, chunk_row, origin)
        for cell, ordinal, extractor, chunk_id, chunk_doc, chunk_row, origin in rows
    }
    result = []
    for view in views:
        errors = []
        resolved = cells.get(view.source.cell_id)
        source = {
            "table_ordinal": view.source.table_ordinal,
            "row": view.source.row,
            "col": view.source.col,
            "cell_id": str(view.source.cell_id),
            "chunk_id": str(view.source.chunk_id),
            "document_sha256": document_hash,
            "page": None,
            "bbox": None,
        }
        if view.entity_id != entity_id:
            errors.append("cross_entity")
        if not view.value.is_finite():
            errors.append("nonfinite")
        if resolved is None:
            errors.append("unresolved_source_cell")
        else:
            cell, ordinal, extractor, chunk_id, chunk_doc, chunk_row, origin = resolved
            value = parse_number(cell.norm_text if cell.norm_text is not None else cell.raw_text)
            if value != view.value or cell.value_num != view.value:
                errors.append("source_value_mismatch")
            if (ordinal, cell.row_idx, cell.col_idx) != (
                view.source.table_ordinal,
                view.source.row,
                view.source.col,
            ):
                errors.append("source_coordinate_mismatch")
            if chunk_id is None or (chunk_id, chunk_doc, chunk_row) != (
                view.source.chunk_id,
                document_id,
                view.source.row,
            ):
                errors.append("unresolved_source_chunk")
            source.update(page=cell.page_no, bbox=cell.bbox)
            if origin is not None:
                columns = origin.get("columns", {}) if isinstance(origin, dict) else {}
                original = {
                    "table_ordinal": origin.get("table_ordinal")
                    if isinstance(origin, dict)
                    else None,
                    "row": origin.get("row") if isinstance(origin, dict) else None,
                    "col": columns.get(str(cell.col_idx)) if isinstance(columns, dict) else None,
                }
                if all(type(v) is int and v >= 0 for v in original.values()):
                    source["original_coordinates"] = original
                else:
                    errors.append("invalid_source_origin")
            if extractor.value.startswith("pdf") and (cell.page_no is None or cell.bbox is None):
                errors.append("missing_pdf_geometry")
        result.append(
            {
                "fact_id": str(view.fact_id),
                "metric_code": view.metric_code,
                "scope": view.scope,
                "period_type": view.period_type,
                "period_start": view.period_start.isoformat() if view.period_start else None,
                "period_end": view.period_end.isoformat(),
                "unit": view.unit,
                "scale": view.scale,
                "currency": view.currency,
                "value": str(view.value),
                "source": source,
                "source_errors": errors,
            }
        )
    return result


def load_references(
    doc: GoldDocument,
) -> tuple[list[OfficialObservation], list[OfficialObservation], list[str]]:
    all_refs: list[OfficialObservation] = []
    official: list[OfficialObservation] = []
    diagnostics: list[str] = []
    for ref in doc.references:
        payload = json.loads(ref.read(ROOT), parse_float=Decimal)
        if ref.kind == "sec_companyfacts":
            if str(int(payload["cik"])) != doc.entity_key:
                raise ValueError("官方缓存主体与 manifest 不一致")
            observations = parse_companyfacts(payload, accession=ref.accession)
            official.extend(observations)
        else:
            if ref.statement is None:
                raise ValueError("辅助来源缓存缺少冻结报表类型")
            observations, missing = normalize_sina_report(
                payload, ticker=doc.entity_key, statement=ref.statement
            )
            diagnostics.extend(missing)
        all_refs.extend(observations)
    return all_refs, official, diagnostics


def official_eligible(gold: GoldFact, observations: list, entity_key: str) -> bool:
    # 分母只按冻结参考中的同口径存在性决定，异值/抽取缺失不能缩小它。
    return any(
        obs.entity_key == entity_key
        and obs.metric_code == gold.metric_code
        and obs.currency == gold.currency
        and obs.scope.value == gold.scope
        and obs.period_type.value == gold.period_type
        and obs.period_end.isoformat() == gold.period_end
        and (obs.period_start.isoformat() if obs.period_start else None) == gold.period_start
        for obs in observations
    )


async def evaluate(manifest: GoldManifest, result: dict) -> dict:
    registry = ConsumptionRegistry()
    if "consumption" not in result:
        if manifest.purpose == "core":
            raise ValueError("核心评测须从统一入口先登记消费，禁止无记录解析")
        # 开发探针同样登记消费；改成 pilot 不能把新报告偷偷消费后再当保留集。
        result["consumption"] = registry.begin(
            manifest,
            mode="regression",
            manifest_sha256=sha(manifest.model_dump()),
            production_sha256=fingerprint(),
            evaluator_sha256=evaluator_hash(),
            approval_sha256=None,
        ).model_dump()
    registry.verify(
        Claim.model_validate(result["consumption"]), manifest, fingerprint(), evaluator_hash()
    )
    init_engine(EnvSettings().database_url)
    cases, documents, all_actual, serious, official_rows = (
        result.setdefault(key, [])
        for key in (
            "cases",
            "documents",
            "actual_facts",
            "serious_errors",
            "official_comparisons",
        )
    )
    eligible_cases = result.setdefault("official_eligible_cases", [])
    try:
        async with get_session_factory()() as session:
            before = await counts(session)
            result["rollback_counts"] = {"before": before}
            try:
                for doc in manifest.documents:
                    data = doc.artifact.read(ROOT)
                    pdf_proof = (
                        PDFSourceProof.from_pdf(
                            data,
                            document_id=doc.document_id,
                            expected_sha256=doc.artifact.sha256,
                            pages={
                                source.page
                                for fact in manifest.facts
                                if fact.document_id == doc.document_id
                                for source in fact.sources
                                if source.page is not None
                            },
                        )
                        if doc.source_kind == "native_pdf"
                        else None
                    )
                    parsed = parse_document(
                        data, filename=Path(doc.artifact.path).name, ocr_enabled=True
                    )
                    if parsed.source_kind.value != doc.source_kind:
                        raise ValueError("生产来源类型与 gold 文档不一致")
                    stored = await store_document(
                        session,
                        data=data,
                        result=parsed,
                        filename=Path(doc.artifact.path).name,
                    )
                    entity = Entity(name="p2-eval-" + uuid.uuid4().hex, market=doc.market)
                    session.add(entity)
                    await session.flush()
                    refs, official, diagnostics = load_references(doc)
                    eligible_cases.extend(
                        g.case_id
                        for g in manifest.facts
                        if g.document_id == doc.document_id
                        and g.availability == "available"
                        and official_eligible(g, official, doc.entity_key)
                    )
                    report = await run_facts_pipeline(
                        session,
                        entity_id=entity.entity_id,
                        document_id=stored.doc_id,
                        parsed=parsed,
                        entity_key=doc.entity_key,
                        observations=refs,
                    )
                    await session.flush()
                    gap_count = int(
                        await session.scalar(
                            select(func.count())
                            .select_from(FactGap)
                            .where(
                                FactGap.entity_id == entity.entity_id,
                                FactGap.document_id == stored.doc_id,
                            )
                        )
                        or 0
                    )
                    accounted = report.commit.gaps + report.extraction_gaps_written
                    if gap_count != accounted:
                        serious.append(
                            f"{doc.document_id}: gap_accounting {accounted}!={gap_count}"
                        )
                    actual = await read_actual(
                        session,
                        entity_id=entity.entity_id,
                        document_id=stored.doc_id,
                        document_hash=doc.artifact.sha256,
                    )
                    for fact in actual:
                        serious.extend(
                            f"{doc.document_id}/{fact['fact_id']}: {reason}"
                            for reason in fact["source_errors"]
                        )
                    identities = [tuple(f[k] for k in IDENTITY) for f in actual]
                    if len(set(identities)) != len(identities):
                        serious.append(doc.document_id + ": duplicate_active_identity")
                    for gold in (g for g in manifest.facts if g.document_id == doc.document_id):
                        row = score_case(gold, actual, pdf_proof=pdf_proof)
                        row.update(market=doc.market, split=doc.split)
                        serious.extend(
                            f"{gold.case_id}: {reason}" for reason in row["serious_errors"]
                        )
                        cases.append(row)
                        if gold.availability == "available" and official_eligible(
                            gold, official, doc.entity_key
                        ):
                            chosen = [
                                f
                                for f in actual
                                if all(f[k] == gold.model_dump()[k] for k in IDENTITY)
                            ]
                            validation = (
                                validate_candidate(
                                    as_candidate(chosen[0]),
                                    official,
                                    entity_key=doc.entity_key,
                                )
                                if len(chosen) == 1
                                else None
                            )
                            official_rows.append(
                                {
                                    "case_id": gold.case_id,
                                    "agreement": validation.agreement.value
                                    if validation
                                    else "no_data",
                                    "classification": "match"
                                    if validation and validation.agreement.value == "match"
                                    else "rounding"
                                    if validation and validation.agreement.value == "rounding_diff"
                                    else "source_conflict"
                                    if row["status"] == "match"
                                    else "extraction",
                                    "comparison": asdict(validation) if validation else None,
                                }
                            )
                    intermediate = await counts(session)
                    replay = await run_facts_pipeline(
                        session,
                        entity_id=entity.entity_id,
                        document_id=stored.doc_id,
                        parsed=parsed,
                        entity_key=doc.entity_key,
                        observations=refs,
                    )
                    await session.flush()
                    after_replay = await counts(session)
                    delta = {k: after_replay[k] - intermediate[k] for k in intermediate}
                    if any(delta.values()) or replay.commit.written or replay.commit.superseded:
                        serious.append(doc.document_id + ": replay_created_rows")
                    documents.append(
                        {
                            "document_id": doc.document_id,
                            "sha256": doc.artifact.sha256,
                            "pages": len(parsed.pages),
                            "tables": len(parsed.tables),
                            "active_facts": len(actual),
                            "commit": asdict(report.commit),
                            "extraction_gaps_written": report.extraction_gaps_written,
                            "gap_rows": gap_count,
                            "accounted_gap_rows": accounted,
                            "replay_delta": delta,
                            "replay": asdict(replay.commit),
                            "warnings": [
                                *parsed.warnings,
                                *report.warnings,
                                *diagnostics,
                            ],
                        }
                    )
                    all_actual.extend({**f, "document_id": doc.document_id} for f in actual)
                    print(
                        json.dumps(documents[-1], default=str, ensure_ascii=False),
                        flush=True,
                    )
            finally:
                await session.rollback()
                after = await counts(session)
                result["rollback_counts"]["after"] = after
                if after != before:
                    serious.append("rollback_persisted_counts_changed")
            return result
    finally:
        await dispose_engine()


def gate(name: str, command: list[str]) -> dict:
    print(f"运行硬门：{name}", flush=True)
    try:
        result = subprocess.run(
            command,
            cwd=ROOT / "backend",
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "name": name,
            "exit_code": 1,
            "stdout": str(exc.stdout),
            "stderr": "硬门超时",
        }
    return {
        "name": name,
        "exit_code": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def summarize(manifest: GoldManifest, result: dict, readiness: list[str]) -> dict:
    readiness = list(readiness)
    if manifest.purpose == "core":
        if "consumption" not in result:
            raise ValueError("缺少持久消费证明，不能宣称核心验收通过")
        claim = Claim.model_validate(result["consumption"])
        ConsumptionRegistry().verify(claim, manifest, fingerprint(), evaluator_hash())
        if claim.mode != "acceptance":
            readiness.append("已消费样本回归运行不能关闭 P2")
        else:
            readiness += freshness_reasons(
                {
                    "fresh": claim.fresh_holdout_ids,
                    "consumed": sorted(set(claim.holdout_ids) - set(claim.fresh_holdout_ids)),
                },
                len(manifest.documents),
            )
    expected = {g.case_id: g for g in manifest.facts}
    cases = result["cases"]
    if len(cases) != len(expected) or {r["case_id"] for r in cases} != set(expected):
        raise ValueError("评测结果遗漏/重复/增加 case，固定分母不完整")
    docs = {d.document_id: d for d in manifest.documents}
    for row in cases:
        gold = expected[row["case_id"]]
        doc = docs[gold.document_id]
        if (
            (row["status"] == "unscored") != (gold.availability == "source_unavailable")
            or row["document_id"] != doc.document_id
            or row["market"] != doc.market
            or row["split"] != doc.split
        ):
            raise ValueError("结果切片或 unscored 与冻结 manifest 不一致")
    aggregate = metrics([r["status"] for r in result["cases"]])
    slices = {
        dimension: {
            key: metrics([r["status"] for r in result["cases"] if r[dimension] == key])
            for key in sorted({r[dimension] for r in result["cases"]})
        }
        for dimension in ("document_id", "market", "split")
    }
    checks = {
        "returned_precision": at_least(aggregate["returned_precision"], "0.99"),
        "coverage": at_least(aggregate["coverage"], "0.96"),
        "end_to_end_exact": at_least(aggregate["end_to_end_exact"], "0.95"),
        "market_slices": all(
            market in slices["market"]
            and at_least(slices["market"][market]["end_to_end_exact"], "0.93")
            for market in ("SEC", "A_SHARE")
        ),
        "serious_errors_zero": not result["serious_errors"],
        "runtime_gates": len(result["gates"]) == len(REQUIRED_GATES)
        and {g["name"] for g in result["gates"]} == set(REQUIRED_GATES)
        and all(
            g["exit_code"] == 0
            and not re.search(r"\b[1-9]\d* skipped\b", g["stdout"] + g["stderr"])
            for g in result["gates"]
        ),
    }
    official = result["official_comparisons"]
    eligible = result["official_eligible_cases"]
    if (
        len(official) != len(eligible)
        or len(set(eligible)) != len(eligible)
        or {r["case_id"] for r in official} != set(eligible)
    ):
        raise ValueError("官方比对结果遗漏/重复，冻结官方分母不完整")
    official_pair = [sum(r["agreement"] == "match" for r in official), len(official)]
    if len(official) < 100:
        readiness.append("官方双来源可比较事实不足100条（辅助来源不计入）")
    elif not at_least(official_pair, "0.99"):
        checks["official_tolerance"] = False
    status = "failed" if not all(checks.values()) else "incomplete" if readiness else "passed"
    return {
        "schema_version": "p2-evaluation-v1",
        "dataset_id": manifest.dataset_id,
        "status": status,
        "metrics": aggregate,
        "slices": slices,
        "checks": checks,
        "official_within_tolerance": official_pair,
        "readiness": readiness,
        "serious_errors": result["serious_errors"],
    }


def write_outputs(out: Path, summary: dict, result: dict) -> None:
    for name, value in (("summary", summary), ("details", result)):
        (out / f"{name}.json").write_text(
            json.dumps(value, default=str, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    with (out / "cases.csv").open("w", encoding="utf-8", newline="") as stream:
        fields = (
            "case_id",
            "document_id",
            "market",
            "split",
            "metric_code",
            "status",
            "expected",
            "actual",
            "reason",
        )
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result.get("cases", []))
    environment = summary["environment"]
    body = [
        "# P2 统一评测结果",
        "",
        f"状态：**{summary['status']}**。开始时间：{environment['started_at']}。",
        f"代码版本：`{environment['git_head']}`；manifest：`{environment['manifest_sha256']}`。",
        "",
    ]
    for name in ("production_sha256", "evaluator_sha256"):
        if environment.get(name):
            body.append(f"{name}：`{environment[name]}`。")
    if environment.get("consumption"):
        consumption = environment["consumption"]
        body.append(
            f"运行用途：{environment['options']['mode']}；实际未见保留报告："
            f"{len(consumption['fresh'])}/{summary.get('documents', consumption['total'])}。"
        )
    aggregate = summary.get("metrics")
    if aggregate:
        body += [
            "",
            "计数：" + "，".join(f"{k}={v}" for k, v in aggregate["counts"].items()) + "。",
        ]
        for key, label in (
            ("returned_precision", "返回精确率"),
            ("coverage", "覆盖率"),
            ("end_to_end_exact", "全分母 exact"),
        ):
            numerator, denominator = aggregate[key]
            body.append(f"{label}：{numerator}/{denominator}。")
        for market, values in summary.get("slices", {}).get("market", {}).items():
            numerator, denominator = values["end_to_end_exact"]
            body.append(f"{market} exact：{numerator}/{denominator}。")
    if "official_within_tolerance" in summary:
        numerator, denominator = summary["official_within_tolerance"]
        body.append(f"官方比对：{numerator}/{denominator}。")
    if "serious_errors" in summary:
        body.append(f"严重错误：{len(summary['serious_errors'])}。")
    failed = [name for name, passed in summary.get("checks", {}).items() if not passed]
    if failed:
        body.append("未通过的门：" + "、".join(failed) + "。")
    if summary.get("reason"):
        body.append("失败原因：" + summary["reason"])
    if summary.get("readiness"):
        body.append("尚未满足：" + "；".join(summary["readiness"]) + "。")
    gates = result.get("gates", [])
    if gates:
        passed = sum(g["exit_code"] == 0 for g in gates)
        skipped = sum(
            int(match)
            for g in gates
            for match in re.findall(r"\b(\d+) skipped\b", g["stdout"] + g["stderr"])
        )
        body.append(f"运行硬门：成功退出 {passed}/{len(gates)}；跳过测试 {skipped}。")
    body += [
        "",
        "完整数值与分组：[summary.json](summary.json)；"
        "逐事实结果：[cases.csv](cases.csv)；"
        "来源审计、重放、回滚和硬门原始输出：[details.json](details.json)。",
        "此文仅保留最终结果；完整核心、真实审批和全部硬门同时通过才能关闭 P2。",
    ]
    (out / "report.md").write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "backend/tests/fixtures/p2/p2-pilot-v1.json",
    )
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument(
        "--mode",
        choices=("acceptance", "regression"),
        default="acceptance",
        help="acceptance 要求未见保留报告；regression 只作固定集回归，不能关闭 P2",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="只验格式/hash；不能宣称业务通过，退出2",
    )
    args = parser.parse_args()
    started = datetime.now(UTC).isoformat()
    out = args.out_dir or ROOT / "backend/var/p2-eval" / (
        datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]
    )
    out.mkdir(parents=True, exist_ok=False)
    environment: dict[str, Any] = {
        "started_at": started,
        "command": shlex.join([sys.executable, *sys.argv]),
        "git_head": subprocess.check_output(
            [shutil.which("git") or "git", "rev-parse", "HEAD"], cwd=ROOT
        )
        .decode()
        .strip(),
        "production_sha256": fingerprint(),
        "evaluator_sha256": evaluator_hash(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
        "options": {"check_only": args.check_only, "llm_enabled": False, "mode": args.mode},
        "manifest_sha256": None,
        "approval_sha256": None,
    }
    result: dict[str, Any] = {"cases": [], "gates": []}
    try:
        manifest, digest = load_manifest(args.manifest)
        if timestamp(manifest.frozen_at) > timestamp(started):
            raise ValueError("金标准冻结时间晚于本次运行")
        environment["manifest_sha256"] = digest
        manifest.verify_artifacts(ROOT)
        approved = False
        if args.approval:
            approval_bytes = args.approval.read_bytes()
            Approval.model_validate_json(approval_bytes).verify(
                digest, frozen_at=manifest.frozen_at, started_at=started
            )
            environment["approval_sha256"] = hashlib.sha256(approval_bytes).hexdigest()
            approved = True
        readiness = manifest.readiness(approved=approved)
        registry = ConsumptionRegistry()
        state = registry.inspect(manifest)
        environment["consumption"] = {**state, "total": len(manifest.documents)}
        if manifest.purpose == "core":
            readiness += freshness_reasons(state, len(manifest.documents))
        if args.mode == "regression":
            readiness.append("已消费样本回归运行不能关闭 P2")
        if args.check_only:
            summary = {
                "status": "validated_only",
                "readiness": readiness,
                "documents": len(manifest.documents),
                "facts": len(manifest.facts),
            }
        else:
            claim = registry.begin(
                manifest,
                mode=args.mode,
                manifest_sha256=digest,
                production_sha256=environment["production_sha256"],
                evaluator_sha256=environment["evaluator_sha256"],
                approval_sha256=environment["approval_sha256"],
            )
            result["consumption"] = claim.model_dump()
            environment["consumption"] = {
                "declared": len(claim.holdout_ids),
                "fresh": claim.fresh_holdout_ids,
                "consumed": sorted(set(claim.holdout_ids) - set(claim.fresh_holdout_ids)),
                "total": len(manifest.documents),
                "run_id": claim.run_id,
            }
            result = asyncio.run(evaluate(manifest, result))
            result["gates"] = [
                gate(
                    REQUIRED_GATES[0],
                    [sys.executable, str(ROOT / "scripts/p2_pdf_acceptance_probe.py")],
                ),
                gate(
                    REQUIRED_GATES[1],
                    [
                        sys.executable,
                        str(ROOT / "scripts/run_integration.py"),
                        "--require",
                        "--",
                        "-k",
                        "facts",
                    ],
                ),
            ]
            manifest.verify_artifacts(ROOT)
            if (
                load_manifest(args.manifest)[1] != digest
                or fingerprint() != environment["production_sha256"]
                or evaluator_hash() != environment["evaluator_sha256"]
            ):
                raise ValueError("运行期间代码/评测契约/manifest 改变，拒绝混合候选")
            if (
                args.approval
                and hashlib.sha256(args.approval.read_bytes()).hexdigest()
                != environment["approval_sha256"]
            ):
                raise ValueError("运行期间人工审批改变")
            summary = summarize(manifest, result, readiness)
    except Exception as exc:  # noqa: BLE001 -- CLI 边界保留失败类型，数据库/配置异常不回显敏感连接信息
        summary = {
            "status": "failed",
            "error_type": type(exc).__name__,
            "reason": str(exc)
            if type(exc) is ValueError
            else "运行失败；检查输入/依赖，不能记为跳过通过",
        }
    summary["environment"] = environment
    write_outputs(out, summary, result)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k != "environment"},
            default=str,
            ensure_ascii=False,
        ),
        flush=True,
    )
    print("实测记录：" + str((out / "report.md").resolve()), flush=True)
    return (
        0
        if summary["status"] == "passed"
        else 2
        if summary["status"] in {"incomplete", "validated_only"}
        else 1
    )


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
