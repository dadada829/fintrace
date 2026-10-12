"""公开实验用已存 FTS BM25：固定参考统计，原匹配范围，SQL 排序后 LIMIT。"""

from __future__ import annotations

import json
import math
import struct
import sys
from collections.abc import Collection
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.lexical import (
    LEXICAL_RULE_VERSION,
    LexicalCandidate,
    LexicalChannelResult,
    build_candidate_tsquery,
    channel_name,
    default_limit_for,
)
from app.rag.vector import EvidenceSpace
from scripts.p3_corpus_guard import ValidatedCorpus
from scripts.p3_gold_contract import canonical_sha256

FORMULA_VERSION = "stored-fts-bm25-v1"


def query_lexemes(binary: bytes) -> list[str]:
    """解码 PG16 tsquerysend 的原生节点，不对文本重分词或拆引号。

    当前 plainto/AND/OR 骨架没有 NOT、前缀、权重或短语；未知格式显式拒绝。
    https://github.com/postgres/postgres/blob/REL_16_STABLE/src/backend/utils/adt/tsquery.c
    """
    if len(binary) < 4:
        raise ValueError("tsquery_binary_truncated")
    count = struct.unpack_from("!I", binary)[0]
    offset, pending = 4, int(count > 0)
    words = set()
    for _ in range(count):
        if pending <= 0 or offset >= len(binary):
            raise ValueError("tsquery_binary_invalid_tree")
        kind = binary[offset]
        offset += 1
        if kind == 1:
            if binary[offset : offset + 2] != b"\0\0":
                raise ValueError("tsquery_weight_or_prefix_not_registered")
            offset += 2
            end = binary.find(b"\0", offset)
            if end < 0 or end == offset:
                raise ValueError("tsquery_operand_missing")
            words.add(binary[offset:end].decode("utf-8"))
            offset, pending = end + 1, pending - 1
        elif kind == 2:
            if offset >= len(binary) or binary[offset] not in (2, 3):
                raise ValueError("tsquery_operator_not_registered")
            offset, pending = offset + 1, pending + 1
        else:
            raise ValueError("tsquery_node_not_registered")
    if offset != len(binary) or pending:
        raise ValueError("tsquery_binary_invalid_length")
    return sorted(words)


def build_reference(ctx: ValidatedCorpus) -> dict[str, Any]:
    ctx.require_active()
    spaces = {}
    for space in EvidenceSpace:
        types = list(space.chunk_types)
        counts = ctx.connection.execute(
            "SELECT count(*) AS n,count(*) FILTER(WHERE length(content_tsv)=0) AS empty "
            "FROM chunks WHERE chunk_type=ANY(%s)",
            (types,),
        ).fetchone()
        probe = ctx.connection.execute(
            "SELECT coalesce(sum(cardinality(u.positions)),0)::bigint AS positions,"
            "count(*) AS lexemes,"
            "count(*) FILTER(WHERE coalesce(cardinality(u.positions),0)=0) AS stripped,"
            "count(*) FILTER(WHERE cardinality(u.positions)>=256) AS capped,"
            "count(*) FILTER(WHERE 16383=ANY(u.positions)) AS clamped "
            "FROM chunks c CROSS JOIN LATERAL unnest(c.content_tsv) u "
            "WHERE c.chunk_type=ANY(%s)",
            (types,),
        ).fetchone()
        if not counts["n"] or not probe["positions"] or probe["stripped"]:
            raise ValueError("fts_position_tf_not_usable")
        # SQL 文本仅是固定空间常量，不接受用户 SQL。空向量仍计入 N。
        source_sql = (
            "SELECT content_tsv FROM public.chunks WHERE chunk_type='text'"
            if space is EvidenceSpace.NARRATIVE
            else "SELECT content_tsv FROM public.chunks WHERE chunk_type IN ('row','intro')"
        )
        terms = ctx.connection.execute(
            "SELECT word,ndoc,nentry FROM ts_stat(%s) ORDER BY word", (source_sql,)
        ).fetchall()
        df = {r["word"]: r["ndoc"] for r in terms}
        if any(not 1 <= v <= counts["n"] for v in df.values()):
            raise ValueError("fts_df_out_of_range")
        if sum(r["nentry"] for r in terms) != probe["positions"]:
            raise ValueError("fts_tf_df_stream_mismatch")
        spaces[space.value] = {
            **counts,
            **probe,
            "avgdl": probe["positions"] / counts["n"],
            "df": df,
            "distinct_terms": len(df),
        }
    value = {
        "schema_version": "p3-public-bm25-reference-v1",
        "formula_version": FORMULA_VERSION,
        "corpus_sha256": ctx.manifest.corpus_sha256,
        "reference_scope": "public_train_dev_only",
        "rule_version": LEXICAL_RULE_VERSION,
        "spaces": spaces,
        "source_tf": "distinct_positions_in_stored_tsvector",
        "local_dl": "sum_stored_position_cardinality_in_sql",
        "numeric_distinct_stream_preserved": True,
        "unobservable_original_tf_loss": "unknown_not_claimed_lossless",
        "private_holdout_read": False,
    }
    return {**value, "reference_sha256": canonical_sha256(value)}


