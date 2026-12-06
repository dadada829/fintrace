"""P7 报告成文：确定性派生指标、正文校验与受控模型调用。"""

import json
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest

from app.diligence.action import DiligenceAction
from app.diligence.analysis import analyze_diligence
from app.diligence.contracts import Finding, Hypothesis, RuleOutcome
from app.diligence.creation import create_diligence
from app.diligence.report_writing import (
    ReaderDocument,
    ReaderGeneration,
    ReaderParagraph,
    ReaderUsage,
    ReportWriterSettings,
    _claim_pairs,
    _number_set,
    _resolve_sections,
    _validate_claim_directions,
    _validate_text,
    build_metrics,
    build_writing_prompt,
    readable_text,
    reader_report_sha256,
    validate_reader_document,
)
from app.diligence.store import published_report
from app.gating.reports import verified_publication
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.usage import ProviderProfile
from app.runs.worker import RunWorker
from tests.test_p5_business import inputs
from tests.test_p5_workflow_integration import context as context


def test_deterministic_narrative_metrics_match_registered_claims():
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    labels = {metric.label: metric for metric in metrics}
    assert labels["销售收入较上年同期变化率"].value == Decimal("6.425511782832738757400232716")
    assert labels["销售收入较上年同期变化额"].value == Decimal("25126")
    assert labels["毛利率"].value == Decimal("46.90516410716044992202536999")
    assert all(metric.claim_ids for metric in metrics)


def test_model_terms_are_presented_as_business_language():
    assert readable_text(
        "consolidated 口径，金额 416161 million USD；claims 与 metrics，"
        "unqualified_evidence、policy_unconfigured、degraded。"
    ) == (
        "合并口径 口径，金额 416161 百万美元；数值记录 与 计算值，"
        "未完成独立核验、判断标准尚未确定、降级。"
    )


def test_financial_amount_requires_the_paragraphs_reference():
    bundle = inputs()
    report = analyze_diligence(bundle)
    facts = bundle.facts()
    prior, current = sorted(
        (
            claim
            for claim in report.claims
            if claim.source_id in facts and facts[claim.source_id].metric_code == "net_sales"
        ),
        key=lambda claim: claim.period.end,
    )[-2:]
    metrics = build_metrics(report, bundle)
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    assert current.value != prior.value
    paragraph = ReaderParagraph(
        text=f"本期销售收入为 {current.value} 百万美元。", claim_ids=(current.claim_id,)
    )
    _validate_text(paragraph, **kwargs)
    mismatched = paragraph.model_copy(update={"text": f"本期销售收入为 {prior.value} 百万美元。"})
    _validate_text(mismatched, evidence_binding=False, **kwargs)
    with pytest.raises(ValueError, match="缺少对应引用"):
        _validate_text(mismatched, **kwargs)


@pytest.mark.parametrize(
    "text,allowed",
    [
        ("未评估事项均无风险。", False),
        ("现有资料不能完成评估但认为无风险。", False),
        ("证据不足。不能据此认定为无风险。", True),
        ("条件仍未满足，不能据此排除风险。", True),
    ],
)
def test_unassessed_risk_requires_negation_of_the_actual_conclusion(text, allowed):
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    paragraph = ReaderParagraph(text=f"检查覆盖与可用证据以本次研究范围为准。{text}")
    if allowed:
        _validate_text(paragraph, **kwargs)
    else:
        with pytest.raises(ValueError, match="写成无风险"):
            _validate_text(paragraph, **kwargs)


@pytest.mark.parametrize(
    "metric_code,direction,valid",
    [
        ("net_sales", "增长", True),
        ("net_sales", "下降", False),
        ("total_assets", "下降", True),
        ("total_assets", "增长", False),
    ],
)
def test_period_direction_uses_newer_period_as_current(metric_code, direction, valid):
    bundle = inputs()
    report = analyze_diligence(bundle)
    facts = bundle.facts()
    claims = sorted(
        (
            claim
            for claim in report.claims
            if claim.source_id in facts and facts[claim.source_id].metric_code == metric_code
        ),
        key=lambda claim: claim.period.end,
    )[-2:]
    prior, current = claims
    claim_ids = tuple(claim.claim_id for claim in claims)
    assert _claim_pairs(claim_ids, report, bundle) == [(current.value, prior.value)]
    paragraph = ReaderParagraph(
        text=f"本期该项登记数值较上期{direction}，比较采用相同单位和同种期间。",
        claim_ids=claim_ids,
    )
    metrics = build_metrics(report, bundle)
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    if valid:
        _validate_text(paragraph, **kwargs)
    else:
        with pytest.raises(ValueError, match="方向"):
            _validate_text(paragraph, **kwargs)


