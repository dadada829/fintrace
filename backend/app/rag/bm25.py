"""BM25 over stored FTS positions, with transactionally maintained scope statistics."""

from __future__ import annotations

import struct

from app.rag.vector import EvidenceSpace

FORMULA_VERSION = "stored-fts-bm25-v1"
STATS_VERSION = "authorized-docs-chunk-type-v1"

# Frozen on the same-language Train supplement for this candidate.
PARAMETERS = {
    EvidenceSpace.NARRATIVE: (0.8, 0.9),
    EvidenceSpace.TABLE: (0.6, 0.0),
}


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


# Summary and term lookups share the exact scope of the independent FTS filter.
# Read them in the ranking statement so every score uses the same MVCC snapshot.
# Feed the matched IDs to the projection lookup as one array. A regular join
# lets the planner evaluate JSON term lookups across the whole projection first.
RANK_SQL = """
WITH corpus AS (
    SELECT sum(frequency)::double precision AS n,
           sum(total_length)::double precision / nullif(sum(frequency), 0) AS avgdl
    FROM fts.bm25_stats_v1
    WHERE doc_id = ANY(CAST(:docs AS uuid[])) AND chunk_type = ANY(CAST(:types AS varchar[]))
      AND lexeme = ''
), idf AS MATERIALIZED (
    SELECT lexeme, ln(1 + (corpus.n - sum(frequency) + 0.5) / (sum(frequency) + 0.5)) AS weight
    FROM fts.bm25_stats_v1 CROSS JOIN corpus
    WHERE doc_id = ANY(CAST(:docs AS uuid[])) AND chunk_type = ANY(CAST(:types AS varchar[]))
      AND lexeme = ANY(CAST(:terms AS text[]))
    GROUP BY lexeme, corpus.n
), matched AS MATERIALIZED (
    SELECT chunks.chunk_id
    FROM public.chunks
    WHERE chunks.doc_id = ANY(CAST(:docs AS uuid[]))
      AND chunks.chunk_type = ANY(CAST(:types AS varchar[]))
      AND chunks.content_tsv @@ {tsq}
      {candidate_filter}
), scores AS (
    SELECT document.chunk_id,
           sum(idf.weight * term.tf * (:k1 + 1)
               / (term.tf + :k1 * (1 - :b + :b * document.dl / nullif(corpus.avgdl, 0)))
               ORDER BY idf.lexeme COLLATE "C") AS score
    FROM fts.bm25_chunk_v1 document
    CROSS JOIN corpus CROSS JOIN idf
    CROSS JOIN LATERAL (SELECT CAST(document.tf ->> idf.lexeme AS integer) AS tf) term
    WHERE document.chunk_id = ANY (ARRAY(SELECT chunk_id FROM matched))
      AND document.tf ? idf.lexeme
    GROUP BY document.chunk_id
), ranked AS (
    SELECT matched.chunk_id, scores.score
    FROM matched LEFT JOIN scores USING (chunk_id)
    ORDER BY scores.score DESC NULLS FIRST, matched.chunk_id ASC
    LIMIT :limit
)
SELECT ranked.chunk_id, chunks.text, ranked.score
FROM ranked JOIN public.chunks USING (chunk_id)
ORDER BY ranked.score DESC NULLS FIRST, ranked.chunk_id ASC
"""
