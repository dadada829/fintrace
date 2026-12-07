"""P3 Lexical 通道单测（v1.3 方案 §八 / ADR-0030 §3）：不连库。

钉死：分支组合规则（正文/数字/双支/均空）、空支不触库、SQL 骨架只含
本模块常量与 :query 绑定点（无拼接面）、语句编译形状、入参校验。
"""

from __future__ import annotations

import struct
import uuid
from typing import cast

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from app.facts.metric_dict import by_code
from app.rag.lexical import (
    JIEBA_CONFIG,
    LEXICAL_RULE_VERSION,
    NORM_FUNCTION,
    build_candidate_tsquery,
    build_lexical_stmt,
    build_tsquery,
    channel_name,
    matches_statement_label,
    retrieve_lexical_channel,
)
from app.rag.vector import EvidenceSpace

_DOC = uuid.uuid4()


@pytest.mark.parametrize(
    ("label", "matches"),
    [
        ("Net Income (Loss)", True),
        ("Net Income (Loss) Attributable to Parent", False),
        ("Net Income (Loss) Per Share", False),
    ],
)
def test_statement_net_income_label(label: str, matches: bool) -> None:
    metric = by_code("net_income")
    assert metric is not None
    assert matches_statement_label(metric, label) is matches


def tsquery_binary(*words: str) -> bytes:
    """PG tsquerysend fixture with one OR node between each operand."""
    if not words:
        return bytes(4)
    return (
        struct.pack("!I", 2 * len(words) - 1)
        + b"\x02\x02" * (len(words) - 1)
        + b"".join(b"\x01\0\0" + word.encode() + b"\0" for word in words)
    )


class TestBranchCombination:
    def test_text_only_query(self) -> None:
        has_jieba, has_numeric, tsq = build_tsquery("营业收入为什么下降")
        assert has_jieba is True and has_numeric is False
        assert tsq is not None
        assert JIEBA_CONFIG in tsq
        assert NORM_FUNCTION not in tsq

    def test_numeric_only_query(self) -> None:
        has_jieba, has_numeric, tsq = build_tsquery("416,161")
        assert has_jieba is False and has_numeric is True
        assert tsq is not None
        assert NORM_FUNCTION in tsq

    def test_both_branches_and_combined(self) -> None:
        has_jieba, has_numeric, tsq = build_tsquery("营业收入 416,161")
        assert has_jieba is True and has_numeric is True
        assert tsq is not None
        assert " && " in tsq
        assert tsq.count("plainto_tsquery") == 2

    def test_punctuation_only_short_circuits(self) -> None:
        for query in ("。。。", "！！！", "   ", "", "，、；"):
            has_jieba, has_numeric, tsq = build_tsquery(query)
            assert (has_jieba, has_numeric, tsq) == (False, False, None)

    def test_query_value_never_in_skeleton(self) -> None:
        # 骨架里只允许出现 :query 绑定点与模块常量；用户输入值不进 SQL 文本
        _j, _n, tsq = build_tsquery("贵州茅台 2024")
        assert tsq is not None
        assert ":" in tsq and "贵州茅台" not in tsq


