"""真实上传快照的报告核验状态；工程回归不计财务Gold。"""

import copy
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import FactsSnapshot
from app.diligence.inputs import DiligenceInputs
from app.facts.models import Agreement

EVIDENCE = (
    Path(__file__).resolve().parents[2]
    / "docs/review/2026-10-27-upload-facts-final-acceptance-evidence"
)


def bundle(ticker="CVX"):
    return DiligenceInputs.model_validate_json(
        (EVIDENCE / "inputs" / f"{ticker}.json").read_bytes()
    )


@pytest.mark.parametrize(
    "ticker,unverified,used_unverified", [("CVX", 59, True), ("RBRK", 26, False)]
)
def test_uploaded_no_data_reaches_structured_and_rendered_report(
    ticker, unverified, used_unverified
):
    inputs = bundle(ticker)
    report = analyze_diligence(inputs)
    verify_diligence(report, inputs)
    assert report.schema_version == "p5-diligence-report-v3"
    assert sum(state == Agreement.NO_DATA for _, state in report.source_validation) == unverified
    assert dict(report.source_validation) == {
        f.fact_id: f.xbrl_agreement for f in inputs.target.snapshot.facts
    }
    assert next(s for s in report.sections if s.name == "输入质量").status == "unassessed"
    rendered = render_diligence(report)
    assert "独立来源核验未覆盖全部输入" in rendered.markdown
    rendered_unverified = (
        "独立来源核验：未验证" in rendered.markdown or "输入核验：未验证" in rendered.markdown
    )
    # RBRK未验证事实没有参与当前数值声明，不能把其余已匹配声明也标为未验证。
    assert rendered_unverified == used_unverified
    assert rendered.unbound_occurrences == 0


@pytest.mark.parametrize("ticker", ["CVX", "RBRK"])
def test_explicit_legacy_input_and_report_replay_without_rewriting(ticker):
    inputs = DiligenceInputs.model_validate_json(
        (EVIDENCE / "before" / f"{ticker}-inputs.json").read_bytes()
    )
    report = DiligenceAnalysis.model_validate_json(
        (EVIDENCE / "before" / f"{ticker}-report.json").read_bytes()
    )
    assert inputs.schema_version == "p5-diligence-inputs-v1"
    assert "source_validation" not in report.model_dump(mode="json")
    verify_diligence(report, inputs)
    assert render_diligence(report).markdown == (
        EVIDENCE / "before" / f"{ticker}-report.md"
    ).read_text(encoding="utf-8")
    assert bundle(ticker).sha256 != inputs.sha256
    assert bundle(ticker).target == inputs.target


def test_validation_status_cannot_be_upgraded_without_input_evidence():
    inputs = bundle()
    report = analyze_diligence(inputs)
    data = report.model_dump(mode="json")
    index = next(i for i, (_, state) in enumerate(data["source_validation"]) if state == "no_data")
    data["source_validation"][index][1] = "match"
    with pytest.raises(ValueError, match="重放"):
        verify_diligence(DiligenceAnalysis.model_validate(data), inputs)


def test_unknown_input_stays_unverified_for_derived_values():
    report = analyze_diligence(bundle())
    derived = next(c for c in report.claims if c.source_kind == "calculation")
    data = report.model_dump(mode="json")
    input_id = str(derived.inputs[0].fact_id)
    data["source_validation"] = [row for row in data["source_validation"] if row[0] != input_id]
    rendered = render_diligence(DiligenceAnalysis.model_validate(data))
    assert "派生值的输入核验：未登记独立来源状态" in rendered.markdown


@pytest.mark.parametrize("change", ["duplicate", "mismatch", "legacy_version"])
def test_report_validation_contract_rejects_inconsistent_status(change):
    data = analyze_diligence(bundle()).model_dump(mode="json")
    if change == "duplicate":
        data["source_validation"].append(copy.deepcopy(data["source_validation"][0]))
    elif change == "mismatch":
        data["source_validation"][0][1] = "mismatch"
    else:
        data["schema_version"] = "p5-diligence-report-v2"
    with pytest.raises(ValidationError):
        DiligenceAnalysis.model_validate(data)


def test_newly_prepared_input_defaults_to_disclosure_contract():
    data = bundle().model_dump(mode="json")
    data.pop("schema_version")
    inputs = DiligenceInputs.model_validate(data)
    assert inputs.schema_version == "p5-diligence-inputs-v2"
    assert analyze_diligence(inputs).schema_version == "p5-diligence-report-v3"


def test_rounding_difference_is_disclosed_without_changing_original_value():
    inputs = bundle()
    fact_id = next(c.source_id for c in analyze_diligence(inputs).claims if c.source_kind == "fact")
    data = inputs.model_dump(mode="json")
    selected = next(f for f in data["target"]["snapshot"]["facts"] if f["fact_id"] == str(fact_id))
    original_value = selected["value"]
    selected["xbrl_agreement"] = "rounding_diff"  # 受控反例，不是新增真实核验标签。
    snapshot = FactsSnapshot.model_validate(data["target"]["snapshot"])
    data["target"]["snapshot_sha256"] = snapshot.sha256
    report = analyze_diligence(DiligenceInputs.model_validate(data))
    assert "独立来源核验：舍入差异" in render_diligence(report).markdown
    assert (
        next(c.value for c in report.claims if c.source_id == fact_id)
        == inputs.facts()[fact_id].value
    )
    assert str(inputs.facts()[fact_id].value) == original_value


async def test_real_mixed_period_scope_reports_validation_error_before_creating_run(monkeypatch):
    from contextlib import asynccontextmanager
    from uuid import uuid4

    from app.diligence import creation
    from app.errors import ValidationError as RequestValidationError

    inputs = bundle()
    assert len(inputs.target.snapshot.analysis.periods) == 13

    @asynccontextmanager
    async def factory():
        yield object()

    async def load_inputs(session, sha):
        return inputs

    async def forbidden_create(*args, **kwargs):
        pytest.fail("范围未通过契约不能创建run")

    monkeypatch.setattr(creation.store, "load_inputs", load_inputs)
    monkeypatch.setattr(creation.core, "create_run", forbidden_create)
    with pytest.raises(RequestValidationError, match="缩小"):
        await creation.create_diligence(
            factory,
            input_sha256=inputs.sha256,
            request_id=uuid4(),
            namespace="scope-regression",
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={},
        )
