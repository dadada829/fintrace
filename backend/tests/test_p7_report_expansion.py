"""P7 数字声明展开的单元测试（使用轻量事实替身，不需要数据库）。"""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from app.diligence.report_reader import _bounded, _claim_view
from app.errors import PayloadTooLargeError, RunStateConflictError


class _Huge(BaseModel):
    text: str


class FakePeriod:
    def model_dump(self, mode: str = "json") -> dict[str, Any]:
        return {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"}


class FakeSource:
    def __init__(self, kind: str, *, cell_id: uuid.UUID | None = None) -> None:
        self.kind = kind
        self.cell_id = cell_id

    def model_dump(self, mode: str = "json") -> dict[str, Any]:
        return {"kind": self.kind, "cell_id": str(self.cell_id) if self.cell_id else None}


def fake_fact(*, cell_id: uuid.UUID | None = None, narrative: bool = False) -> Any:
    return SimpleNamespace(
        metric_code="revenue",
        value=Decimal("10"),
        unit="USD",
        scale=1,
        currency="USD",
        period=FakePeriod(),
        source=FakeSource("narrative" if narrative else "table_cell", cell_id=cell_id),
    )


def test_calculation_expands_every_input_with_its_own_source() -> None:
    claim_id = uuid.uuid4()
    input_id = uuid.uuid4()
    citation_id = uuid.uuid4()
    claim = {
        "claim_id": str(claim_id),
        "value": "12.5",
        "unit": "currency",
        "scale": 1,
        "currency": "USD",
        "period": {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"},
        "source_kind": "calculation",
        "source_id": None,
        "formula_id": "p2-equation-residual:R01",
        "formula_version": "1",
        "inputs": [{"role": "numerator", "fact_id": str(input_id)}],
    }
    view = _claim_view(claim, {input_id: fake_fact()}, {str(claim_id): [citation_id]})
    assert view.incomplete is False
    assert view.value == "12.5"
    assert view.source_kind == "calculation"
    assert view.inputs[0].role == "numerator"
    assert view.inputs[0].value == "10"
    assert view.inputs[0].source_kind == "table_cell"
    assert view.citation_ids == [citation_id]


def test_direct_table_cell_claim_returns_the_source_without_fake_derivation() -> None:
    claim_id = uuid.uuid4()
    cell_id = uuid.uuid4()
    fact_id = uuid.uuid4()
    claim = {
        "claim_id": str(claim_id),
        "value": "10",
        "unit": "USD",
        "scale": 1,
        "currency": "USD",
        "period": {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"},
        "source_kind": "table_cell",
        "source_id": str(cell_id),
        "formula_id": None,
        "formula_version": None,
        "inputs": [],
    }
    view = _claim_view(claim, {fact_id: fake_fact(cell_id=cell_id)}, {})
    assert view.incomplete is False
    assert view.source is not None
    assert view.source_kind_detail == "table_cell"


def test_missing_input_is_explicit_and_never_substituted() -> None:
    claim_id = uuid.uuid4()
    missing = uuid.uuid4()
    claim = {
        "claim_id": str(claim_id),
        "value": "1",
        "unit": "ratio",
        "scale": 1,
        "currency": "USD",
        "period": {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"},
        "source_kind": "calculation",
        "source_id": None,
        "formula_id": "f:1",
        "formula_version": "1",
        "inputs": [{"role": "a", "fact_id": str(missing)}],
    }
    view = _claim_view(claim, {}, {})
    assert view.incomplete is True
    assert view.missing_fact_ids == [missing]
    assert view.inputs[0].source is None


def test_source_response_limit_fails_instead_of_truncating() -> None:
    assert _bounded(_Huge(text="x")).text == "x"
    with pytest.raises(PayloadTooLargeError, match="单次上限"):
        _bounded(_Huge(text="x" * 1_048_577))


def test_malformed_claim_scale_fails_instead_of_guessing() -> None:
    claim: dict[str, Any] = {
        "claim_id": str(uuid.uuid4()),
        "value": "1",
        "unit": "ratio",
        "scale": None,
        "currency": "USD",
        "period": {},
        "source_kind": "calculation",
        "source_id": None,
        "formula_id": "f:1",
        "formula_version": "1",
        "inputs": [],
    }
    with pytest.raises(RunStateConflictError, match="scale"):
        _claim_view(claim, {}, {})