class TestCandidateUnion:
    def test_query_skeleton_and_version_golden(self) -> None:
        assert LEXICAL_RULE_VERSION == "v3_strict_union_any_text"
        assert build_candidate_tsquery("营业收入 2024") == (
            True,
            True,
            "(((plainto_tsquery('public.jiebacfg'::regconfig, :query)) && "
            "(plainto_tsquery('pg_catalog.simple'::regconfig, "
            "fts.ft_norm_numbers_v1(:query)))) || "
            "(replace(plainto_tsquery('public.jiebacfg'::regconfig, :query)::text, "
            "' & ', ' | ')::tsquery))",
        )

    @pytest.mark.parametrize("query", ["416,161", "!?!", ""])
    def test_numeric_and_empty_queries_keep_original_contract(self, query: str) -> None:
        assert build_candidate_tsquery(query) == build_tsquery(query)

    @pytest.mark.asyncio
    async def test_nonempty_strict_scope_cannot_suppress_text_union(self) -> None:
        from types import SimpleNamespace

        # 此 stub 仅钉控制流，实际招商银行失败原文另由实库探针验证。
        rows = [
            SimpleNamespace(
                chunk_id=uuid.uuid4(), text="strict result", score=0.2, restored_mode="auto"
            ),
            SimpleNamespace(
                chunk_id=uuid.uuid4(), text="partial text result", score=0.1, restored_mode="auto"
            ),
        ]

        class Session:
            calls = 0

            async def execute(self, statement, params=None):
                if "current_setting('plan_cache_mode')" in str(statement):
                    sql = str(statement)
                    assert " || " in sql and "replace(plainto_tsquery" in sql
                    assert params == {"query": "source disclosure"}
                    return SimpleNamespace(
                        one=lambda: (
                            "auto",
                            "force_custom_plan",
                            "'source' & 'disclosure' | 'source' | 'disclosure'",
                            tsquery_binary("source", "disclosure", "source", "disclosure"),
                        )
                    )
                if "set_config('plan_cache_mode'" in str(statement):
                    return SimpleNamespace(scalar_one=lambda: "auto")
                self.calls += 1
                sql = str(statement.compile(dialect=postgresql.dialect()))
                assert "chunks.doc_id = ANY" in sql and "chunks.chunk_type = ANY" in sql
                assert params == {
                    "previous_mode": "auto",
                    "prepared_tsquery": "'disclosure' | 'source'",
                    "terms": ["disclosure", "source"],
                }
                return SimpleNamespace(all=lambda: rows)

        session = Session()
        result = await retrieve_lexical_channel(
            cast("AsyncSession", session),
            "source disclosure",
            allowed_doc_ids={_DOC},
            space=EvidenceSpace.NARRATIVE,
            limit=2,
        )
        assert session.calls == 1 and result.returned == result.requested == 2
        assert [r.chunk_id for r in result.candidates] == [r.chunk_id for r in rows]


class TestStatementShape:
    @pytest.mark.parametrize("query", ["scoreprobe", "416161", "scoreprobe 416161"])
    def test_rank_is_exported_as_named_result_column(self, query: str) -> None:
        _, _, tsq = build_tsquery(query)
        assert tsq is not None
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC}, space=EvidenceSpace.NARRATIVE, limit=10, tsq=tsq
        )
        # SQL 中有 AS score 并不保证 ORM 返回 row.score；消费契约需要结果元数据。
        assert list(stmt.selected_columns.keys()) == ["chunk_id", "text", "score"]

    def test_filters_and_order_in_compiled_sql(self) -> None:
        _j, _n, tsq = build_tsquery("营业收入 416,161")
        assert tsq is not None
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC}, space=EvidenceSpace.NARRATIVE, limit=10, tsq=tsq
        )
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "chunks.doc_id = ANY" in sql
        assert "chunks.chunk_type = ANY" in sql
        assert "@@" in sql
        assert "ts_rank" not in sql and "fts.bm25_stats_v1" in sql
        assert "ORDER BY" in sql

    def test_table_space_uses_row_and_intro(self) -> None:
        _j, _n, tsq = build_tsquery("营业收入")
        assert tsq is not None
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC}, space=EvidenceSpace.TABLE, limit=10, tsq=tsq
        )
        assert stmt.compile(dialect=postgresql.dialect()).params["types"] == ["row", "intro"]

    def test_statement_candidates_are_filtered_before_bm25_ranking(self) -> None:
        _, _, tsq = build_tsquery("Total liabilities")
        assert tsq is not None
        candidate_id = uuid.uuid4()
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC},
            space=EvidenceSpace.TABLE,
            limit=10,
            tsq=tsq,
            candidate_ids={candidate_id},
        ).compile(dialect=postgresql.dialect())
        sql = str(stmt)
        assert sql.index("chunks.chunk_id = ANY") < sql.index("), scores AS")
        assert stmt.params["candidates"] == [candidate_id]
        assert stmt.params["docs"] == [_DOC]

    def test_empty_doc_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            build_lexical_stmt(
                allowed_doc_ids=set(), space=EvidenceSpace.NARRATIVE, limit=10, tsq=":x"
            )