@pytest.mark.parametrize("suffix,valid", [(" 个百分点", True), ("%", False), ("％", False)])
def test_margin_delta_has_percentage_point_unit_and_validates_narrative(suffix, valid):
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    change = next(metric for metric in metrics if metric.label == "毛利率变化")
    assert change.unit == "percentage_point"
    assert change.display == "0.70 个百分点"
    paragraph = ReaderParagraph(
        text=f"本期毛利率较上年同期提高 0.70{suffix}，计算仅使用登记收入与毛利。",
        metric_ids=(change.metric_id,),
    )
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    if valid:
        _validate_text(paragraph, **kwargs)
    else:
        with pytest.raises(ValueError, match="百分点差额"):
            _validate_text(paragraph, **kwargs)


def test_percent_growth_cannot_be_relabelled_as_percentage_points():
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    growth = next(metric for metric in metrics if metric.label == "销售收入较上年同期变化率")
    paragraph = ReaderParagraph(
        text="本期销售收入较上年同期增长 6.43 个百分点，该数字引用登记计算。",
        metric_ids=(growth.metric_id,),
    )
    with pytest.raises(ValueError, match="百分比写成了百分点"):
        _validate_text(
            paragraph,
            report=report,
            inputs=bundle,
            metrics=metrics,
            allowed_numbers=_number_set(report, metrics),
        )


def test_prompt_uses_registered_percentage_point_display():
    bundle = inputs()
    system, user = build_writing_prompt(analyze_diligence(bundle), bundle)
    change = next(
        metric for metric in json.loads(user)["metrics"] if metric["label"] == "毛利率变化"
    )
    assert change["display"] == "0.70 个百分点"
    assert change["unit"] == "percentage_point"
    assert "不能写成“X%”" in system


def test_prompt_exposes_reader_refs_and_keeps_rule_measures_out_of_drafts():
    bundle = inputs()
    report = analyze_diligence(bundle)
    hypothesis = Hypothesis(
        hypothesis_id=uuid4(),
        revision=1,
        predecessor_sha256=None,
        kind="observation",
        statement="待核查观察",
        status="open",
        evidence=(),
        reason="等待证据",
    )
    finding = Finding(
        finding_id=uuid4(),
        hypothesis_id=hypothesis.hypothesis_id,
        assertion=hypothesis.statement,
        severity="low",
        evidence_strength="insufficient",
        verified=False,
        claim_ids=(),
        citation_ids=(),
    )
    report = report.model_copy(update={"hypotheses": (hypothesis,), "findings": (finding,)})
    system, payload = build_writing_prompt(report, bundle)
    _, legacy_payload = build_writing_prompt(report, bundle, legacy_evidence=True)
    pack = json.loads(payload)
    legacy = json.loads(legacy_payload)
    aliases = {item["ref"] for item in pack["hypotheses"]}
    assert legacy["hypotheses"] and len(aliases) == len(legacy["hypotheses"])
    assert all(item["hypothesis_id"] not in payload for item in legacy["hypotheses"])
    assert all(item["hypothesis_ref"] in aliases for item in pack["findings"])
    assert any(rule["measures"] for rule in legacy["rules"])
    assert all("measures" not in rule for rule in pack["rules"])
    assert "未评估不能写成未触发" in system


@pytest.mark.parametrize(
    ("statement", "rejected"),
    [
        ("收入成本毛利勾稽缺少毛利数据，未触发。", True),
        ("R04未触发。", True),
        ("收入成本毛利勾稽缺少毛利数据，尚未评估。", False),
        ("R04 未评估，R01 在现有证据范围内未触发。", False),
        ("R04 缺少毛利数据，无法判断是否未触发。", False),
    ],
)
def test_unassessed_rule_cannot_be_reported_as_clear(statement, rejected):
    bundle = inputs()
    report = analyze_diligence(bundle)
    report = report.model_copy(
        update={
            "rules": tuple(
                rule.model_copy(
                    update={
                        "outcome": RuleOutcome.UNASSESSED,
                        "reason": "missing_input",
                        "measures": (),
                    }
                )
                if rule.code == "R04"
                else rule
                for rule in report.rules
            )
        }
    )
    metrics = build_metrics(report, bundle)
    paragraph = ReaderParagraph(
        text="本次按冻结材料核查合并财务报表。" + statement, rule_codes=("R04", "R01")
    )
    arguments = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    if rejected:
        with pytest.raises(ValueError, match=r"规则状态与证据不符.*R04"):
            _validate_text(paragraph, **arguments)
    else:
        _validate_text(paragraph, **arguments)