def verify_reference(value: dict[str, Any], ctx: ValidatedCorpus) -> None:
    ctx.require_active()
    if value["reference_sha256"] != canonical_sha256(
        {k: v for k, v in value.items() if k != "reference_sha256"}
    ):
        raise ValueError("bm25_reference_hash_changed")
    if (value["corpus_sha256"], value["rule_version"], value["formula_version"]) != (
        ctx.manifest.corpus_sha256,
        LEXICAL_RULE_VERSION,
        FORMULA_VERSION,
    ):
        raise ValueError("bm25_reference_scope_or_version_changed")
    if value["schema_version"] != "p3-public-bm25-reference-v1" or value["private_holdout_read"]:
        raise ValueError("bm25_reference_not_public")
    if set(value["spaces"]) != {s.value for s in EvidenceSpace}:
        raise ValueError("bm25_reference_spaces_invalid")
    for ref in value["spaces"].values():
        if type(ref["n"]) is not int or ref["n"] < 1 or ref["stripped"]:
            raise ValueError("bm25_reference_n_or_positions_invalid")
        if not math.isfinite(ref["avgdl"]) or ref["avgdl"] <= 0:
            raise ValueError("bm25_reference_avgdl_invalid")
        if any(type(v) is not int or not 1 <= v <= ref["n"] for v in ref["df"].values()):
            raise ValueError("bm25_reference_df_invalid")


def rank_sql(tsq: str) -> str:
    """只拼生产函数返回的骨架；词项 DF/N/参数均为绑定值，无应用侧匹配集排序。"""
    if tsq not in {build_candidate_tsquery(q)[2] for q in ("文字", "2024", "文字 2024")}:
        raise ValueError("bm25_query_skeleton_not_registered")
    return f"""
WITH matched AS MATERIALIZED (
 SELECT chunk_id,text,content_tsv FROM public.chunks
 WHERE doc_id=ANY(:docs) AND chunk_type=ANY(:types) AND content_tsv @@ {tsq}
), query_terms AS (
 SELECT * FROM jsonb_to_recordset(CAST(:terms AS jsonb)) AS x(lexeme text,df integer)
)
SELECT m.chunk_id,m.text,coalesce(s.score,0)::double precision AS score,f.invalid
FROM matched m
CROSS JOIN LATERAL (
 SELECT coalesce(sum(cardinality(u.positions)),0)::double precision AS dl,
 jsonb_object_agg(u.lexeme,cardinality(u.positions)) AS frequencies,
 count(*) FILTER(WHERE coalesce(cardinality(u.positions),0)=0) AS invalid
 FROM unnest(m.content_tsv) u
) f
CROSS JOIN LATERAL (
 SELECT sum(ln(1+(CAST(:n AS double precision)-q.df+0.5)/(q.df+0.5))
 * CAST(f.frequencies->>q.lexeme AS double precision)*(CAST(:k1 AS double precision)+1)
 / (CAST(f.frequencies->>q.lexeme AS double precision)+CAST(:k1 AS double precision)
 * (1-CAST(:b AS double precision)
 +CAST(:b AS double precision)*f.dl/CAST(:avgdl AS double precision)))) AS score
 FROM query_terms q WHERE f.frequencies ? q.lexeme
) s
ORDER BY score DESC,m.chunk_id ASC LIMIT :limit
"""  # noqa: S608 — tsq 仅来自生产骨架，用户文本始终参数绑定。


class PublicBm25Ranker:
    def __init__(
        self,
        ctx: ValidatedCorpus,
        reference: dict[str, Any],
        parameters: dict[str, dict[str, float]],
    ) -> None:
        verify_reference(reference, ctx)
        self.ctx, self.reference, self.parameters = ctx, reference, parameters

    async def __call__(
        self,
        session: AsyncSession,
        query: str,
        *,
        allowed_doc_ids: Collection[UUID],
        space: EvidenceSpace,
        limit: int | None = None,
    ) -> LexicalChannelResult:
        self.ctx.require_active()
        limit = default_limit_for(space) if limit is None else limit
        if type(limit) is not int or limit < 1 or not allowed_doc_ids:
            raise ValueError("bm25_scope_or_limit_invalid")
        has_text, has_digit, tsq = build_candidate_tsquery(query)
        candidates: tuple[LexicalCandidate, ...] = ()
        if tsq is not None:
            raw = await session.scalar(text(f"SELECT tsquerysend({tsq})"), {"query": query})
            lexemes = query_lexemes(bytes(raw))
            ref = self.reference["spaces"][space.value]
            k1, b = (self.parameters[space.value][k] for k in ("k1", "b"))
            if not math.isfinite(k1) or k1 <= 0 or not math.isfinite(b) or not 0 <= b <= 1:
                raise ValueError("bm25_parameters_invalid")
            rows = (
                (
                    await session.execute(
                        text(rank_sql(tsq)),
                        {
                            "query": query,
                            "docs": list(allowed_doc_ids),
                            "types": list(space.chunk_types),
                            "terms": json.dumps(
                                [{"lexeme": t, "df": ref["df"].get(t, 0)} for t in lexemes]
                            ),
                            "n": ref["n"],
                            "avgdl": ref["avgdl"],
                            "k1": k1,
                            "b": b,
                            "limit": limit,
                        },
                    )
                )
                .mappings()
                .all()
            )
            if any(r["invalid"] or not math.isfinite(r["score"]) for r in rows):
                raise ValueError("bm25_invalid_position_or_score")
            candidates = tuple(
                LexicalCandidate(
                    UUID(str(r["chunk_id"])), r["text"], r["score"], channel_name(space)
                )
                for r in rows
            )
        return LexicalChannelResult(
            channel_name(space),
            space,
            candidates,
            limit,
            len(candidates),
            LEXICAL_RULE_VERSION,
            "lexical_bm25",
            has_text,
            has_digit,
            "lexical_corpus_exhausted" if tsq is not None and len(candidates) < limit else None,
        )
