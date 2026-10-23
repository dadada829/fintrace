"""仅在服务端登记新客户资格时回查受限来源；执行重放消费冻结输入。"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document
from app.diligence.inputs import DiligenceInputs, ReceivableStatement
from app.diligence.snapshot import read_snapshot
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import EnvironmentBinding, verify_environment


@dataclass(frozen=True)
class ReceivableSourceContext:
    factory: async_sessionmaker[AsyncSession]
    binding: EnvironmentBinding
    comparison_review_hashes: frozenset[str]
    review_evidence: Mapping[str, bytes] = field(default_factory=dict)


def observation_sha256(statement: ReceivableStatement, binding: EnvironmentBinding) -> str:
    return canonical_args_sha256(
        {
            "kind": "p5-receivable-source-observed-by-v1",
            "source_sha256": statement.source.sha256,
            "binding_sha256": binding.fingerprint,
            "available_by": statement.available_by.isoformat(),
        }
    )


async def verify_receivable_sources(
    inputs: DiligenceInputs, context: ReceivableSourceContext
) -> None:
    snapshot = inputs.target.snapshot
    if context.binding.purpose != "p4-retrieval-readonly":
        raise ValueError("客户来源只允许受限检索副本，不能读取保护审计环境")
    if snapshot.environment.binding_sha256 != context.binding.fingerprint:
        raise ValueError("客户来源连接未绑定冻结快照")
    reviews = {}
    for digest in {s.comparison_review_sha256 for s in inputs.receivable_statements}:
        raw = context.review_evidence.get(digest)
        if raw is None or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("客户可比性凭据缺少实际服务端登记内容")
        records = json.loads(raw)
        if not isinstance(records, list):
            raise ValueError("客户复核凭据格式未登记")
        reviews[digest] = {r["case_id"]: r for r in records}
    for note in inputs.customer_review_notes:
        record = reviews[note.review_file_sha256].get(note.case_id)
        if (
            record is None
            or canonical_args_sha256(record) != note.review_record_sha256
            or (
                record["review_actor"] != note.review_actor
                or record.get("rule_code") != "R07"
                or record.get("source_consistency") != "consistent"
                or record.get("period_scope_consistency") != "accepted_by_user"
                or record.get("source_sha256")
                not in {d.file_sha256 for d in snapshot.analysis.documents}
                or record["period"] != note.period.model_dump(mode="json")
                or record["notice_judgment"] != note.notice_judgment
                or record["review_label"] != note.rule_gold_label
                or record["responses"][0]["exact_answer"] != note.exact_answer
            )
        ):
            raise ValueError("客户本人既有意见与实际登记记录不一致")
    parser_versions = {d.parser_version for d in snapshot.analysis.documents}
    if len(parser_versions) != 1:
        raise ValueError("客户来源解析版本不唯一")
    read = await read_snapshot(
        context.factory,
        binding=context.binding,
        analysis=snapshot.analysis,
        parser_version=next(iter(parser_versions)),
        decimal_policy=snapshot.decimal_policy,
        resources=inputs.resources,
    )
    if read.artifact != inputs.target:
        raise ValueError("客户输入表格快照不能从真实来源逐字重建")
    async with asyncio.timeout(inputs.resources.sql_timeout_ms / 1000):
        async with context.factory() as session:
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            for statement in inputs.receivable_statements:
                if statement.receipt.mode != "qualified_automatic":
                    raise ValueError(
                        "首批客户来源登记仅接入内置技术校验器；人工资格需实际服务端复核登记"
                    )
                if statement.comparison_review_sha256 not in context.comparison_review_hashes:
                    raise ValueError("客户可比性复核依据未经准备方登记")
                if statement.comparability == "verified" and not any(
                    r.get("review_actor") == "user"
                    and r.get("source_consistency") == "consistent"
                    and r.get("period_scope_consistency") == "accepted_by_user"
                    and r.get("rule_code") == "R07"
                    and statement.source.file_sha256 in r.get("supporting_source_sha256", ())
                    for r in reviews[statement.comparison_review_sha256].values()
                ):
                    raise ValueError("客户来源没有同口径复核依据覆盖")
                source = statement.source
                doc = await session.get(Document, source.doc_id)
                block = await session.get(Block, source.block_ids[0])
                chunk = await session.get(Chunk, source.chunk_id)
                if (
                    doc is None
                    or doc.file_hash != source.file_sha256
                    or block is None
                    or chunk is None
                ):
                    raise ValueError("客户原文没有真实文档、块或切片")
                if (
                    block.doc_id != source.doc_id
                    or chunk.doc_id != source.doc_id
                    or block.text != source.raw_text
                    or block.source_anchor != source.source_anchor
                    or source.end != len(block.text)
                    or str(chunk.chunk_type) != "text"
                    or chunk.min_block_order is None
                    or chunk.max_block_order is None
                    or not chunk.min_block_order <= block.order_index <= chunk.max_block_order
                    or chunk.text.count(block.text) != 1
                ):
                    raise ValueError("客户引用不是实际切片中的完整原块")
                if (
                    doc.created_at.astimezone(ZoneInfo("Asia/Shanghai")).date()
                    > statement.available_by
                ):
                    raise ValueError("客户可得性早于实际来源登记")
                if statement.availability_evidence_sha256 != observation_sha256(
                    statement, context.binding
                ):
                    raise ValueError("客户可得性凭据未绑定实际来源环境")
    await verify_environment(context.factory, context.binding)