@pytest.mark.parametrize("direction,valid", [("减少", True), ("增加", False), ("变化为", False)])
def test_negative_change_magnitude_requires_correct_direction_and_reference(direction, valid):
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    change = next(metric for metric in metrics if metric.label == "资产总计较上年末变化额")
    assert change.value == Decimal("-5739")
    paragraph = ReaderParagraph(
        text=f"资产总计较上年末{direction} 5739 百万美元，比较使用同口径登记计算。",
        metric_ids=(change.metric_id,),
    )
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    if valid:
        _validate_text(paragraph, **kwargs)
    else:
        with pytest.raises(ValueError, match="减少方向"):
            _validate_text(paragraph, **kwargs)
    with pytest.raises(ValueError, match="未登记或未计算"):
        _validate_text(paragraph.model_copy(update={"metric_ids": ()}), **kwargs)


def test_immutable_v1_reader_is_compatible_but_v2_rejects_old_units():
    bundle = inputs()
    report = analyze_diligence(bundle)
    sections, metrics = _resolve_sections(_draft(), report=report, inputs=bundle)
    sha = reader_report_sha256(report)
    generation = ReaderGeneration(
        configured_model="fixture",
        actual_model="fixture",
        provider="fixture",
        profile_sha256="0" * 64,
        request_hash="0" * 64,
        prompt_sha256="0" * 64,
        report_sha256=sha,
        usage=ReaderUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
    )
    reader = ReaderDocument(
        report_sha256=sha, generation=generation, metrics=metrics, sections=sections
    )
    validate_reader_document(reader, report, bundle)
    old_metrics = tuple(
        metric.model_copy(update={"unit": "percent", "display": "0.70%"})
        if metric.unit == "percentage_point"
        else metric
        for metric in metrics
    )
    legacy = reader.model_copy(
        update={
            "generation": generation.model_copy(
                update={"prompt_version": "p7-report-writer-prompt-v1"}
            ),
            "metrics": old_metrics,
        }
    )
    before = legacy.model_dump_json()
    validate_reader_document(legacy, report, bundle)
    assert legacy.model_dump_json() == before
    with pytest.raises(ValueError, match="派生指标"):
        validate_reader_document(reader.model_copy(update={"metrics": old_metrics}), report, bundle)


@pytest.mark.parametrize("direction,valid", [("下降", True), ("降幅", True), ("增幅", False)])
def test_decline_percentage_magnitude_in_real_narrative(direction, valid):
    bundle = inputs()
    report = analyze_diligence(bundle)
    metrics = build_metrics(report, bundle)
    amount = next(metric for metric in metrics if metric.label == "资产总计较上年末变化额")
    rate = next(metric for metric in metrics if metric.label == "资产总计较上年末变化率")
    paragraph = ReaderParagraph(
        text=f"R01 相关登记资产较上年末减少 5739 百万美元、{direction} 1.57%，不构成成因确认。",
        metric_ids=(amount.metric_id, rate.metric_id),
    )
    kwargs = {
        "report": report,
        "inputs": bundle,
        "metrics": metrics,
        "allowed_numbers": _number_set(report, metrics),
    }
    if valid:
        _validate_text(paragraph, **kwargs)
    else:
        with pytest.raises(ValueError, match="减少方向"):
            _validate_text(paragraph, **kwargs)


def _comparison(label: str, current: str, prior: str):
    return (label, (label,), Decimal(current), Decimal(prior))


@pytest.mark.parametrize(
    "label,current,prior,text,valid",
    [
        ("销售收入", "416161", "391035", "销售收入较上年同期增长。", True),
        ("销售收入", "391035", "416161", "销售收入较上年同期增长。", False),
        ("销售收入", "416161", "391035", "销售收入较上年同期下降。", False),
        ("资产总计", "391035", "416161", "资产总计较上年末下降。", True),
        ("资产总计", "391035", "416161", "资产总计较上年末增长。", False),
        ("资产总计", "391035", "391035", "资产总计较上年末持平。", True),
        ("资产总计", "391035", "391035", "资产总计较上年末增长。", False),
        ("资产总计", "391035", "391035", "资产总计较上年末没有变化。", True),
        ("销售收入", "416161", "391035", "销售收入较上年同期持平。", False),
        ("销售收入", "416161", "391035", "销售收入未下降，较上年同期增长。", True),
    ],
)
def test_direction_uses_newer_period_and_covers_growth_decline_flat(
    label, current, prior, text, valid
):
    comparison = _comparison(label, current, prior)
    if valid:
        _validate_claim_directions(text, [comparison])
    else:
        with pytest.raises(ValueError, match="方向"):
            _validate_claim_directions(text, [comparison])


