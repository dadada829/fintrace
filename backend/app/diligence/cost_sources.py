"""成本展示资格登记核验；可信复核内容和只读连接只能由服务端注入。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from html import unescape
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.diligence.contracts import DocumentRef, SnapshotFact
from app.diligence.inputs import DiligenceInputs, R04CostPresentation
from app.ingest.html_tables import extract_tables
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.normalize import parse_number
from app.runs.isolation import EnvironmentBinding, verify_environment

CONCEPTS = {
    "total_revenue": "Revenue",
    "cost_of_revenue": "CostOfSales",
    "gross_profit": "GrossProfit",
}


@dataclass(frozen=True)
class CostSourceContext:
    factory: async_sessionmaker[AsyncSession]
    binding: EnvironmentBinding
    document_jobs: Mapping[UUID, UUID]
    issuer_ciks: Mapping[UUID, str]
    approved_review_hashes: frozenset[str]
    evidence: Mapping[str, bytes]


def _evidence(context: CostSourceContext, digest: str) -> bytes:
    raw = context.evidence.get(digest)
    if raw is None or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("成本复核缺少可信内容或摘要不符")
    return raw


def reviewed_case(record: R04CostPresentation, context: CostSourceContext) -> dict:
    """首批仅机械映射已签收SAP卡，不能由请求自报扩充复核根。"""
    if record.review_record_sha256 not in context.approved_review_hashes:
        raise ValueError("成本原签收未经服务端认可")
    decision = json.loads(_evidence(context, record.review_record_sha256))
    if (
        decision.get("actor") != "user"
        or decision.get("question_reference")
        != "request_user_input_async:call_17e17d920d4c40b9acd23ddd526c7af7:0"
        or decision.get("exact_answer") != "签收本轮16视图及现金完整组成项，仅开发"
        or record.receipt.actor != "user"
    ):
        raise ValueError("成本签收身份、问题或答复超出首批范围")
    labels = [r for r in decision["labels"] if r["case_id"] == record.review_case_id]
    cases: list[dict] = []
    for packet in decision["reviewed_packets"]:
        card = _evidence(context, packet["review_card_sha256"]).decode("utf-8")
        rows = json.loads(_evidence(context, packet["cases_sha256"]))
        matches = [r for r in rows if r["case_id"] == record.review_case_id]
        if matches:
            if "成本原表为负展示，iXBRL为正成本，以下显式按正成本相减" not in card:
                raise ValueError("原复核卡没有费用负展示及正成本算式语义")
            cases.extend(matches)
    if len(cases) != 1 or len(labels) != 1 or cases[0].get("rule") != "R04":
        raise ValueError("成本签收案例不唯一或不是R04")
    if (
        labels[0]["source_sha256"] != cases[0]["cells"][0]["source_sha256"]
        or not labels[0]["rounding_caveat_retained"]
    ):
        raise ValueError("成本签收原件或舍入限定不符")
    return cases[0]


def validate_review_mapping(case: dict, facts: tuple[SnapshotFact, ...]) -> None:
    """三项原格必须完整映射同一已签收损益表，不信任生成的事实UUID。"""
    if len(facts) != 3 or {f.metric_code for f in facts} != set(CONCEPTS):
        raise ValueError("成本资格需要唯一收入、成本及毛利三项")
    identities = {
        (
            f.entity_id,
            f.scope,
            f.period,
            f.currency,
            f.source.doc_id,
            f.source.file_sha256,
            f.source.table_id,
        )
        for f in facts
    }
    if len(identities) != 1 or facts[0].scope.value != "consolidated":
        raise ValueError("成本资格不能跨实体、原件、期间、表或合并口径")
    for fact in facts:
        cells = [c for c in case["cells"] if c["concept"] == CONCEPTS[fact.metric_code]]
        if len(cells) != 1:
            raise ValueError("成本复核格不唯一")
        cell = cells[0]
        source = fact.source
        if (
            case["period_end_start"] != [str(fact.period.end), str(fact.period.start)]
            or cell["period_end_start"] != case["period_end_start"]
            or (
                cell["source_sha256"],
                cell["table_ordinal"],
                cell["row"],
                cell["col"],
                cell["raw_text"],
            )
            != (source.file_sha256, source.table_ordinal, source.row, source.col, source.raw_text)
            or Decimal(cell["displayed_value"]) != fact.value
            or Decimal(str(cell["scale"])) != fact.scale
            or (fact.unit, fact.currency) != ("million", cell["currency"])
        ):
            raise ValueError("成本事实超出原签收源格、期间或单位")


def verify_original(raw: bytes, facts: tuple[SnapshotFact, ...], issuer_cik: str) -> None:
    """从实际保留原件重新读取源格和context，不使用准备JSON中的iXBRL结论。"""
    html = raw.decode("utf-8")
    tables = extract_tables(html)
    annotate_inline_context(tables, html)
    contexts = dict(
        re.findall(r'<xbrli:context\s+id="([^"]+)"[^>]*>(.*?)</xbrli:context>', html, re.S | re.I)
    )
    tags: dict[tuple, list[dict]] = {}
    for attrs, body in re.findall(
        r"<ix:nonfraction\b([^>]*)>(.*?)</ix:nonfraction>", html, re.S | re.I
    ):
        attributes = dict(re.findall(r'([\w:]+)="([^"]*)"', attrs))
        attributes = {k.lower(): v for k, v in attributes.items()}
        value = parse_number(unescape(re.sub("<[^>]+>", "", body)))
        tags.setdefault((attributes.get("contextref"), attributes.get("name"), value), []).append(
            attributes
        )
    for fact in facts:
        source = fact.source
        candidates = [t for t in tables if t.ordinal == source.table_ordinal]
        if len(candidates) != 1:
            raise ValueError("成本原件没有唯一损益表")
        table = candidates[0]
        loc = source.row, source.col
        if source.row >= len(table.grid) or source.col >= len(table.grid[source.row]):
            raise ValueError("成本源格超出原表")
        concept = CONCEPTS[fact.metric_code]
        context_ref = table.cell_context_refs.get(loc)
        context = contexts.get(context_ref, "")
        identifiers = re.findall(
            r"<xbrli:identifier\b[^>]*>(.*?)</xbrli:identifier>", context, re.S | re.I
        )
        normalized = -fact.value if concept == "CostOfSales" else fact.value
        attrs = tags.get((context_ref, "ifrs-full:" + concept, normalized), [])
        if (
            table.raw_overrides.get(loc, table.grid[source.row][source.col]) != source.raw_text
            or parse_number(table.grid[source.row][source.col]) != fact.value
            or table.cell_concepts.get(loc) != concept
            or table.cell_periods.get(loc) != (str(fact.period.end), str(fact.period.start))
            or table.cell_currencies.get(loc) != fact.currency
            or len(identifiers) != 1
            or identifiers[0].lstrip("0") != issuer_cik.lstrip("0")
            or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", context, re.I)
            or normalized < 0
            or not attrs
            or any(
                a.get("scale") != "6" or a.get("decimals") != "-6" or a.get("sign") for a in attrs
            )
            or fact.scale != 1000000
        ):
            raise ValueError("成本原件context、概念、范围、原值或iXBRL费用语义不符")


def verified_document(row: Mapping | None, expected: DocumentRef, issuer_cik: str) -> bytes:
    """实际原件必须等于输入计量的原件，不能通过缩小声明绕过资源限制。"""
    if (
        row is None
        or row["status"] != "succeeded"
        or not isinstance(row["source_data"], bytes)
        or hashlib.sha256(row["source_data"]).hexdigest() != expected.file_sha256
        or (row["file_hash"], row["doc_hash"]) != (expected.file_sha256,) * 2
        or (row["byte_size"], row["version"], row["source_kind"])
        != (expected.original_bytes, expected.version, expected.source_kind)
        or row["byte_size"] != len(row["source_data"])
        or row["source_kind"] != "html_filing"
        or not row["cik"]
        or row["cik"].lstrip("0") != issuer_cik.lstrip("0")
    ):
        raise ValueError("成本真实作业、原件计量、版本或实体身份不符")
    return row["source_data"]


async def verify_cost_sources(inputs: DiligenceInputs, context: CostSourceContext) -> None:
    snapshot = inputs.target.snapshot
    binding = context.binding
    if (
        binding.purpose != "p4-retrieval-readonly"
        or snapshot.environment.binding_sha256 != binding.fingerprint
        or snapshot.environment.schema_sha256 != binding.schema_sha256
        or snapshot.environment.migration_revisions != tuple(binding.migration_revisions)
    ):
        raise ValueError("成本来源没有绑定实际受限只读环境")
    await verify_environment(context.factory, binding)
    facts_by_id = {f.fact_id: f for f in snapshot.facts}
    originals: dict[UUID, bytes] = {}
    original_facts: dict[UUID, dict[UUID, SnapshotFact]] = {}
    async with asyncio.timeout(inputs.resources.sql_timeout_ms / 1000):
        async with context.factory() as session, session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            for record in inputs.r04_cost_presentations:
                cost = facts_by_id[record.cost_fact_id]
                record.validate_fact(cost, inputs.policy.equations.monetary_units)
                case = reviewed_case(record, context)
                selected = tuple(
                    f
                    for f in snapshot.facts
                    if f.period == cost.period and f.metric_code in CONCEPTS
                )
                validate_review_mapping(case, selected)
                doc_id = cost.source.doc_id
                if doc_id not in originals:
                    job = context.document_jobs.get(doc_id)
                    row = (
                        (
                            await session.execute(
                                text(
                                    "SELECT j.source_data,j.file_hash,j.status,"
                                    "d.file_hash AS doc_hash,d.byte_size,d.version,"
                                    "d.source_kind,e.cik "
                                    "FROM ingest_jobs j JOIN documents d ON d.doc_id=j.doc_id "
                                    "JOIN entities e ON e.entity_id=:entity "
                                    "WHERE j.job_id=:job AND d.doc_id=:doc"
                                ),
                                {"entity": cost.entity_id, "job": job, "doc": doc_id},
                            )
                        )
                        .mappings()
                        .one_or_none()
                    )
                    expected = next(d for d in snapshot.analysis.documents if d.doc_id == doc_id)
                    originals[doc_id] = verified_document(
                        row, expected, context.issuer_ciks.get(cost.entity_id, "")
                    )
                for fact in selected:
                    source = fact.source
                    row = (
                        (
                            await session.execute(
                                text(
                                    "SELECT t.ordinal,t.unit,t.scale,t.currency,c.row_idx,"
                                    "c.col_idx,c.raw_text,c.value_num,c.header_path,"
                                    "k.chunk_id,k.text FROM tables t "
                                    "JOIN table_cells c ON c.table_id=t.table_id "
                                    "JOIN chunks k ON k.table_id=t.table_id AND k.doc_id=t.doc_id "
                                    "AND k.row_idx=c.row_idx AND k.chunk_type='row' "
                                    "WHERE t.doc_id=:doc AND t.table_id=:table AND c.cell_id=:cell"
                                ),
                                {
                                    "doc": source.doc_id,
                                    "table": source.table_id,
                                    "cell": source.cell_id,
                                },
                            )
                        )
                        .mappings()
                        .one_or_none()
                    )
                    if (
                        row is None
                        or source.page is not None
                        or source.bbox is not None
                        or (
                            row["ordinal"],
                            row["unit"],
                            row["scale"],
                            row["currency"],
                            row["row_idx"],
                            row["col_idx"],
                            row["raw_text"],
                            row["value_num"],
                            tuple(row["header_path"] or ()),
                            row["chunk_id"],
                        )
                        != (
                            source.table_ordinal,
                            fact.unit,
                            fact.scale,
                            fact.currency,
                            source.row,
                            source.col,
                            source.raw_text,
                            fact.value,
                            source.header_path,
                            source.chunk_id,
                        )
                    ):
                        raise ValueError("成本快照源格或唯一行片与实际来源不符")
                    if fact.label not in row["text"]:
                        raise ValueError("成本损益标签不在实际行片中")
                original_facts.setdefault(doc_id, {}).update({f.fact_id: f for f in selected})
    for doc_id, facts in original_facts.items():
        await asyncio.to_thread(
            verify_original,
            originals[doc_id],
            tuple(facts.values()),
            context.issuer_ciks[snapshot.analysis.entity_id],
        )
    await verify_environment(context.factory, binding)
