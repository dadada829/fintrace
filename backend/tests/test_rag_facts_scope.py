"""P3 Facts 范围查询单测：SQL 形状与范围语义（v1.3 方案 F-01）。

不连库：只编译语句、断言结构（内连接链、doc_id IN、superseded 过滤、
排序键）。真库执行留给 `test_rag_facts_scope_integration.py`。
"""

from __future__ import annotations

import time
import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql

from app.errors import ErrorCode, RetrievalBudgetExhaustedError
from app.facts.query import FactSource, FactView
from app.rag.facts_scope import (
    ScopedFactView,
    build_scoped_fact_query,
    query_facts_scoped,
)


def _compile(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


class TestScopedFactQuery:
    def test_scope_join_chain_present(self) -> None:
        stmt = build_scoped_fact_query(allowed_doc_ids=frozenset({uuid.uuid4()}))
        sql = _compile(stmt)
        assert "table_cells" in sql
        assert "tables" in sql
        assert "documents" in sql
        assert "doc_id IN" in sql

    def test_superseded_filtered_by_default(self) -> None:
        stmt = build_scoped_fact_query(allowed_doc_ids=frozenset({uuid.uuid4()}))
        assert "superseded_by IS NULL" in _compile(stmt)
        stmt2 = build_scoped_fact_query(
            allowed_doc_ids=frozenset({uuid.uuid4()}), include_superseded=True
        )
        assert "superseded_by IS NULL" not in _compile(stmt2)

    def test_selected_columns_include_doc_id_and_hash(self) -> None:
        stmt = build_scoped_fact_query(allowed_doc_ids=frozenset({uuid.uuid4()}))
        names = {col.name for col in stmt.selected_columns}
        assert {"doc_id", "file_hash"} <= names

    def test_ordering_matches_p2_read_side(self) -> None:
        stmt = build_scoped_fact_query(allowed_doc_ids=frozenset({uuid.uuid4()}))
        sql = _compile(stmt)
        # ORDER BY 的每个键都是一个逗号分段（CASE 内无逗号），逐位钉死顺序
        order = sql[sql.index("ORDER BY") + len("ORDER BY") :]
        parts = [part for part in order.split(",") if part.strip()]
        assert "source_authority" in parts[0]  # 权威度
        assert "source_format" in parts[1]  # 格式
        assert "extractor" in parts[2]  # 抽取器
        assert "confidence" in parts[3]  # 置信度
        assert "period_end" in parts[4]  # 期末倒序
        assert "fact_id" in parts[5]  # 兜底确定性
        assert parts[4].strip().endswith("DESC")  # period_end 倒序
        assert parts[5].strip().endswith("ASC")  # fact_id 正序

    def test_empty_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            build_scoped_fact_query(allowed_doc_ids=frozenset())

    def test_filters_passthrough(self) -> None:
        stmt = build_scoped_fact_query(
            allowed_doc_ids=frozenset({uuid.uuid4(), uuid.uuid4()}),
            entity_id=uuid.uuid4(),
            metric_code="total_revenue",
            period_end=date(2024, 12, 31),
            scope="consolidated",
            period_type="duration",
            currency="CNY",
        )
        sql = _compile(stmt)
        for token in (
            "total_revenue",
            "consolidated",
            "duration",
            "CNY",
            "2024-12-31",
        ):
            assert token in sql


class TestScopedFactView:
    def test_identity_includes_full_scope(self) -> None:
        entity = uuid.uuid4()
        view = FactView(
            fact_id=uuid.uuid4(),
            entity_id=entity,
            metric_code="total_revenue",
            scope="consolidated",
            period_type="duration",
            period_end=date(2024, 12, 31),
            period_start=date(2024, 1, 1),
            unit="元",
            scale=1,
            currency="CNY",
            value=Decimal("100"),
            label="",
            extractor="rule",
            confidence=Decimal("1"),
            unit_source="table",
            period_precision="exact",
            xbrl_agreement="no_data",
            source=FactSource(1, 2, 3, uuid.uuid4(), None),
            chosen_reason=None,
        )
        scoped = ScopedFactView(fact=view, doc_id=uuid.uuid4(), file_hash="f" * 64)
        identity = scoped.identity()
        assert identity[0] == entity
        assert identity[1] == "total_revenue"
        assert identity[2] == "consolidated"
        assert identity[5] == date(2024, 12, 31)
        assert scoped.scaled_value == Decimal("100")


class _RecordingSession:
    """最小 AsyncSession 替身：任何 execute 都说明"查询真的发起了"。"""

    def __init__(self) -> None:
        self.executed = 0

    async def execute(self, _stmt):
        self.executed += 1
        raise AssertionError("预算已尽时不应发起任何查询")


class TestProbeBudgetGuard:
    """ADR-0013 子预算守卫：预算尽了要**显式超时**，不能静默返回空。

    空结果会被 `decide_route` 解释成"库里没有这个事实"，产出合法的
    `insufficient` 200——一次超时就伪装成了一次业务结论。
    """

    @pytest.mark.asyncio
    async def test_exhausted_deadline_raises_before_any_query(self) -> None:
        session = _RecordingSession()
        with pytest.raises(RetrievalBudgetExhaustedError) as excinfo:
            await query_facts_scoped(
                session,  # type: ignore[arg-type]
                allowed_doc_ids=frozenset({uuid.uuid4()}),
                deadline_monotonic=time.monotonic() - 1.0,
            )
        assert session.executed == 0
        assert excinfo.value.error_code is ErrorCode.REQUEST_TIMEOUT
        assert excinfo.value.retryable is True

    @pytest.mark.asyncio
    async def test_none_deadline_keeps_old_behaviour(self) -> None:
        # 不传 deadline 的调用方（单测/探针）行为不变：查询照常发起
        session = _RecordingSession()
        with pytest.raises(AssertionError, match="不应发起任何查询"):
            await query_facts_scoped(
                session,  # type: ignore[arg-type]
                allowed_doc_ids=frozenset({uuid.uuid4()}),
                deadline_monotonic=None,
            )