def test_multi_metric_directions_are_checked_per_clause():
    comparisons = [
        _comparison("销售收入", "416161", "391035"),
        _comparison("营业成本", "210000", "222000"),
        _comparison("资产总计", "364980", "359241"),
    ]
    _validate_claim_directions(
        "销售收入较上年同期增长，营业成本较上年同期下降，资产总计较上年末增长。",
        comparisons,
    )
    with pytest.raises(ValueError, match="方向"):
        _validate_claim_directions(
            "销售收入较上年同期下降，营业成本较上年同期下降，资产总计较上年末增长。",
            comparisons,
        )
    with pytest.raises(ValueError, match="方向"):
        _validate_claim_directions(
            "销售收入较上年同期增长，营业成本较上年同期下降，资产总计较上年末下降。",
            comparisons,
        )
    # 一句总述没有点名具体指标时不能放行。
    with pytest.raises(ValueError, match="无法对应"):
        _validate_claim_directions(
            "整体表现改善。销售收入较上年同期增长，营业成本较上年同期下降。",
            comparisons,
        )
    # “均增长/均下降”这类共同方向要求所有指标同向。
    with pytest.raises(ValueError, match="方向"):
        _validate_claim_directions(
            "销售收入和营业成本均增长，资产总计较上年末增长。",
            comparisons,
        )


def _reader_with_direction(version: str, text: str) -> ReaderDocument:
    bundle = inputs()
    report = analyze_diligence(bundle)
    facts = bundle.facts()
    claims = sorted(
        (
            claim
            for claim in report.claims
            if claim.source_id in facts and facts[claim.source_id].metric_code == "net_sales"
        ),
        key=lambda claim: claim.period.end,
    )[-2:]
    sections, metrics = _resolve_sections(_draft(), report=report, inputs=bundle)
    sections = tuple(
        section.model_copy(
            update={
                "paragraphs": (
                    ReaderParagraph(
                        text=text,
                        claim_ids=tuple(claim.claim_id for claim in claims),
                    ),
                )
            }
        )
        if section.key == "financial_analysis"
        else section
        for section in sections
    )
    sha = reader_report_sha256(report)
    generation = ReaderGeneration(
        configured_model="fixture",
        actual_model="fixture",
        provider="fixture",
        profile_sha256="0" * 64,
        request_hash="0" * 64,
        prompt_sha256="0" * 64,
        report_sha256=sha,
        prompt_version=version,
        usage=ReaderUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
    )
    return ReaderDocument(
        report_sha256=sha, generation=generation, metrics=metrics, sections=sections
    )


def test_v2_reader_keeps_read_compatibility_but_v3_rejects_reversed_direction():
    reversed_text = "销售收入 416161 百万美元较上期下降，比较采用同口径登记值。"
    bundle = inputs()
    report = analyze_diligence(bundle)
    validate_reader_document(
        _reader_with_direction("p7-report-writer-prompt-v2", reversed_text), report, bundle
    )
    with pytest.raises(ValueError, match="方向"):
        validate_reader_document(
            _reader_with_direction("p7-report-writer-prompt-v3", reversed_text), report, bundle
        )


def test_prompt_requires_per_metric_direction_attribution():
    bundle = inputs()
    system, _user = build_writing_prompt(analyze_diligence(bundle), bundle)
    assert "每个指标的方向词必须与该指标的中文名称写在同一分句" in system
    assert "不得用一句总述替多个指标下方向结论" in system


def _profile() -> ProviderProfile:
    return ProviderProfile(
        provider="report-writer-fixture",
        base_url="http://127.0.0.1:9999/v1",
        kind="attribution",
        model="test-report-writer",
        usage_schema="completion-usage-v1",
        tokens_per_input=2000,
        max_inputs=1,
        max_input_bytes=200000,
        max_attempts=1,
        verified=True,
        test_only=True,
        evidence_url="fixture://report-writer",
        evidence_sha256="0" * 64,
    )


