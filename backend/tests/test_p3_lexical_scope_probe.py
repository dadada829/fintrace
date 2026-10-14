"""文档边界实验不扩大范围、不裁掉候选，三次往返保留原过滤绑定。"""

import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_scope_probe as probe


@pytest.mark.parametrize("space,limit", [("narrative", 40), ("table", 30)])
def test_scope_barrier_applies_only_to_doc_ids_without_limiting_candidates(space, limit):
    item = {"space": space, "docs": [str(UUID(int=1)), str(UUID(int=2))]}
    stmt = probe.statement(item, document_scope=True)
    compiled = stmt.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    inner = sql.split("FROM (SELECT", 1)[1].split(") AS document_chunks", 1)[0]
    assert "chunks.doc_id IN" in inner and "OFFSET" in inner
    assert "chunk_type IN" not in inner and "LIMIT ALL OFFSET" in inner
    assert "document_chunks.chunk_type IN" in sql
    assert "document_chunks.content_tsv @@ CAST(%(prepared_tsquery)s AS tsquery)" in sql
    assert "ts_rank(document_chunks.content_tsv, CAST(%(score_tsquery)s AS tsquery))" in sql
    assert "ORDER BY score DESC, document_chunks.chunk_id ASC" in sql
    assert sorted(compiled.params["doc_id_1"]) == [UUID(int=1), UUID(int=2)]
    assert stmt._limit_clause.value == limit
    assert stmt.get_final_froms()[0].element._offset_clause.value == 0
    assert stmt.get_final_froms()[0].element._limit_clause is None


@pytest.mark.parametrize("arm", probe.ARMS[1:])
async def test_three_round_trips_preserve_original_filter_and_restore(arm):
    calls = []
    original = "'profit' & '2025' | 'profit'"

    async def execute(stmt, params=None):
        calls.append((str(stmt), params))
        if "current_setting" in str(stmt):
            return SimpleNamespace(
                one=lambda: ("force_generic_plan", "force_custom_plan", original)
            )
        return SimpleNamespace(all=lambda: [])

    item = {"query": "profit 2025", "space": "narrative", "docs": [str(UUID(int=1))]}
    await probe.rows(SimpleNamespace(execute=execute), item, arm)
    assert len(calls) == 3
    assert calls[0][1] == {"query": "profit 2025"}
    assert calls[1][1] == {"prepared_tsquery": original, "score_tsquery": "'2025' | 'profit'"}
    assert calls[2][1] == {"previous_mode": "force_generic_plan"}


def test_empty_scope_rejected_before_sql():
    with pytest.raises(ValueError, match="empty_document_scope"):
        probe.statement({"space": "narrative", "docs": []}, document_scope=True)


async def test_absorbed_filter_removes_numeric_only_from_filter_but_preserves_score():
    calls = []

    async def execute(stmt, params=None):
        calls.append(params)
        if "current_setting" in str(stmt):
            return SimpleNamespace(
                one=lambda: ("auto", "force_custom_plan", "'profit' & '2025' | 'profit'")
            )
        return SimpleNamespace(all=lambda: [])

    await probe.rows(
        SimpleNamespace(execute=execute),
        {"query": "profit 2025", "space": "table", "docs": [str(UUID(int=1))]},
        "absorbed_filter",
    )
    assert calls[1] == {"prepared_tsquery": "'profit'", "score_tsquery": "'2025' | 'profit'"}
