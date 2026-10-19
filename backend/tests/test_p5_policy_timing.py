"""真实 Microsoft 未来变更原文的工程边界；不生成业务 gold 或用户回执。"""

import copy
import hashlib
import json
from datetime import date
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

import pytest
from scripts import p5_prepare_policy_negatives as negatives

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import AnalysisPeriod, FactsSnapshot, NarrativeSource, SnapshotArtifact
from app.diligence.inputs import DiligenceInputs, Disclosure, ReviewReceipt, TextNumber
from app.diligence.narrative import NUMBER, NarrativeAmount
from app.runs.canonical import canonical_args_sha256
from tests.test_p5_business import inputs as base_inputs


def receipt(data):
    return ReviewReceipt(
        source_sha256=data["source"].raw_sha256,
        proposition_sha256=canonical_args_sha256(
            {
                k: v.model_dump(mode="json") if hasattr(v, "model_dump") else v
                for k, v in data.items()
                if k != "receipt"
            }
        ),
        actor="codex-engineering-fixture",
        version="adr-0058-boundary-v1",
        mode="qualified_automatic",
        reason="仅验证真实原文的工程接线，不是独立业务复核",
    )


def future_inputs(*, realized=False):
    base = base_inputs()
    case = json.loads((negatives.OUT / "cases.json").read_bytes())[4]
    evidence = case["additional_evidence"][0]
    text = evidence["text"]
    period = AnalysisPeriod(kind="duration", start="2021-07-01", end="2022-06-30")
    effective = AnalysisPeriod(kind="duration", start="2022-07-01", end="2023-06-30")
    sources_folder = negatives.OUT
    source_id = "msft-2022"
    disclosed_on = "2022-07-28"
    measurement = "forecast"
    if realized:
        sources_folder = negatives.events.OUT
        source_id = "msft-2023"
        case = json.loads((sources_folder / "cases.json").read_bytes())[0]
        evidence = case["source_fragments"][0]
        # 只取完整可定位的运营利润影响片段；不声称覆盖其余净利润及共同 EPS。
        text = evidence["text"][: evidence["text"].index(" and net income")]
        period, disclosed_on, measurement = effective, "2023-07-27", "realized"
    entity = uuid5(NAMESPACE_URL, "fintrace:test:msft-policy-timing")
    doc = base.target.snapshot.analysis.documents[0].model_copy(
        update={
            "doc_id": uuid5(entity, f"{source_id}-engineering-source"),
            "file_sha256": case["source_sha256"],
            "original_bytes": len(
                (
                    negatives.ROOT
                    / next(
                        s["local_path"]
                        for s in json.loads((sources_folder / "sources.json").read_bytes())
                        if s["source_id"] == source_id
                    )
                ).read_bytes()
            ),
        }
    )
    snapshot = FactsSnapshot(
        analysis=base.target.snapshot.analysis.model_copy(
            update={"entity_id": entity, "periods": (period,), "documents": (doc,)}
        ),
        environment=base.target.snapshot.environment,
        decimal_policy=base.target.snapshot.decimal_policy,
        facts=(),
    )
    source = NarrativeSource(
        doc_id=doc.doc_id,
        file_sha256=doc.file_sha256,
        chunk_id=uuid5(doc.doc_id, "engineering-chunk"),
        block_ids=(uuid5(doc.doc_id, "engineering-block"),),
        start=0,
        end=len(text),
        raw_text=text,
        raw_sha256=hashlib.sha256(text.encode()).hexdigest(),
        source_anchor=evidence["source_anchor"],
    )
    context = {
        "event_key": "server-network-useful-life-2022",
        "timing": "effective_in_period" if realized else "announced_future",
        "effective_period": effective.model_dump(mode="json"),
        "impact_measurement": measurement,
        "disclosed_on": disclosed_on,
        "source_start": text.index("This change in accounting estimate"),
        "source_end": text.index("Based on the carrying"),
        "annotation_actor": "codex-engineering-fixture",
        "annotation_version": "adr-0058-v1",
    }
    data = {
        "entity_id": str(entity),
        "period": period,
        "rule_code": "R12",
        "source": source,
        "classification": "policy_changed",
        "material": True,
        "change_context": context,
    }
    disclosure = Disclosure(**data, receipt=receipt(data))
    money = next(m for m in NUMBER.finditer(text) if m[0] == "3.7")
    amount = NarrativeAmount(
        fact_id=uuid5(entity, f"{measurement}-operating-income"),
        entity_id=entity,
        metric_code="policy_change_operating_income",
        scope=snapshot.analysis.scope,
        period=effective,
        value=Decimal("3.7"),
        unit="billion USD",
        scale=10**9,
        source=source,
        start=money.start(),
        end=money.end(),
        annotation_actor="codex-engineering-fixture",
        annotation_version="adr-0058-v1",
        impact_measurement=measurement,
    )
    numbers = tuple(
        TextNumber(
            source_sha256=source.raw_sha256,
            start=m.start(),
            end=m.end(),
            kind="financial" if m[0] == "3.7" else "date",
            fact_id=amount.fact_id if m[0] == "3.7" else None,
        )
        for m in NUMBER.finditer(text)
    )
    policy = base.policy.model_dump(mode="json")
    policy.update(
        information_cutoff=disclosed_on,
        policy_change_scope="current_and_announced_future",
        qualification_hashes=[
            disclosure.receipt.sha256,
            amount.sha256,
            *(n.sha256 for n in numbers),
        ],
    )
    resources = base.resources.model_dump(mode="json")
    resources.update(
        max_facts=2,
        max_original_bytes=doc.original_bytes,
        max_text_bytes=10000,
        max_snapshot_bytes=100000,
        max_report_bytes=100000,
    )
    return DiligenceInputs(
        target=SnapshotArtifact(snapshot_sha256=snapshot.sha256, snapshot=snapshot),
        policy=policy,
        resources=resources,
        disclosures=(disclosure,),
        text_numbers=numbers,
        narrative_amounts=(amount,),
    )


