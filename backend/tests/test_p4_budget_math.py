"""预算账本数学（ADR-0034 D2）的单元测试。

覆盖 outstanding = R - S - L、available = limits - spent - reserved、
多维原子性语义（任一维度不足整体失败）、重复结算/超额/冲突报错。
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.db.models.runs import BudgetDimension, LedgerOp
from app.runs.budget import BudgetError, BudgetState, LedgerEntry, parse_limits


def _state(tokens: int = 0, tool_calls: int = 0, replans: int = 0) -> BudgetState:
    return BudgetState(
        limits=parse_limits(
            {"tokens": str(tokens), "tool_calls": str(tool_calls), "replans": str(replans)}
        )
    )


def _entry(
    op: LedgerOp, amount: str, ref: str = "r1", dimension: BudgetDimension = BudgetDimension.TOKENS
) -> LedgerEntry:
    return LedgerEntry(dimension=dimension, op=op, amount=Decimal(amount), ref=ref)


def test_reserve_then_settle_full_usage() -> None:
    state = _state(tokens=1000, tool_calls=10, replans=0)
    state.replay([_entry(LedgerOp.RESERVE, "500")])
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(500)
    assert state.available(BudgetDimension.TOKENS) == Decimal(500)
    state.replay([_entry(LedgerOp.SETTLE, "500")])
    assert state.spent(BudgetDimension.TOKENS) == Decimal(500)
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(0)
    assert state.available(BudgetDimension.TOKENS) == Decimal(500)


def test_settle_partial_then_release_remainder() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    state.replay(
        [
            _entry(LedgerOp.RESERVE, "80"),
            _entry(LedgerOp.SETTLE, "30"),
            _entry(LedgerOp.RELEASE, "50"),
        ]
    )
    assert state.spent(BudgetDimension.TOKENS) == Decimal(30)
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(0)
    assert state.available(BudgetDimension.TOKENS) == Decimal(70)


def test_release_without_send_returns_full_reservation() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    state.replay([_entry(LedgerOp.RESERVE, "80"), _entry(LedgerOp.RELEASE, "80")])
    assert state.spent(BudgetDimension.TOKENS) == Decimal(0)
    assert state.available(BudgetDimension.TOKENS) == Decimal(100)


def test_duplicate_reserve_same_ref_rejected() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    state.apply(_entry(LedgerOp.RESERVE, "10"))
    with pytest.raises(BudgetError):
        state.apply(_entry(LedgerOp.RESERVE, "10"))


def test_settle_over_reservation_rejected() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    state.apply(_entry(LedgerOp.RESERVE, "10"))
    with pytest.raises(BudgetError):
        state.apply(_entry(LedgerOp.SETTLE, "11"))


def test_release_over_outstanding_rejected() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    state.apply(_entry(LedgerOp.RESERVE, "10"))
    state.apply(_entry(LedgerOp.SETTLE, "4"))
    with pytest.raises(BudgetError):
        state.apply(_entry(LedgerOp.RELEASE, "7"))


def test_settle_without_reserve_rejected() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    with pytest.raises(BudgetError):
        state.apply(_entry(LedgerOp.SETTLE, "1"))


def test_can_reserve_multi_dimension_atomic() -> None:
    state = _state(tokens=100, tool_calls=2, replans=0)
    assert state.can_reserve(
        {BudgetDimension.TOKENS: Decimal(60), BudgetDimension.TOOL_CALLS: Decimal(2)}
    )
    # tool_calls 不足 → 整体 False（调用方据此整体回滚，不能部分预留）
    assert not state.can_reserve(
        {BudgetDimension.TOKENS: Decimal(60), BudgetDimension.TOOL_CALLS: Decimal(3)}
    )
    # replans 上限为 0：任何正整数预留都不可
    assert not state.can_reserve({BudgetDimension.REPLANS: Decimal(1)})


def test_negative_amount_rejected() -> None:
    state = _state(tokens=100, tool_calls=0, replans=0)
    with pytest.raises(BudgetError):
        state.apply(_entry(LedgerOp.RESERVE, "-1"))


def test_available_never_negative() -> None:
    state = _state(tokens=10, tool_calls=0, replans=0)
    state.reserve("r1", {BudgetDimension.TOKENS: Decimal(10)})
    assert state.available(BudgetDimension.TOKENS) == Decimal(0)
    with pytest.raises(BudgetError):
        state.reserve("r2", {BudgetDimension.TOKENS: Decimal(1)})


def test_reserve_is_atomic_across_dimensions() -> None:
    state = _state(tokens=10, tool_calls=1, replans=0)
    with pytest.raises(BudgetError):
        # tool_calls 不足 → 整体不落账，tokens 也不预留
        state.reserve(
            "r1", {BudgetDimension.TOKENS: Decimal(5), BudgetDimension.TOOL_CALLS: Decimal(2)}
        )
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(0)
    assert state.reserved(BudgetDimension.TOOL_CALLS) == Decimal(0)
    state.reserve(
        "r1", {BudgetDimension.TOKENS: Decimal(5), BudgetDimension.TOOL_CALLS: Decimal(1)}
    )
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(5)


def test_release_by_ref_frees_all_dimensions() -> None:
    state = _state(tokens=10, tool_calls=2, replans=0)
    state.reserve(
        "r1", {BudgetDimension.TOKENS: Decimal(5), BudgetDimension.TOOL_CALLS: Decimal(1)}
    )
    state.release("r1")
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(0)
    assert state.reserved(BudgetDimension.TOOL_CALLS) == Decimal(0)
    assert state.available(BudgetDimension.TOOL_CALLS) == Decimal(2)


def test_snapshot_is_rebuildable_and_string_valued() -> None:
    state = _state(tokens=100, tool_calls=5, replans=0)
    state.replay([_entry(LedgerOp.RESERVE, "40"), _entry(LedgerOp.SETTLE, "10")])
    snap = state.snapshot()
    assert snap["tokens"] == {
        "limit": "100",
        "spent": "10",
        "reserved": "30",
        "released": "0",
        "available": "60",
    }
    assert snap["tool_calls"]["limit"] == "5"


def test_parse_limits_rejects_fraction_and_negative() -> None:
    with pytest.raises(BudgetError):
        parse_limits({"tokens": "1.5", "tool_calls": "0", "replans": "0"})
    with pytest.raises(BudgetError):
        parse_limits({"tokens": "-1", "tool_calls": "0", "replans": "0"})
    with pytest.raises(BudgetError):
        parse_limits({"tokens": "1", "tool_calls": "0"})  # 缺 replans


def test_parse_limits_rejects_non_canonical_integer_text() -> None:
    """数值相等但文本不规范的形态必须拒绝（v1 只做数值比较，放到 DB CHECK 才炸成 500）。"""
    for bad in ("1.0", "1e3", "1E+3", "Infinity", "NaN", "-0", "+1", " 1", "1 "):
        with pytest.raises(BudgetError):
            parse_limits({"tokens": bad, "tool_calls": "0", "replans": "0"})


def test_parse_limits_accepts_int_for_tests() -> None:
    limits = parse_limits({"tokens": 100, "tool_calls": 3, "replans": 0})
    assert limits[BudgetDimension.TOOL_CALLS] == Decimal(3)
