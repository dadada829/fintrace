"""事实写入与评测共用的权威度排序测试。"""

from decimal import Decimal

from app.facts.authority import candidate_order_key
from app.facts.models import FactCandidate


def _candidate(
    *,
    authority: str,
    table: int,
    cell: tuple[int, int],
) -> FactCandidate:
    return FactCandidate(
        metric_code="total_assets",
        value=Decimal(table),
        source_table_ordinal=table,
        source_cell=cell,
        source_authority=authority,
        source_format="html_table",
    )


def test_higher_authority_precedes_earlier_table_and_input_order() -> None:
    """表序号靠前的 MD&A 不应盖过较晚出现的审计主表。"""
    mda = _candidate(authority="mda", table=1, cell=(2, 1))
    statement = _candidate(authority="statement", table=8, cell=(4, 2))

    assert sorted([mda, statement], key=candidate_order_key) == [statement, mda]
    assert sorted([statement, mda], key=candidate_order_key) == [statement, mda]


def test_same_authority_uses_source_coordinates_as_stable_tiebreaker() -> None:
    """同权威时按表/行/列确定顺序，避免输入顺序导致不稳定。"""
    later = _candidate(authority="statement", table=8, cell=(4, 2))
    earlier = _candidate(authority="statement", table=3, cell=(7, 1))

    assert sorted([later, earlier], key=candidate_order_key) == [earlier, later]
