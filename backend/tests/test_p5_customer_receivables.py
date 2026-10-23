"""真实四份年报的 R07 计算、引用与工程变异；测试阈值不进入开发政策。"""

import asyncio
import copy
import hashlib
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.inputs import DiligenceInputs
from app.diligence.protocol import ResourceLimitError
from app.diligence.store import register_inputs
from app.rules.engine import RuleResult, evaluate_rules
from tests.p5_receivables_support import ROOT, rehash

EVIDENCE = ROOT / "docs/review/2026-10-23-p5-r07-admission-evidence"


def inputs():
    return DiligenceInputs.model_validate_json((EVIDENCE / "inputs.json").read_bytes())


def changed(bundle, **policy):
    data = bundle.model_dump(mode="json")
    data["policy"].update(policy)
    return DiligenceInputs.model_validate(data)


def test_real_all_rule_denominator_null_thresholds_and_precise_dependencies():
    bundle = inputs()
    results = evaluate_rules(bundle)
    assert len(results) == 52 and all(r.outcome == "unassessed" for r in results)
    selected = [r for r in results if r.code == "R07"]
    assert len(selected) == 4 and all(r.version == "3" for r in selected)
    assert selected[0].reason == "missing_input" and not selected[0].measures
    assert all(r.version == "2" for r in results if r.code != "R07")
    for result in selected[1:]:
        assert result.reason == "policy_unconfigured"
        assert [len(m.inputs) for m in result.measures] == [3, 3, 6]
        assert len({i.fact_id for i in result.inputs}) == 5
        assert {i.role for i in result.measures[0].inputs} == {
            "current_opening",
            "current_closing",
            "current_revenue",
        }
        assert {i.role for i in result.measures[1].inputs} == {
            "prior_opening",
            "prior_closing",
            "prior_revenue",
        }
        assert next(i.fact_id for i in result.inputs if i.role == "current_opening") == next(
            i.fact_id for i in result.inputs if i.role == "prior_closing"
        )


def test_real_report_byte_replay_all_derived_sources_and_original_precision():
    bundle = inputs()
    report = analyze_diligence(bundle)
    assert report.model_dump_json().encode() == (EVIDENCE / "report.json").read_bytes()
    verify_diligence(report, bundle)
    facts = bundle.facts()
    calculations = [c for c in report.claims if c.source_kind == "calculation"]
    assert len(calculations) == 9
    for claim in calculations:
        assert claim.formula_version == "3"
        covered = {
            i.fact_id
            for i in claim.inputs
            for citation in report.citations
            if claim.claim_id in citation.claim_ids and citation.source == facts[i.fact_id].source
        }
        assert covered == {i.fact_id for i in claim.inputs}
    assert len(report.claims) == 45 and not report.hypotheses and not report.findings
    assert report.receivable_method is not None
    assert len(report.receivable_method.review_notes) == 3
    assert report.receivable_method.review_notes[-1].rule_gold_label is None
    assert all(
        unit == "billion USD" and places == 1
        for _, unit, places in report.receivable_method.reported_precision
    )
    rendered = render_diligence(report)
    assert len(rendered.occurrences) == 54 and rendered.unbound_occurrences == 0
    assert "按本期可得资料回顾" in rendered.markdown and "未取得赊销收入" in rendered.markdown
    assert rendered.markdown.encode() == (EVIDENCE / "report.md").read_bytes()


@pytest.mark.parametrize("change", ["citation", "formula_version", "role", "value", "method"])
def test_report_mutations_are_rejected(change):
    bundle = inputs()
    data = analyze_diligence(bundle).model_dump(mode="json")
    claim = next(c for c in data["claims"] if c["source_kind"] == "calculation")
    if change == "citation":
        for citation in data["citations"]:
            if claim["claim_id"] in citation["claim_ids"]:
                citation["claim_ids"].remove(claim["claim_id"])
    elif change == "formula_version":
        claim["formula_version"] = "2"
    elif change == "role":
        claim["inputs"][0]["role"] = "other_period"
    elif change == "value":
        claim["value"] = "0"
    else:
        data["receivable_method"]["information_cutoff"] = "2025-12-31"
    with pytest.raises(ValueError):
        verify_diligence(DiligenceAnalysis.model_validate(data), bundle)


@pytest.mark.parametrize(
    "offset,triggered",
    [("-0.00000000000000000001", True), ("0", False), ("0.00000000000000000001", False)],
)
def test_threshold_strict_boundary_uses_only_engineering_policy(offset, triggered):
    bundle = inputs()
    original = next(r for r in evaluate_rules(bundle, codes=("R07",)) if r.period.end.year == 2024)
    difference = next(m.value for m in original.measures if m.name == "days_increase")
    result = next(
        r
        for r in evaluate_rules(
            changed(bundle, receivable_days_increase=str(difference + Decimal(offset))),
            codes=("R07",),
        )
        if r.period == original.period
    )
    assert (result.outcome == "triggered") == triggered
    assert result.reason is None and len(result.measures) == 3
    assert inputs().policy.receivable_days_increase is None


def test_zero_threshold_keeps_negative_s7_clear_and_actual_policy_unchanged():
    report = analyze_diligence(changed(inputs(), receivable_days_increase="0"))
    verify_diligence(report, changed(inputs(), receivable_days_increase="0"))
    r07 = [r for r in report.rules if r.code == "R07"]
    assert [r.outcome.value for r in r07] == ["unassessed", "triggered", "triggered", "clear"]
    assert len(report.findings) == 2
    assert inputs().policy.receivable_days_increase is None


