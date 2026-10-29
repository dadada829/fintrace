"""P7 成本读模型单元测试：不连数据库，用冻结形状的替身验证分账。"""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.db.models.runs import BudgetDimension, LedgerOp
from app.runs.cost_view import build_cost_view


def _run(**overrides: Any) -> Any:
    values = {
        "run_id": uuid.uuid4(),
        "budget_limits": {"tokens": "1000", "tool_calls": "10", "replans": "0"},
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _step(receipt: dict[str, Any], result: dict[str, Any] | None = None) -> Any:
    return SimpleNamespace(
        step_id=uuid.uuid4(),
        logical_step_id="attribute",
        step_seq=0,
        attempt=1,
        receipt=receipt,
        result=result or {},
    )


def _ledger(
    ref: str,
    dimension: BudgetDimension,
    op: LedgerOp,
    amount: str,
    *,
    detail: dict[str, Any] | None = None,
    entry_id: int = 1,
) -> Any:
    return SimpleNamespace(
        entry_id=entry_id,
        dimension=dimension,
        op=op,
        amount=Decimal(amount),
        ref=ref,
        detail=detail or {},
    )


def _settled_receipt(
    *,
    ref: str = "ref-1",
    prompt: int = 60,
    completion: int = 40,
    state: str = "settled",
) -> dict[str, Any]:
    attempt: dict[str, Any] = {
        "ref": ref,
        "state": state,
        "attempt_index": 0,
        "response": {
            "status_code": 200,
            "payload": {
                "model": "gpt-test",
                "usage": {
                    "prompt_tokens": prompt,
                    "completion_tokens": completion,
                    "total_tokens": prompt + completion,
                },
            },
        },
    }
    return {
        "metered_retrieval": {
            "version": 1,
            "calls": {
                "key-1": {
                    "profile_hash": "p" * 64,
                    "attempts": [attempt],
                }
            },
        }
    }


def test_settled_call_with_frozen_price_is_computed_once() -> None:
    run = _run()
    step = _step(
        _settled_receipt(),
        {
            "actual_cost": "0.001200",
            "cost_currency": "USD",
            "price_basis_sha256": "a" * 64,
        },
    )
    state_id = uuid.uuid4()
    view = build_cost_view(
        cast(Any, run),
        [cast(Any, step)],
        [
            cast(Any, _ledger("ref-1", BudgetDimension.TOKENS, LedgerOp.RESERVE, "100")),
            cast(Any, _ledger("ref-1", BudgetDimension.TOOL_CALLS, LedgerOp.RESERVE, "1")),
            cast(Any, _ledger("ref-1", BudgetDimension.TOKENS, LedgerOp.SETTLE, "100")),
            cast(Any, _ledger("ref-1", BudgetDimension.TOOL_CALLS, LedgerOp.SETTLE, "1")),
        ],
        {str(step.step_id): state_id},
    )
    assert len(view.calls) == 1
    call = view.calls[0]
    assert call.computed_cost == "0.001200"
    assert call.currency == "USD"
    assert call.cost_status == "computed"
    assert call.usage.prompt_tokens == 60
    assert call.usage.completion_tokens == 40
    assert call.usage.billable_tokens == "100"
    assert call.state_id == state_id
    assert view.unknown_calls == 0
    assert view.zero_model_confirmed is False
    assert view.budget.spent["tokens"] == "100"
    assert view.budget.reserved["tokens"] == "0"
    assert view.budget.available["tokens"] == "900"
    assert view.currency_totals[0].currency == "USD"
    assert view.currency_totals[0].computed_cost == "0.001200"
    assert view.states[0].state_id == state_id


def test_settled_call_without_price_is_unknown_not_zero() -> None:
    run = _run()
    step = _step(_settled_receipt())
    view = build_cost_view(cast(Any, run), [cast(Any, step)], [], {})
    assert view.calls[0].cost_status == "unknown_price"
    assert view.calls[0].computed_cost is None
    assert view.calls[0].currency is None
    assert view.unknown_calls == 1
    assert view.currency_totals == []
    assert view.zero_model_confirmed is False


@pytest.mark.parametrize("basis", [None, "", "not-a-hash"])
def test_cost_requires_frozen_price_identity(basis) -> None:
    step = _step(
        _settled_receipt(),
        {
            "actual_cost": "1.25",
            "cost_currency": "USD",
            "price_basis_sha256": basis,
        },
    )
    view = build_cost_view(_run(), [step], [], {})
    assert view.calls[0].cost_status == "unknown_price"
    assert view.currency_totals == []


@pytest.mark.parametrize(
    "receipt",
    [
        {"metered_retrieval": {"version": 2}},
        {"metered_retrieval": {"version": 1, "calls": []}},
        _settled_receipt(state="not_sent"),
    ],
)
def test_incomplete_receipts_cannot_prove_zero_model(receipt) -> None:
    view = build_cost_view(_run(), [_step(receipt)], [], {})
    assert view.zero_model_confirmed is False


def test_unknown_and_not_sent_attempts_are_separated() -> None:
    run = _run()
    unknown = _step(_settled_receipt(ref="ref-u", state="unknown"), {})
    not_sent = _step(_settled_receipt(ref="ref-n", state="not_sent"), {})
    ledger = [
        cast(Any, _ledger("ref-u", BudgetDimension.TOKENS, LedgerOp.RESERVE, "50")),
        cast(Any, _ledger("ref-n", BudgetDimension.TOKENS, LedgerOp.RESERVE, "10")),
        cast(Any, _ledger("ref-n", BudgetDimension.TOKENS, LedgerOp.RELEASE, "10")),
    ]
    view = build_cost_view(cast(Any, run), [cast(Any, unknown), cast(Any, not_sent)], ledger, {})
    assert [(item.ref, item.cost_status) for item in view.calls] == [
        ("ref-u", "unknown"),
        ("ref-n", "not_sent"),
    ]
    assert view.unknown_calls == 1
    assert view.budget.unknown_ref_count == 1
    assert view.budget.exposure["tokens"] == "50"
    assert view.zero_model_confirmed is False


def test_only_confirmed_not_sent_receipt_can_prove_zero_model() -> None:
    run = _run()
    step = _step(_settled_receipt(ref="ref-n", state="not_sent"))
    ledger = [
        cast(Any, _ledger("ref-n", BudgetDimension.TOKENS, LedgerOp.RESERVE, "10")),
        cast(Any, _ledger("ref-n", BudgetDimension.TOKENS, LedgerOp.RELEASE, "10")),
    ]
    view = build_cost_view(cast(Any, run), [cast(Any, step)], ledger, {})
    assert view.zero_model_confirmed is True
    assert view.unknown_calls == 0


def test_two_settled_calls_with_one_step_cost_are_not_arbitrarily_assigned() -> None:
    run = _run()
    step = _step(
        {
            "metered_retrieval": {
                "version": 1,
                "calls": {
                    "key-1": {
                        "profile_hash": "p" * 64,
                        "attempts": [
                            {"ref": "ref-1", "state": "settled", "attempt_index": 0},
                            {"ref": "ref-2", "state": "settled", "attempt_index": 1},
                        ],
                    }
                },
            }
        },
        {
            "actual_cost": "1.5",
            "cost_currency": "USD",
            "price_basis_sha256": "a" * 64,
        },
    )
    view = build_cost_view(cast(Any, run), [cast(Any, step)], [], {})
    assert [item.computed_cost for item in view.calls] == [None, None]
    assert all(item.cost_status == "unknown_price" for item in view.calls)
    assert any("无法唯一归属" in note for note in view.notes)


def test_currencies_are_not_summed_together() -> None:
    run = _run()
    usd = _step(
        _settled_receipt(ref="usd"),
        {"actual_cost": "1.25", "cost_currency": "USD", "price_basis_sha256": "a" * 64},
    )
    eur = _step(
        _settled_receipt(ref="eur"),
        {"actual_cost": "2.50", "cost_currency": "EUR", "price_basis_sha256": "a" * 64},
    )
    view = build_cost_view(cast(Any, run), [cast(Any, usd), cast(Any, eur)], [], {})
    assert [(item.currency, item.computed_cost) for item in view.currency_totals] == [
        ("EUR", "2.50"),
        ("USD", "1.25"),
    ]
    assert view.unallocated.call_count == 2
    assert view.states == []


def test_budget_exposure_and_negative_available_are_reported_not_hidden() -> None:
    run = _run(budget_limits={"tokens": "10", "tool_calls": "1", "replans": "0"})
    step = _step(
        _settled_receipt(),
        {"actual_cost": "1", "cost_currency": "USD", "price_basis_sha256": "a" * 64},
    )
    ledger = [
        cast(Any, _ledger("ref-1", BudgetDimension.TOKENS, LedgerOp.RESERVE, "100")),
        cast(Any, _ledger("ref-1", BudgetDimension.TOOL_CALLS, LedgerOp.RESERVE, "1")),
    ]
    view = build_cost_view(cast(Any, run), [cast(Any, step)], ledger, {})
    assert view.budget.available["tokens"] == "-90"
    assert view.budget.exposure["tokens"] == "100"
    assert view.budget.unknown_ref_count == 1
    assert view.unknown_calls == 0
