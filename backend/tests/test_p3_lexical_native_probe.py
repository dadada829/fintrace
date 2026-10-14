"""单语句候选保留真实 v3/范围/失败契约；实库等价性另由公开只读预检证明。"""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.dialects.postgresql.asyncpg import dialect
from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_native_probe as probe


class Session:
    def __init__(self, error=None, empty=False):
        self.calls, self.error, self.empty = [], error, empty

    async def execute(self, stmt, params):
        self.calls.append((stmt, params))
        if self.error:
            raise self.error
        rows = (
            []
            if self.empty
            else [SimpleNamespace(chunk_id=UUID(int=2), text="actual source", score=0.25)]
        )
        return SimpleNamespace(all=lambda: rows)


@pytest.mark.parametrize(
    "retrieve", [probe.retrieve_native_once, probe.retrieve_scoped_native_once]
)
@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
@pytest.mark.parametrize("empty", [False, True])
async def test_one_execute_preserves_full_channel_metadata_and_shortfall(retrieve, space, empty):
    session = Session(empty=empty)
    result = await retrieve(
        session, "regulatory jurisdictions 2025", allowed_doc_ids=[UUID(int=1)], space=space
    )
    assert len(session.calls) == 1 and session.calls[0][1] == {
        "query": "regulatory jurisdictions 2025"
    }
    assert result.returned == (0 if empty else 1)
    assert result.requested == (40 if space is probe.EvidenceSpace.NARRATIVE else 30)
    assert result.rule_version == "v3_strict_union_any_text"
    assert (
        result.scoring_source == "lexical_ts_rank" and result.jieba_branch and result.numeric_branch
    )
    assert result.shortfall_reason == "lexical_corpus_exhausted"
    if not empty:
        assert result.candidates[0].score == 0.25 and result.candidates[0].text == "actual source"
    sql = str(session.calls[0][0])
    assert "set_config" not in sql and "current_setting" not in sql


@pytest.mark.parametrize(
    "query", ["disclosure", "416,161", "source 416,161", "'quoted' \\ test; DROP TABLE chunks"]
)
@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
def test_bound_query_uses_materialized_native_terms_and_exact_scope_and_order(query, space):
    stmt = probe.native_statement(query, allowed_doc_ids=[UUID(int=1)], space=space, limit=30)
    sql = str(stmt.compile(dialect=dialect()))
    assert query not in sql and "WITH native_query AS MATERIALIZED" in sql
    assert "WITH parsed AS MATERIALIZED" in sql
    assert "chunks JOIN native_query ON true" in sql
    assert "chunks.doc_id IN" in sql and "chunks.chunk_type IN" in sql
    assert "chunks.content_tsv @@ native_query.filter_tsquery" in sql
    assert "ts_rank(chunks.content_tsv, native_query.score_tsquery)" in sql
    assert "ORDER BY score DESC, chunks.chunk_id ASC" in sql and "LIMIT" in sql
    assert list(stmt.selected_columns.keys()) == ["chunk_id", "text", "score"]
    if query == "416,161":
        assert "SELECT parsed.original AS filter_tsquery, (parsed.original) AS score_tsquery" in sql
        assert "to_tsvector" not in sql and "fts.ft_norm_numbers_v1" in sql
    else:
        assert "SELECT DISTINCT term" in sql and "quote_literal(term)" in sql
        assert "CAST(parsed.original AS text) ~ '[:!<>]'" in sql
        assert "replace(plainto_tsquery" in sql and " || " in sql


@pytest.mark.parametrize("query", ["", "   ", "...", "。。。"])
@pytest.mark.parametrize(
    "retrieve", [probe.retrieve_native_once, probe.retrieve_scoped_native_once]
)
async def test_empty_queries_never_execute_or_request_full_scope(retrieve, query):
    session = Session()
    result = await retrieve(session, query, allowed_doc_ids=[], space=probe.EvidenceSpace.NARRATIVE)
    assert result.returned == 0 and result.shortfall_reason is None
    assert session.calls == [] and not result.jieba_branch and not result.numeric_branch


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
@pytest.mark.parametrize(
    "retrieve", [probe.retrieve_native_once, probe.retrieve_scoped_native_once]
)
async def test_invalid_limit_rejected_before_sql(retrieve, limit):
    session = Session()
    with pytest.raises(ValueError):
        await retrieve(
            session,
            "source",
            allowed_doc_ids=[UUID(int=1)],
            space=probe.EvidenceSpace.NARRATIVE,
            limit=limit,
        )
    assert session.calls == []


@pytest.mark.parametrize(
    "retrieve", [probe.retrieve_native_once, probe.retrieve_scoped_native_once]
)
async def test_empty_documents_never_widen_scope(retrieve):
    session = Session()
    with pytest.raises(ValueError, match="allowed_doc_ids"):
        await retrieve(session, "source", allowed_doc_ids=[], space=probe.EvidenceSpace.NARRATIVE)
    assert session.calls == []


@pytest.mark.parametrize(
    "error",
    [
        DBAPIError("fixture", {}, ValueError("fixture")),
        asyncio.CancelledError(),
        RuntimeError("fixture"),
    ],
)
@pytest.mark.parametrize(
    "retrieve", [probe.retrieve_native_once, probe.retrieve_scoped_native_once]
)
async def test_failure_or_cancellation_propagates_without_any_cleanup_sql(retrieve, error):
    session = Session(error=error)
    with pytest.raises(type(error)) as caught:
        await retrieve(
            session, "source", allowed_doc_ids=[UUID(int=1)], space=probe.EvidenceSpace.TABLE
        )
    assert caught.value is error and len(session.calls) == 1


@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
def test_scoped_materialization_keeps_matching_outside_the_scope_cte(space):
    query = "actual '; DROP TABLE chunks; -- 2025"
    stmt = probe.scoped_native_statement(
        query, allowed_doc_ids=[UUID(int=1)], space=space, limit=30
    )
    sql = str(stmt.compile(dialect=dialect()))
    assert query not in sql and "scoped_chunks AS MATERIALIZED" in sql
    scoped_sql = sql.split("scoped_chunks AS MATERIALIZED", 1)[1].split("),", 1)[0]
    assert "chunks.doc_id IN" in scoped_sql and "chunks.chunk_type IN" in scoped_sql
    assert "@@" not in scoped_sql and "LIMIT" not in scoped_sql
    assert "scoped_chunks.content_tsv @@ native_query.filter_tsquery" in sql
    assert "ts_rank(scoped_chunks.content_tsv, native_query.score_tsquery)" in sql
    assert "ORDER BY score DESC, scoped_chunks.chunk_id ASC" in sql
    assert list(stmt.selected_columns.keys()) == ["chunk_id", "text", "score"]
