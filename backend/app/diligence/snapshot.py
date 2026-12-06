"""从冻结只读环境取得自包含事实快照；不触发摄取、检索或模型。"""

from __future__ import annotations

import asyncio
import hashlib
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence.contracts import (
    AnalysisScope,
    DecimalPolicy,
    FactsSnapshot,
    GapReason,
    InputGap,
    NoteNormalizationProof,
    SnapshotArtifact,
    SnapshotFact,
    SourceEnvironment,
    SubjectNameSnapshot,
)
from app.diligence.note_values import ProofVersion
from app.diligence.protocol import ComputationGuard, ResourcePolicy
from app.facts.issuer import source_registrant_name
from app.ingest.models import Extractor, SourceKind, TableData
from app.ingest.normalize import parse_number
from app.rag.facts_scope import build_scoped_fact_query
from app.runs.isolation import EnvironmentBinding, verify_environment


@dataclass(frozen=True)
class SnapshotRead:
    artifact: SnapshotArtifact
    originals: tuple[tuple[str, bytes], ...]
    candidate_count: int


def qualify_fact(
    fact: Fact,
    cell: TableCell,
    table: Table,
    chunk: Chunk | None,
    file_hash: str,
    *,
    note_table: TableData | None = None,
    proof_version: ProofVersion = "p5-b3-note-value-v1",
) -> SnapshotFact:
    """源格/行片/事实三者必须同属一表一行；保留真实格文本。"""
    if (
        fact.source_cell_id != cell.cell_id
        or cell.table_id != table.table_id
        or fact.source_table_ordinal != table.ordinal
        or (fact.source_row, fact.source_col) != (cell.row_idx, cell.col_idx)
        or chunk is None
        or fact.source_chunk_id != chunk.chunk_id
        or chunk.doc_id != table.doc_id
        or chunk.table_id != table.table_id
        or chunk.row_idx != cell.row_idx
        or str(chunk.chunk_type) != "row"
    ):
        raise ValueError("事实/源格/行片坐标不一致")
    # 与 P2 extractor 的每股收益例外一致；整表 million 不能覆盖 per_share/1。
    per_share = fact.metric_code in {"basic_eps", "diluted_eps"}
    if any(
        expected is not None and actual != expected
        for actual, expected in (
            (fact.unit, "per_share" if per_share else table.unit),
            (fact.scale, 1 if per_share else table.scale),
            (fact.currency, table.currency),
        )
    ):
        raise ValueError("事实单位、量级或币种与源表声明不一致")
    proof = None
    text_source = table.extractor is Extractor.HTML_TEXT
    locator = None
    if text_source:
        if note_table is None:
            raise ValueError("定位文本缺少持久原文来源")
        from app.facts.note_fees_esef_text import text_source_anchor

        locator = text_source_anchor(note_table, cell.row_idx, cell.col_idx)
    source_value = cell.value_num
    if not isinstance(cell.raw_text, str):
        raise ValueError("源格缺少原始文本")
    if (
        note_table is not None
        and fact.source_authority == "note"
        and (
            text_source
            or fact.value_num != cell.value_num
            or parse_number(cell.raw_text) != cell.value_num
        )
    ):
        from app.diligence.note_values import freeze_note_value
        from app.facts.note_cashflows import CASH_FLOW_METRICS
        from app.facts.note_fees import FEE_EXPENSE_METRIC

        if text_source:
            proof_version = "p5-b52-esef-text-fee-v1"
        elif fact.metric_code in CASH_FLOW_METRICS:
            proof_version = "p5-b4-note-zero-v1"
            if source_value is None:
                source_value = Decimal(0)
        elif fact.metric_code == FEE_EXPENSE_METRIC:
            from app.facts.note_fees_esef import SCHEMA

            proof_version = (
                "p5-b52-esef-fee-expense-v1"
                if note_table.inline_source_evidence
                and note_table.inline_source_evidence.schema_version == SCHEMA
                else "p5-b52-fee-expense-v1"
            )

        encoded, digest = freeze_note_value(
            note_table, cell.row_idx, cell.col_idx, cell.raw_text, proof_version=proof_version
        )
        proof = NoteNormalizationProof(
            version=proof_version, payload_json=encoded, payload_sha256=digest
        )
    return SnapshotFact.model_validate(
        {
            "fact_id": fact.fact_id,
            "entity_id": fact.entity_id,
            "metric_code": fact.metric_code,
            "scope": fact.scope,
            "period": {
                "kind": fact.period_type,
                "start": fact.period_start,
                "end": fact.period_end,
            },
            "unit": fact.unit,
            "scale": fact.scale,
            "currency": fact.currency,
            "value": fact.value_num,
            "label": fact.label,
            "extractor": fact.extractor,
            "confidence": fact.confidence,
            "unit_source": fact.unit_source,
            "period_precision": fact.period_precision,
            "xbrl_agreement": fact.xbrl_agreement,
            "source_authority": fact.source_authority,
            "source_format": fact.source_format,
            "source": {
                "kind": "html_text" if text_source else "table_cell",
                "text_locator": locator,
                "doc_id": table.doc_id,
                "file_sha256": file_hash,
                "table_id": table.table_id,
                "table_ordinal": table.ordinal,
                "cell_id": cell.cell_id,
                "row": cell.row_idx,
                "col": cell.col_idx,
                "chunk_id": chunk.chunk_id,
                "page": cell.page_no or table.page_no,
                "bbox": tuple(Decimal(str(x)) for x in cell.bbox) if cell.bbox else None,
                "raw_text": cell.raw_text,
                "raw_sha256": hashlib.sha256((cell.raw_text or "").encode()).hexdigest(),
                "header_path": tuple(cell.header_path or ()),
                "cell_value": source_value,
                "normalization_proof": proof,
            },
        }
    )