def reseal(data):
    """使拒绝路径验证语义，避免仅因旧 hash 恰巧失败。"""
    qualifications = []
    for d in data["disclosures"]:
        d["receipt"]["proposition_sha256"] = canonical_args_sha256(
            {k: v for k, v in d.items() if k != "receipt"}
        )
        qualifications.append(ReviewReceipt.model_validate(d["receipt"]).sha256)
    qualifications.extend(
        NarrativeAmount.model_validate(a).sha256 for a in data.get("narrative_amounts", ())
    )
    qualifications.extend(TextNumber.model_validate(n).sha256 for n in data["text_numbers"])
    data["policy"]["qualification_hashes"] = qualifications
    return DiligenceInputs.model_validate(data)


def test_real_future_quote_triggers_but_amount_is_a_forecast_for_effective_year():
    current = future_inputs()
    report = analyze_diligence(current)
    verify_diligence(report, current)
    r12 = next(r for r in report.rules if r.code == "R12")
    assert r12.outcome == "triggered"
    assert len(report.policy_changes) == 1
    notice = report.policy_changes[0]
    assert notice.reporting_period.end == date(2022, 6, 30)
    assert notice.context.effective_period.end == date(2023, 6, 30)
    assert notice.context.impact_measurement == "forecast"
    assert len(report.claims) == 1 and report.claims[0].period == notice.context.effective_period
    assert report.claims[0].value * report.claims[0].scale == Decimal("3700000000")
    markdown = render_diligence(report)
    assert "已宣布未来重大变更" in markdown.markdown
    assert "生效期间 `2022-07-01` 至 `2023-06-30`" in markdown.markdown
    assert markdown.markdown.count("预测影响，尚未实现") == 2
    assert "已实现影响" not in markdown.markdown and markdown.unbound_occurrences == 0
    assert all(d.receipt.actor == "codex-engineering-fixture" for d in current.disclosures)


@pytest.mark.parametrize(
    "changed",
    [
        "missing_context",
        "old_policy",
        "future_as_realized",
        "current_as_future",
        "source_bounds",
        "effective_point",
        "amount_realized",
        "missing_measurement",
        "wrong_amount_period",
        "cutoff",
        "before_report",
        "context_on_audit",
    ],
)
def test_mismatched_timing_cannot_pass_even_with_refreshed_receipts(changed):
    data = future_inputs().model_dump(mode="json")
    d = data["disclosures"][0]
    context = d["change_context"]
    if changed == "missing_context":
        del d["change_context"]
    elif changed == "old_policy":
        del data["policy"]["policy_change_scope"]
    elif changed == "future_as_realized":
        context["impact_measurement"] = "realized"
    elif changed == "current_as_future":
        context["timing"] = "effective_in_period"
    elif changed == "source_bounds":
        context["source_end"] = len(d["source"]["raw_text"]) + 1
    elif changed == "effective_point":
        context["effective_period"].update(kind="point_in_time", start=None)
    elif changed == "amount_realized":
        data["narrative_amounts"][0]["impact_measurement"] = "realized"
    elif changed == "missing_measurement":
        del data["narrative_amounts"][0]["impact_measurement"]
    elif changed == "wrong_amount_period":
        data["narrative_amounts"][0]["period"] = d["period"]
    elif changed == "cutoff":
        data["policy"]["information_cutoff"] = "2022-07-27"
    elif changed == "before_report":
        context["disclosed_on"] = "2022-06-29"
    else:
        d.update(rule_code="R11", classification="unmodified")
    with pytest.raises(ValueError):
        reseal(data)


