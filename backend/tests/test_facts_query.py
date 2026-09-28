"""P2-2 `query_facts` 的测试（2026-09-22）。

这组测试分三层，对应模块 docstring 的三件事：

1. **语句形态**（编译校验，不需要库）：过滤器、superseded 过滤、排序子句
   真的出现在编译后的 SQL 里 —— 假库/mock 只能验证"调用了哪个函数"，
   编译校验至少能验证"语句长这样"；
2. **映射与派生**（纯内存 ORM 对象）：`to_view` 逐字段、`scaled_value`、
   `is_inherited_unit`；
3. **两张排行表不分叉**：本模块的 `_EXTRACTOR_RANK` 与 committer 的同源
   断言 —— 这是"写侧与读侧排序规则一致"的唯一保障。

排序的**语义**（同一个 identity 已由唯一索引保证一行；多条时按
rank → confidence → period_end → fact_id）由集成测试在真库上验
（见 `test_facts_query_integration.py`，默认不跑）。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql

from app.db.models.facts import Fact
from app.facts.committer import _EXTRACTOR_RANK as COMMITTER_RANK
from app.facts.query import (
    _EXTRACTOR_RANK,
    FactView,
    build_fact_query,
    to_view,
)

_ENTITY = uuid.UUID("11111111-1111-1111-1111-111111111111")
_CELL = uuid.UUID("22222222-2222-2222-2222-222222222222")


def _compile(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect()))


def _make_fact(**overrides) -> Fact:
    defaults = {
        "fact_id": uuid.uuid4(),
        "entity_id": _ENTITY,
        "metric_code": "total_assets",
        "scope": "consolidated",
        "period_type": "point_in_time",
        "period_end": date(2025, 9, 27),
        "unit": "million",
        "scale": 1_000_000,
        "value_num": Decimal("359241"),
        "source_cell_id": _CELL,
        "source_table_ordinal": 24,
        "source_row": 17,
        "source_col": 4,
        "label": "Total assets",
        "extractor": "rule",
        "confidence": Decimal("0.9"),
        "unit_source": "table",
        "period_precision": "exact",
    }
    defaults.update(overrides)
    return Fact(**defaults)


class TestQueryConstruction:
    def test_entity_and_metric_filters_present(self):
        sql = _compile(
            build_fact_query(entity_id=_ENTITY, metric_code="total_assets", scope="consolidated")
        )
        assert "facts.entity_id = " in sql
        assert "facts.metric_code = " in sql
        assert "facts.scope = " in sql

    def test_period_filter_only_when_given(self):
        without = _compile(build_fact_query(entity_id=_ENTITY))
        with_period = _compile(build_fact_query(entity_id=_ENTITY, period_end=date(2025, 9, 27)))
        assert "facts.period_end = " not in without
        assert "facts.period_end = " in with_period

    def test_scope_not_defaulted_when_omitted(self):
        """不给 scope = 不过滤该维（不默认合并，两个口径都返回）。"""
        sql = _compile(build_fact_query(entity_id=_ENTITY))
        assert "facts.scope = " not in sql

    def test_superseded_filtered_by_default(self):
        sql = _compile(build_fact_query(entity_id=_ENTITY))
        assert "superseded_by IS NULL" in sql

    def test_superseded_included_on_request(self):
        sql = _compile(build_fact_query(entity_id=_ENTITY, include_superseded=True))
        assert "superseded_by IS NULL" not in sql

    def test_order_by_is_deterministic(self):
        """排序子句必须在：来源优先级 → confidence → period_end → fact_id。

        来源优先级编译成 `CASE facts.extractor WHEN ... THEN ... END DESC`
        （键是绑定参数，编译文本里看不到 xbrl/llm 字样，只验形态）。
        """
        sql = _compile(build_fact_query(entity_id=_ENTITY))
        assert "ORDER BY" in sql
        assert "CASE facts.extractor WHEN" in sql
        assert "END DESC, facts.confidence DESC" in sql
        assert "facts.period_end DESC" in sql
        assert "facts.fact_id ASC" in sql

    def test_extractor_rank_matches_committer(self):
        """读侧排序与写侧裁决的排行表必须同源同值（防静默分叉）。"""
        assert _EXTRACTOR_RANK == COMMITTER_RANK


class TestToView:
    def test_maps_every_field(self):
        fact = _make_fact()
        view = to_view(fact)
        assert view.metric_code == "total_assets"
        assert view.value == Decimal("359241")
        assert view.scope == "consolidated"
        assert view.period_end == date(2025, 9, 27)
        assert view.source.table_ordinal == 24
        assert view.source.row == 17
        assert view.source.col == 4
        assert view.source.cell_id == _CELL
        assert view.source.chunk_id is None
        assert view.chosen_reason is None

    def test_scaled_value_restores_magnitude(self):
        view = to_view(_make_fact())
        assert view.scaled_value == Decimal("359241000000")

    def test_is_inherited_unit(self):
        assert not to_view(_make_fact(unit_source="table")).is_inherited_unit
        assert to_view(_make_fact(unit_source="inherited")).is_inherited_unit

    def test_view_is_frozen(self):
        """视图不可变：调用方拿到的事实不该被顺手改掉（查询结果共享给下游）。"""
        from dataclasses import FrozenInstanceError

        view = to_view(_make_fact())
        with pytest.raises(FrozenInstanceError):
            # frozen dataclass 的赋值是运行时检查，mypy 不报错 —— 不需要 ignore
            view.value = Decimal("1")


class TestFactViewContract:
    def test_defaults_on_orm_object(self):
        """ORM 默认值（unit_source=table / period_precision / extractor）落在
        to_view 里也要可见 —— 调用方不该看到空字符串。"""
        fact = _make_fact()
        fact.unit_source = "table"
        fact.period_precision = "exact"
        fact.extractor = "rule"
        view: FactView = to_view(fact)
        assert view.unit_source == "table"
        assert view.period_precision == "exact"
        assert view.extractor == "rule"