class TestRetrieveGuards:
    @pytest.mark.asyncio
    async def test_empty_branches_do_not_touch_db(self) -> None:
        result = await retrieve_lexical_channel(
            cast("AsyncSession", None),  # 两支均空必须在触库前返回
            "。。。",
            allowed_doc_ids={_DOC},
            space=EvidenceSpace.NARRATIVE,
            limit=10,
        )
        assert result.candidates == ()
        assert result.returned == 0
        assert result.jieba_branch is False and result.numeric_branch is False
        assert result.shortfall_reason is None  # 空输入不是缺额

    @pytest.mark.asyncio
    async def test_bad_limit_rejected(self) -> None:
        with pytest.raises(ValueError, match="limit"):
            await retrieve_lexical_channel(
                cast("AsyncSession", None),
                "营业收入",
                allowed_doc_ids={_DOC},
                space=EvidenceSpace.NARRATIVE,
                limit=0,
            )


class TestChannelVocabulary:
    def test_channel_names_frozen(self) -> None:
        assert channel_name(EvidenceSpace.NARRATIVE) == "narrative_lexical"
        assert channel_name(EvidenceSpace.TABLE) == "table_lexical"


class TestDefaultLimitIsPerSpace:
    """默认召回数必须按空间取，不能对所有空间都用一个数。

    修复前 `retrieve_lexical_channel(limit=40)` 是写死的默认值，table 空间被多
    召 10 条——与 `fanout.DEFAULT_LIMITS` 的编排表不一致，单路直调与四路编排的
    `requested` 对不上，缺额诊断（`returned < requested`）跟着失真。
    """

    @pytest.mark.asyncio
    async def test_table_space_defaults_to_table_limit(self) -> None:
        from app.rag.models import TABLE_DEFAULT_LIMIT
        from app.rag.vector import EvidenceSpace

        # 纯标点查询让 build_tsquery 返回 None，函数在触库前就带着 requested 返回
        result = await retrieve_lexical_channel(
            None,  # type: ignore[arg-type]
            "。。。",
            allowed_doc_ids={uuid.uuid4()},
            space=EvidenceSpace.TABLE,
        )
        assert result.requested == TABLE_DEFAULT_LIMIT

    @pytest.mark.asyncio
    async def test_narrative_space_defaults_to_narrative_limit(self) -> None:
        from app.rag.models import NARRATIVE_DEFAULT_LIMIT
        from app.rag.vector import EvidenceSpace

        result = await retrieve_lexical_channel(
            None,  # type: ignore[arg-type]
            "。。。",
            allowed_doc_ids={uuid.uuid4()},
            space=EvidenceSpace.NARRATIVE,
        )
        assert result.requested == NARRATIVE_DEFAULT_LIMIT

    def test_fanout_table_matches_single_channel_default(self) -> None:
        from app.rag.fanout import DEFAULT_LIMITS
        from app.rag.models import TABLE_DEFAULT_LIMIT

        assert DEFAULT_LIMITS["table_lexical"] == TABLE_DEFAULT_LIMIT
        assert DEFAULT_LIMITS["table_vector"] == TABLE_DEFAULT_LIMIT
        assert DEFAULT_LIMITS["narrative_lexical"] != TABLE_DEFAULT_LIMIT


@pytest.mark.parametrize(
    ("metric", "label", "valid"),
    [
        ("total_revenue", "其中：营业收入", True),
        ("total_revenue", "其中:营业收入", True),
        ("cost_of_revenue", "其中：营业成本", True),
        ("cost_of_revenue", "其中:营业成本", True),
        ("total_revenue", "其中：营业外收入", False),
        ("total_revenue", "其中：营业总收入", False),
        ("total_revenue", "其中：其他业务收入", False),
        ("total_revenue", "其中：营业收入（其他业务）", False),
        ("cost_of_revenue", "其中：营业总成本", False),
        ("cost_of_revenue", "其中：营业成本（其他业务）", False),
        ("cost_of_revenue", "其中：营业收入", False),
    ],
)
def test_exact_income_labels_with_of_which_prefix(metric, label, valid):
    from app.facts.metric_dict import by_code
    from app.rag.lexical import matches_statement_label

    definition = by_code(metric)
    assert definition is not None
    assert matches_statement_label(definition, label) is valid