def _gap_reason(fact: Fact, exc: ValueError) -> GapReason:
    if str(fact.xbrl_agreement) == "mismatch":
        return GapReason.SOURCE_CONFLICT
    if str(fact.period_precision) != "exact":
        return GapReason.PERIOD_INCOMPARABLE
    if isinstance(exc, ValidationError):
        return GapReason.MISSING_INPUT
    return GapReason.SOURCE_MISMATCH


def _with_subject_name(
    analysis: AnalysisScope, originals: tuple[tuple[str, bytes], ...]
) -> AnalysisScope:
    """从本次冻结原件提取企业名称；冲突、缺失或非 HTML 时保持为空。

    名称不是从当前 `entities.name` 读取的：发布后公司改名不能改写历史报告。
    """
    by_hash = dict(originals)
    named: list[tuple[str, str, str]] = []
    for document in analysis.documents:
        raw = by_hash.get(document.file_sha256)
        if raw is None:
            continue
        try:
            extracted = source_registrant_name(raw, SourceKind(str(document.source_kind)))
        except ValueError:
            return analysis
        if extracted is not None:
            named.append((document.file_sha256, extracted[0], extracted[1]))
    if not named:
        return analysis
    identities = {(name, source) for _, name, source in named}
    if len(identities) != 1:
        # 多份文件给出不同名称时不擅自择优，交给阅读端明确显示未登记。
        return analysis
    name, source = identities.pop()
    document_sha256 = next(
        sha for sha, item_name, item_source in named if (item_name, item_source) == (name, source)
    )
    payload = analysis.model_dump(mode="json")
    try:
        subject = SubjectNameSnapshot(
            name=name,
            source=source,
            document_sha256=document_sha256,
        )
    except ValueError:
        # 名称只是阅读辅助，不能因单个异常名称阻断事实快照。
        return analysis
    payload["subject_name"] = subject.model_dump(mode="json")
    return AnalysisScope.model_validate(payload)


