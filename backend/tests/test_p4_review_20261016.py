"""2026-10-16 P4 复审：规范化、预算原子性和冻结参数的失败样例。"""

from __future__ import annotations

import copy
import uuid
from decimal import Decimal, localcontext

import pytest
from pydantic import ValidationError as SchemaError

from app.api.schemas.runs import CreateRunRequest
from app.db.models.runs import BudgetDimension as D
from app.db.models.runs import LedgerOp
from app.runs.budget import BudgetError, BudgetState, LedgerEntry, parse_limits
from app.runs.canonical import CanonicalizationError, prepare_canonical_args
from app.runs.worker import _frozen_params


@pytest.mark.parametrize("raw", ["１２", "١٢", "²", "①"])
def test_budget_text_rejects_non_ascii_digits(raw) -> None:
    limits = {"tokens": raw, "tool_calls": "1", "replans": "0"}
    with pytest.raises(BudgetError):
        parse_limits(limits)
    with pytest.raises(SchemaError):
        CreateRunRequest.model_validate(
            {
                "plan": [{"logical_step_id": "s", "operation": "fake.noop@1"}],
                "budget_limits": limits,
            }
        )


@pytest.mark.parametrize("precision", [6, 28])
def test_decimal_canonicalization_keeps_every_digit(precision) -> None:
    value = Decimal("1234567890123456789012345678.12345678901234567890")
    with localcontext() as context:
        context.prec = precision
        storable, _, digest = prepare_canonical_args({"amount": value})
    assert storable == {"amount": "1234567890123456789012345678.1234567890123456789"}
    assert prepare_canonical_args(storable)[2] == digest
    adjacent = Decimal("1234567890123456789012345678.12345678901234567891")
    assert prepare_canonical_args({"amount": adjacent})[2] != digest


@pytest.mark.parametrize("args", [{"é": 1, "e\u0301": 2}, {"nested": {"é": 1, "e\u0301": 2}}])
def test_canonicalization_rejects_keys_colliding_after_nfc(args) -> None:
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args(args)


@pytest.mark.parametrize("args", [{"x": "a\x00b"}, {"a\x00b": 1}, {"nested": ["\x00"]}])
def test_canonicalization_rejects_jsonb_nul(args) -> None:
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args(args)


def _state() -> BudgetState:
    return BudgetState(parse_limits({"tokens": "100", "tool_calls": "10", "replans": "0"}))


@pytest.mark.parametrize(
    "bad", [Decimal("0.5"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
@pytest.mark.parametrize("operation", ["reserve", "settle"])
def test_invalid_second_dimension_does_not_partially_change_budget(operation, bad) -> None:
    state = _state()
    if operation == "settle":
        state.reserve("r", {D.TOKENS: Decimal(10), D.TOOL_CALLS: Decimal(2)})
    before = copy.deepcopy(state)
    with pytest.raises(BudgetError):
        getattr(state, operation)("r", {D.TOKENS: Decimal(5), D.TOOL_CALLS: bad})
    assert state == before


@pytest.mark.parametrize("operation", ["reserve", "settle"])
def test_duplicate_second_dimension_does_not_partially_change_budget(operation) -> None:
    state = _state()
    state.reserve("r", {D.TOOL_CALLS: Decimal(2)})
    if operation == "settle":
        state.reserve("r", {D.TOKENS: Decimal(10)})
        state.settle("r", {D.TOOL_CALLS: Decimal(1)})
    before = copy.deepcopy(state)
    with pytest.raises(BudgetError):
        getattr(state, operation)("r", {D.TOKENS: Decimal(5), D.TOOL_CALLS: Decimal(1)})
    assert state == before


def test_missing_reserve_for_zero_usage_does_not_partially_settle() -> None:
    state = _state()
    state.reserve("r", {D.TOKENS: Decimal(10)})
    before = copy.deepcopy(state)
    with pytest.raises(BudgetError):
        state.settle("r", {D.TOKENS: Decimal(5), D.TOOL_CALLS: Decimal(0)})
    assert state == before


def test_release_validation_is_atomic() -> None:
    state = _state()
    state.reserve("r", {D.TOKENS: Decimal(10), D.TOOL_CALLS: Decimal(2)})
    state.apply(LedgerEntry(D.TOOL_CALLS, LedgerOp.RELEASE, Decimal(1), "r"))
    before = copy.deepcopy(state)
    with pytest.raises(BudgetError):
        state.release("r")
    assert state == before


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity", 0.5, "1.5"])
def test_invalid_frozen_integer_keeps_default(bad) -> None:
    resolved = _frozen_params({"lease_ttl_s": bad}, defaults=(60, 20.0, 3, 2), run_id=uuid.uuid4())
    assert resolved == (60, 20.0, 3, 2)


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_frozen_heartbeat_keeps_default(bad) -> None:
    resolved = _frozen_params(
        {"heartbeat_interval_s": bad}, defaults=(60, 20.0, 3, 2), run_id=uuid.uuid4()
    )
    assert resolved == (60, 20.0, 3, 2)
