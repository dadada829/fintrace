"""P3 Lexical 通道单测（v1.3 方案 §八 / ADR-0030 §3）：不连库。

钉死：分支组合规则（正文/数字/双支/均空）、空支不触库、SQL 骨架只含
本模块常量与 :query 绑定点（无拼接面）、语句编译形状、入参校验。
"""

from __future__ import annotations

import uuid
from typing import cast

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.lexical import (
    JIEBA_CONFIG,
    NORM_FUNCTION,
    build_lexical_stmt,
    build_tsquery,
    channel_name,
    retrieve_lexical_channel,
)
from app.rag.vector import EvidenceSpace

_DOC = uuid.uuid4()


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


class TestStatementShape:
    def test_filters_and_order_in_compiled_sql(self) -> None:
        _j, _n, tsq = build_tsquery("营业收入 416,161")
        assert tsq is not None
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC}, space=EvidenceSpace.NARRATIVE, limit=10, tsq=tsq
        )
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "doc_id IN" in sql
        assert "chunk_type IN" in sql
        assert "@@" in sql
        assert "ts_rank" in sql
        assert "ORDER BY" in sql

    def test_table_space_uses_row_and_intro(self) -> None:
        _j, _n, tsq = build_tsquery("营业收入")
        assert tsq is not None
        stmt = build_lexical_stmt(
            allowed_doc_ids={_DOC}, space=EvidenceSpace.TABLE, limit=10, tsq=tsq
        )
        sql = str(
            stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
        )
        assert "'row'" in sql and "'intro'" in sql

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