async def read_snapshot(
    factory: async_sessionmaker[AsyncSession],
    *,
    binding: EnvironmentBinding,
    analysis: AnalysisScope,
    parser_version: str,
    decimal_policy: DecimalPolicy,
    resources: ResourcePolicy,
    proof_version: ProofVersion = "p5-b3-note-value-v1",
    cancelled: Callable[[], bool] = lambda: False,
) -> SnapshotRead:
    """只有已绑定的普通只读副本可读取；拒绝 protected-audit 及任何回退 DSN。"""
    if binding.purpose != "p4-retrieval-readonly":
        raise ValueError("P5 快照只接受已登记只读副本，不能使用保护库审计凭据")
    if any(d.parser_version != parser_version for d in analysis.documents):
        raise ValueError("解析版本与冻结来源清单不一致")
    resources.check("documents", len(analysis.documents))
    guard = ComputationGuard(resources, cancelled)
    guard.checkpoint()
    await verify_environment(factory, binding)
    async with asyncio.timeout(resources.sql_timeout_ms / 1000):
        async with factory() as session, session.begin():
            await session.execute(
                text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            )
            await session.execute(
                text("SELECT set_config('statement_timeout', :timeout, true)"),
                {"timeout": str(resources.sql_timeout_ms)},
            )
            result = await _read_transaction(
                session,
                SourceEnvironment(
                    binding_sha256=binding.fingerprint,
                    schema_sha256=binding.schema_sha256,
                    migration_revisions=tuple(binding.migration_revisions),
                    validation_version="p5-qualified-cell-v1",
                ),
                analysis,
                decimal_policy,
                resources,
                guard,
                proof_version,
            )
    await verify_environment(factory, binding)
    return result