def test_unknown_comparability_blocks_only_customer_computation():
    data = inputs().model_dump(mode="json")
    for statement in data["receivable_statements"]:
        statement["comparability"] = "unknown"
    for selection in data["customer_balances"]:
        selection["canonical_fact_id"] = None
    bundle = DiligenceInputs.model_validate(rehash(data))
    results = evaluate_rules(bundle, codes=("R07",))
    assert all(r.reason == "scope_mismatch" and not r.measures for r in results[1:])


def test_corrupted_2022_overlap_preserves_conflict_and_leaves_2025_calculation():
    # 工程篡改：同步更新哈希也不能择优；真实登记另须核对块/切片，不把变异当真实披露。
    data = inputs().model_dump(mode="json")
    statement = next(
        s for s in data["receivable_statements"] if "2021 and 2022" in s["source"]["raw_text"]
    )
    old_hash = statement["source"]["raw_sha256"]
    source = copy.deepcopy(statement["source"])
    source["raw_text"] = source["raw_text"].replace("26.6", "26.7", 1)
    source["raw_sha256"] = hashlib.sha256(source["raw_text"].encode()).hexdigest()
    statement["source"] = source
    statement["receipt"]["source_sha256"] = source["raw_sha256"]
    for amount in data["narrative_amounts"]:
        if amount["source"]["raw_sha256"] == old_hash:
            amount["source"] = copy.deepcopy(source)
            if (
                amount["metric_code"] == "customer_receivables_net"
                and amount["period"]["end"] == "2022-12-31"
            ):
                amount["value"] = "26.7"
    for number in data["text_numbers"]:
        if number["source_sha256"] == old_hash:
            number["source_sha256"] = source["raw_sha256"]
    next(s for s in data["customer_balances"] if s["period"]["end"] == "2022-12-31")[
        "canonical_fact_id"
    ] = None
    bundle = DiligenceInputs.model_validate(rehash(data))
    results = evaluate_rules(bundle, codes=("R07",))
    assert [r.reason for r in results] == [
        "missing_input",
        "source_conflict",
        "source_conflict",
        "policy_unconfigured",
    ]
    assert len(results[-1].measures) == 3


def test_legacy_default_and_all_other_rule_paths_keep_their_behavior():
    bundle = inputs()
    data = bundle.model_dump(mode="json")
    data["policy"].pop("receivable_basis")
    data.update(
        narrative_amounts=[],
        text_numbers=[],
        receivable_statements=[],
        customer_balances=[],
        customer_review_notes=[],
    )
    old = evaluate_rules(DiligenceInputs.model_validate(data))
    new = evaluate_rules(bundle)
    assert all(r.version == "2" for r in old)
    for before, after in zip(old, new, strict=True):
        if before.code != "R07":
            assert (before.outcome, before.reason, before.inputs, before.measures) == (
                after.outcome,
                after.reason,
                after.inputs,
                after.measures,
            )


async def test_registration_rejects_missing_source_context_before_any_database_write():
    session = AsyncMock()
    with pytest.raises(ValueError, match="回查实际受限来源"):
        await register_inputs(session, inputs(), prepared_by="engineering-test")
    session.execute.assert_not_awaited()


def test_resource_failure_and_cancellation_are_never_business_gaps():
    data = inputs().model_dump(mode="json")
    data["resources"]["max_report_bytes"] = 1
    with pytest.raises(ResourceLimitError):
        analyze_diligence(DiligenceInputs.model_validate(data))
    with pytest.raises(asyncio.CancelledError):
        evaluate_rules(inputs(), cancelled=lambda: True)


def test_version_three_cannot_be_reused_for_other_rules():
    data = evaluate_rules(inputs(), codes=("R07",))[-1].model_dump(mode="json")
    data["code"] = "R08"
    with pytest.raises(ValidationError, match="版本3仅用于客户"):
        RuleResult.model_validate(data)


@pytest.mark.parametrize("value", ["0", "-1"])
def test_nonpositive_revenue_remains_a_computation_gap_before_threshold(value):
    # 真实源格的工程数值变异，只测防御分支；实际登记会拒绝与原生快照不一致的输入。
    from app.diligence.contracts import FactsSnapshot

    data = inputs().model_dump(mode="json")
    fact = next(
        f for f in data["target"]["snapshot"]["facts"] if f["period"]["end"] == "2025-12-31"
    )
    fact["value"] = fact["source"]["cell_value"] = fact["source"]["raw_text"] = value
    fact["source"]["raw_sha256"] = hashlib.sha256(value.encode()).hexdigest()
    data["target"]["snapshot_sha256"] = FactsSnapshot.model_validate(
        data["target"]["snapshot"]
    ).sha256
    result = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R07",))[-1]
    assert result.reason == "nonpositive_denominator" and not result.measures


async def test_protected_audit_context_is_rejected_without_connecting():
    from app.diligence.receivables_source import ReceivableSourceContext, verify_receivable_sources
    from app.runs.isolation import EnvironmentBinding

    binding = EnvironmentBinding.model_validate_json(
        (EVIDENCE / "reader-binding.json").read_bytes()
    )
    factory = AsyncMock()
    context = ReceivableSourceContext(
        factory, binding.model_copy(update={"purpose": "p3-protected-audit"}), frozenset()
    )
    with pytest.raises(ValueError, match="不能读取保护审计环境"):
        await verify_receivable_sources(inputs(), context)
    factory.assert_not_called()