@pytest.mark.parametrize("material,outcome", [(None, "unassessed"), (False, "clear")])
def test_future_timing_does_not_invent_materiality(material, outcome):
    data = future_inputs().model_dump(mode="json")
    data["disclosures"][0]["material"] = material
    report = analyze_diligence(reseal(data))
    assert next(r for r in report.rules if r.code == "R12").outcome == outcome
    assert "已宣布未来重大变更" not in render_diligence(report).markdown


def test_different_event_materiality_is_not_a_conflict_but_same_event_conflicts():
    data = future_inputs().model_dump(mode="json")
    other = copy.deepcopy(data["disclosures"][0])
    other["change_context"]["event_key"] = "different-reviewed-event-engineering-mutation"
    other["material"] = False
    data["disclosures"].append(other)
    report = analyze_diligence(reseal(data))
    assert next(r for r in report.rules if r.code == "R12").outcome == "triggered"
    assert len(report.policy_changes) == 1  # 非重大事件不能作为触发的支持证据。
    other["change_context"]["event_key"] = data["disclosures"][0]["change_context"]["event_key"]
    conflict = analyze_diligence(reseal(data))
    assert next(r for r in conflict.rules if r.code == "R12").reason == "source_conflict"


def test_report_replay_rejects_forecast_relabeling_and_omitted_notice():
    current = future_inputs()
    report = analyze_diligence(current)
    notice = report.policy_changes[0]
    forged = notice.model_copy(
        update={"context": notice.context.model_copy(update={"impact_measurement": "realized"})}
    )
    for notices in [(), (forged,)]:
        with pytest.raises(ValueError, match="重放不一致"):
            verify_diligence(report.model_copy(update={"policy_changes": notices}), current)


def test_announcement_and_actual_share_event_identity_without_merging_measurements():
    announcement = future_inputs()
    actual = future_inputs(realized=True)
    first, second = (analyze_diligence(b).policy_changes[0] for b in (announcement, actual))
    assert first.dependency_key == second.dependency_key
    assert first.context.effective_period == second.context.effective_period
    assert first.source_sha256 != second.source_sha256
    assert first.context.impact_measurement == "forecast"
    assert second.context.impact_measurement == "realized"
    report = analyze_diligence(actual)
    verify_diligence(report, actual)
    rendered = render_diligence(report)
    assert "当期生效变更" in rendered.markdown and "已实现影响" in rendered.markdown
    assert "预测影响" not in rendered.markdown
    assert rendered.unbound_occurrences == 0


def test_equal_realized_table_number_cannot_replace_a_forecast_quote_amount():
    from app.grounding.text import verify_text_numbers

    current = future_inputs()
    amount = current.narrative_amounts[0]
    table = base_inputs().target.snapshot.facts[0]
    table = table.model_copy(
        update={
            "fact_id": amount.fact_id,
            "value": amount.value,
            "source": table.source.model_copy(
                update={
                    "doc_id": amount.source.doc_id,
                    "file_sha256": amount.source.file_sha256,
                }
            ),
        }
    )
    target = current.target.model_copy(
        update={"snapshot": current.target.snapshot.model_copy(update={"facts": (table,)})}
    )
    # 故意绕过构造模拟出口篡改：即便数值、文档及 fact_id 都相同也必须拒绝。
    tampered = current.model_copy(update={"target": target, "narrative_amounts": ()})
    with pytest.raises(ValueError, match="已冻结事实"):
        verify_text_numbers(amount.source, tampered)


def test_realized_context_cannot_extend_into_a_future_reporting_period():
    data = future_inputs(realized=True).model_dump(mode="json")
    data["disclosures"][0]["change_context"]["effective_period"]["end"] = "2024-06-30"
    data["narrative_amounts"][0]["period"]["end"] = "2024-06-30"
    with pytest.raises(ValueError, match="已实现影响不能覆盖"):
        reseal(data)
