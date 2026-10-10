"""Facts Committer 权威度兜底的单测（不需要数据库）。

只测 `_existing_rank`：库内事实的 `extractor` / `source_authority` /
`source_format` 是**落库字符串**，可能落在映射表外。修复前第三项写成
`EXTRACTOR_RANK[existing.extractor]`，一条脏历史行就让 KeyError 逃成 500，
整条摄取流水线跟着挂。

直接用 ORM 的 `Fact`（未 flush 的实例）而不是 `FactView`：`_existing_rank`
的入参就是 `session.execute(...)` 读回来的 `Fact`，用视图对象测会绕过
"这些字段是裸字符串"这个前提。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from app.db.models.facts import Fact
from app.facts.committer import _existing_rank


def _fact(**overrides: object) -> Fact:
    fact = Fact(
        fact_id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        metric_code="total_revenue",
        scope="consolidated",
        period_type="duration",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        unit="元",
        scale=1,
        currency="CNY",
        value_num=Decimal("100"),
        label="",
        extractor="rule",
        confidence=Decimal("1"),
        unit_source="table",
        period_precision="exact",
        xbrl_agreement="no_data",
        source_table_ordinal=1,
        source_row=1,
        source_col=1,
        source_authority="statement",
        source_format="html_table",
    )
    for key, value in overrides.items():
        setattr(fact, key, value)
    return fact


class TestExistingRankFallback:
    def test_known_extractor_keeps_its_rank(self) -> None:
        assert _existing_rank(_fact(extractor="rule"))[2] == 2
        assert _existing_rank(_fact(extractor="xbrl"))[2] == 3
        assert _existing_rank(_fact(extractor="llm"))[2] == 1

    def test_unknown_extractor_falls_back_to_lowest_rank(self) -> None:
        # 修复前这里抛 KeyError
        assert _existing_rank(_fact(extractor="some_future_extractor"))[2] == 0

    def test_unknown_authority_and_format_also_fall_back(self) -> None:
        rank = _existing_rank(_fact(source_authority="mystery", source_format="mystery"))
        assert rank == (0, 0, 2)

    def test_xbrl_extractor_gets_authority_boost(self) -> None:
        assert _existing_rank(_fact(extractor="xbrl"))[0] == 4