async def _read_transaction(
    session: AsyncSession,
    environment: SourceEnvironment,
    analysis: AnalysisScope,
    decimal_policy: DecimalPolicy,
    resources: ResourcePolicy,
    guard: ComputationGuard,
    proof_version: ProofVersion = "p5-b3-note-value-v1",
) -> SnapshotRead:
    originals: list[tuple[str, bytes]] = []
    original_size = 0
    for expected in analysis.documents:
        guard.checkpoint()
        doc = await session.get(Document, expected.doc_id)
        if doc is None or (doc.file_hash, doc.version, str(doc.source_kind), doc.byte_size) != (
            expected.file_sha256,
            expected.version,
            expected.source_kind,
            expected.original_bytes,
        ):
            raise ValueError("文档版本、hash、格式或大小与冻结范围不一致")
        # 先读长度再读内容，避免在检查资源限制前将大原件拉入进程。
        source_size = await session.scalar(
            text(
                "SELECT octet_length(source_data) FROM ingest_jobs "
                "WHERE doc_id=:doc AND status='succeeded' ORDER BY created_at DESC LIMIT 1"
            ),
            {"doc": doc.doc_id},
        )
        if source_size != expected.original_bytes:
            raise ValueError("原件缺失或长度不符")
        original_size += source_size
        resources.check("original_bytes", original_size)
        original = await session.scalar(
            text(
                "SELECT source_data FROM ingest_jobs WHERE doc_id=:doc AND status='succeeded' "
                "ORDER BY created_at DESC LIMIT 1"
            ),
            {"doc": doc.doc_id},
        )
        if not isinstance(original, bytes) or hashlib.sha256(original).hexdigest() != doc.file_hash:
            raise ValueError("保留原件 hash 不一致")
        originals.append((doc.file_hash, original))
    query = (
        build_scoped_fact_query(
            allowed_doc_ids=frozenset(d.doc_id for d in analysis.documents),
            entity_id=analysis.entity_id,
            scope=analysis.scope.value,
            currency=analysis.currency,
        )
        .where(
            or_(
                *(
                    and_(
                        Fact.period_type == p.kind.value,
                        Fact.period_start == p.start,
                        Fact.period_end == p.end,
                    )
                    for p in analysis.periods
                ),
                and_(
                    Fact.metric_code == "cash_at_end_of_period",
                    Fact.period_type == "point_in_time",
                    Fact.period_start.is_(None),
                    Fact.period_end.in_([p.end for p in analysis.periods if p.kind == "duration"]),
                ),
            )
        )
        .limit(resources.max_facts + 1)
    )
    rows = (await session.execute(query)).all()
    resources.check("facts", len(rows))
    if rows:
        # 读取原文前检查总字节；不是将超大文本拉进进程后才拒绝。
        source_text_bytes = await session.scalar(
            select(func.coalesce(func.sum(func.octet_length(TableCell.raw_text)), 0))
            .select_from(TableCell)
            .where(TableCell.cell_id.in_(f.source_cell_id for f, _, _ in rows))
        )
        resources.check("text_bytes", int(source_text_bytes or 0))
    facts: list[SnapshotFact] = []
    gaps: list[InputGap] = []
    text_bytes = 0
    note_tables: dict[tuple[object, int], TableData | None] = {}
    for index, (fact, doc_id, file_hash) in enumerate(rows):
        if index % guard.batch == 0:
            guard.checkpoint()
            await asyncio.sleep(0)  # 允许任务取消，不在循环里阻塞事件循环。
        cell = await session.get(TableCell, fact.source_cell_id)
        table = await session.get(Table, cell.table_id) if cell is not None else None
        chunk = await session.get(Chunk, fact.source_chunk_id) if fact.source_chunk_id else None
        if cell is None or table is None or table.doc_id != doc_id:
            gaps.append(
                InputGap(
                    reason=GapReason.SOURCE_MISMATCH,
                    detail="源格或表的文档身份不一致",
                    fact_id=fact.fact_id,
                )
            )
            continue
        text_bytes += len((cell.raw_text or "").encode())
        resources.check("text_bytes", text_bytes)
        try:
            note_table = None
            if fact.source_authority == "note" and (
                table.extractor is Extractor.HTML_TEXT
                or fact.value_num != cell.value_num
                or parse_number(cell.raw_text) != cell.value_num
            ):
                from app.facts.committer import _load_note_tables

                key = table.doc_id, table.ordinal
                if key not in note_tables:
                    restored = await _load_note_tables(session, table.doc_id, {table.ordinal})
                    note_tables[key] = restored.get(table.ordinal)
                note_table = note_tables[key]
            facts.append(
                qualify_fact(
                    fact,
                    cell,
                    table,
                    chunk,
                    file_hash,
                    note_table=note_table,
                    proof_version=proof_version,
                )
            )
        except ValueError as exc:
            gaps.append(
                InputGap(
                    reason=_gap_reason(fact, exc),
                    detail="事实资格/源格验证失败，需上游修复后创建新快照",
                    fact_id=fact.fact_id,
                )
            )
    groups: dict[tuple[object, ...], list[SnapshotFact]] = defaultdict(list)
    for candidate in facts:
        groups[candidate.identity].append(candidate)
    qualified = []
    for candidates in groups.values():
        if len(candidates) == 1:
            qualified.extend(candidates)
        else:
            reason = (
                GapReason.AMBIGUOUS
                if len({c.value for c in candidates}) == 1
                else GapReason.SOURCE_CONFLICT
            )
            gaps.extend(
                InputGap(reason=reason, detail="同一事实身份多来源，未擅自择优", fact_id=c.fact_id)
                for c in candidates
            )
    snapshot = FactsSnapshot(
        analysis=_with_subject_name(analysis, tuple(originals)),
        decimal_policy=decimal_policy,
        environment=environment,
        facts=tuple(qualified),
        gaps=tuple(gaps),
    )
    artifact = SnapshotArtifact(snapshot_sha256=snapshot.sha256, snapshot=snapshot)
    resources.check("snapshot_bytes", len(artifact.model_dump_json().encode()))
    guard.checkpoint()
    return SnapshotRead(artifact, tuple(originals), len(rows))