def _draft() -> str:
    sections = [
        {
            "key": "scope",
            "paragraphs": [
                {
                    "text": "本报告的分析对象、期间、口径、币种和材料范围均取自冻结输入。",
                }
            ],
        },
        {
            "key": "executive_summary",
            "paragraphs": [
                {
                    "text": "已完成的检查在现有标准和证据范围内未触发，未形成已核实发现。",
                    "rule_codes": ["R01"],
                }
            ],
        },
        {
            "key": "financial_analysis",
            "paragraphs": [
                {
                    "text": "收入、成本和毛利的变化方向与幅度见本段登记的计算依据。",
                    "metric_refs": ["m01"],
                }
            ],
        },
        {
            "key": "checks_and_findings",
            "paragraphs": [
                {
                    "text": "R01 资产负债权益勾稽已完成，结果见规则记录。",
                    "rule_codes": ["R01"],
                }
            ],
        },
        {
            "key": "unresolved",
            "paragraphs": [
                {
                    "text": "部分检查因缺少判断标准或核验证据，尚不能判断，需补充材料。",
                }
            ],
        },
        {
            "key": "methodology",
            "paragraphs": [
                {
                    "text": "正文只组织已登记事实、确定性计算和证据，模型不参与改值。",
                }
            ],
        },
    ]
    return json.dumps({"sections": sections}, ensure_ascii=False)


def _response(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    assert body["temperature"] == 0
    assert body["stream"] is False
    return httpx.Response(
        200,
        json={
            "model": "test-report-writer",
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": _draft()},
                }
            ],
            "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
        },
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_report_body_is_model_written_validated_published_and_readable(context, tmp_path):
    bundle = inputs()
    profile = _profile()
    writer = ReportWriterSettings(
        profile=profile,
        max_output_tokens=300,
        timeout_s=5,
    )
    registry = ActionRegistry(
        [DiligenceAction("fake-key", transport=httpx.MockTransport(_response))]
    )
    run = await create_diligence(
        context.factory,
        input_sha256=bundle.sha256,
        request_id=uuid4(),
        namespace="p7-report-writing",
        budget_limits={"tokens": "30000", "tool_calls": "1", "replans": "2"},
        execution_config={
            "action_registry_version": registry_version(registry),
            "p7_report_writer": writer.model_dump(mode="json"),
        },
    )
    worker = RunWorker(
        context.factory,
        registry=registry,
        provider_root=str(tmp_path),
        workflow_enabled=True,
    )
    claimed = await core.claim_run(
        context.factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claimed
    await worker.execute_run(run.run_id, claimed[0])
    final = await core.get_run(context.factory, run.run_id)
    assert final.status.value == "succeeded"
    assert final.budget_snapshot["tokens"]["spent"] == "200"

    async with context.factory() as session:
        payload = await published_report(session, run.run_id)
        reader = ReaderDocument.model_validate(payload["reader"])
        assert reader.generation.configured_model == "test-report-writer"
        assert reader.generation.actual_model == "test-report-writer"
        assert reader.generation.usage.total_tokens == 200
        assert len(reader.sections) == 6
        assert reader.sections[2].title == "财务表现与变化分析"
        assert payload["report"]["status"] == "degraded"
        published = await verified_publication(session, run.run_id)
        assert published.source_run_id == run.run_id

        tampered = reader.model_copy(
            update={
                "sections": tuple(
                    section.model_copy(
                        update={
                            "paragraphs": tuple(
                                paragraph.model_copy(update={"text": "收入为 999999 百万美元。"})
                                if section.key == "financial_analysis"
                                else paragraph
                                for paragraph in section.paragraphs
                            )
                        }
                    )
                    if section.key == "financial_analysis"
                    else section
                    for section in reader.sections
                )
            }
        )
        with pytest.raises(ValueError, match="未登记或未计算"):
            validate_reader_document(tampered, analyze_diligence(bundle), bundle)

        causal = reader.model_copy(
            update={
                "sections": tuple(
                    section.model_copy(
                        update={
                            "paragraphs": (
                                section.paragraphs[0].model_copy(
                                    update={"text": "收入下降归因于竞争，已确认原因。"}
                                ),
                            )
                        }
                    )
                    if section.key == "financial_analysis"
                    else section
                    for section in reader.sections
                )
            }
        )
        with pytest.raises(ValueError, match="成因"):
            validate_reader_document(causal, analyze_diligence(bundle), bundle)
