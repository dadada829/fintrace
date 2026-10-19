"""真实 R12 金额接线、旧快照兼容及伪造/错配拒绝路径。"""

import copy
import hashlib
from decimal import Decimal
from uuid import uuid4

import pytest
from scripts import p5_admit_reviewed_policies as policies

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.inputs import DiligenceInputs
from app.diligence.narrative import NarrativeAmount
from app.grounding.text import verify_text_numbers
from app.rules.engine import InputUnavailableError, Selection


def saved(key="amzn-2025"):
    return DiligenceInputs.model_validate_json((policies.OUT / key / "inputs.json").read_bytes())


@pytest.mark.parametrize("key", ["amzn-2025", "orcl-2024"])
def test_real_policies_replay_and_preserve_every_unrelated_rule(key):
    current = saved(key)
    old_raw = (policies.previous_folder(key) / "inputs.json").read_bytes()
    previous = DiligenceInputs.model_validate_json(old_raw)
    # 空的新字段不参与序列化；旧输入、报告与其冻结身份仍能精确重放。
    assert "narrative_amounts" not in previous.model_dump(mode="json")
    assert previous.model_dump_json().encode() == old_raw
    old_report = DiligenceAnalysis.model_validate_json(
        (policies.previous_folder(key) / "report.json").read_bytes()
    )
    verify_diligence(old_report, previous)
    report = analyze_diligence(current)
    verify_diligence(report, current)
    expected = DiligenceAnalysis.model_validate_json(
        (policies.OUT / key / "report.json").read_bytes()
    )
    assert report == expected
    assert render_diligence(report).unbound_occurrences == 0
    assert current.target == previous.target
    assert current.policy.divergence_threshold is None
    before = {(r.code, r.period): r for r in old_report.rules}
    changed = []
    for r in report.rules:
        prior = before[r.code, r.period]
        if r.outcome != prior.outcome:
            changed.append((r.code, str(prior.outcome), str(r.outcome)))
        else:
            assert (r.reason, r.inputs, r.measures, r.qualification_hashes) == (
                prior.reason,
                prior.inputs,
                prior.measures,
                prior.qualification_hashes,
            )
    assert changed == [("R12", "unassessed", "triggered")]
    for amount in current.narrative_amounts:
        assert amount.annotation_actor == "codex"
        assert amount.sha256 in current.policy.qualification_hashes
        assert any(
            c.source == amount.source
            and any(
                x.source_id == amount.fact_id for x in report.claims if x.claim_id in c.claim_ids
            )
            for c in report.citations
        )


def test_five_real_amounts_keep_magnitude_and_eps_basis():
    amounts = [a for key in ("amzn-2025", "orcl-2024") for a in saved(key).narrative_amounts]
    assert [a.value * a.scale for a in amounts] == [
        Decimal("1400000000"),
        Decimal("1000000000"),
        Decimal(".10"),
        Decimal(".10"),
        Decimal("434000000"),
    ]
    assert [a.per_share_basis for a in amounts] == [None, None, "basic", "diluted", None]
    assert len({a.fact_id for a in amounts}) == 5
    assert [a.unit for a in amounts] == [
        "billion USD",
        "billion USD",
        "USD/share",
        "USD/share",
        "million USD",
    ]


@pytest.mark.parametrize(
    "changed", ["value", "scale", "unit", "basis", "partial_token", "date_as_money", "currency"]
)
def test_real_amount_mutations_are_rejected(changed):
    amount = saved().narrative_amounts[0].model_dump(mode="json")
    if changed == "value":
        amount["value"] = "14"
    elif changed == "scale":
        amount["scale"] = 10**6
    elif changed == "unit":
        amount["unit"] = "USD"
    elif changed == "basis":
        amount["per_share_basis"] = "basic"
    elif changed == "partial_token":
        amount["start"] += 2
        amount["value"] = "4"
    elif changed == "currency":
        amount["currency"] = "CAD"
    else:
        amount["start"] = amount["source"]["raw_text"].index("2025")
        amount["end"] = amount["start"] + 4
        amount["value"] = "2025"
        amount["scale"] = 1
        amount["unit"] = "USD"
    with pytest.raises(ValueError):
        NarrativeAmount.model_validate(amount)


@pytest.mark.parametrize(
    "changed",
    ["qualification", "entity", "period", "doc", "duplicate", "collision", "text_binding"],
)
def test_amount_cannot_escape_frozen_target_or_binding(changed):
    original = saved()
    data = original.model_dump(mode="json")
    a = data["narrative_amounts"][0]
    if changed == "qualification":
        data["policy"]["qualification_hashes"].remove(original.narrative_amounts[0].sha256)
    elif changed == "entity":
        a["entity_id"] = str(uuid4())
    elif changed == "period":
        a["period"] = next(
            p.model_dump(mode="json")
            for p in original.target.snapshot.analysis.periods
            if p.kind == "duration" and p != original.narrative_amounts[0].period
        )
    elif changed == "doc":
        a["source"]["doc_id"] = str(uuid4())
    elif changed == "duplicate":
        data["narrative_amounts"].append(copy.deepcopy(a))
    elif changed == "collision":
        a["fact_id"] = str(original.target.snapshot.facts[0].fact_id)
    else:
        binding = next(n for n in data["text_numbers"] if n["fact_id"] == a["fact_id"])
        binding["end"] -= 1
    # 除缺资格的用例外，刷新金额摘要，确保拒绝的不是恰巧遗留的 hash。
    if changed != "qualification":
        modified = NarrativeAmount.model_validate(a)
        data["policy"]["qualification_hashes"].append(modified.sha256)
    with pytest.raises(ValueError):
        DiligenceInputs.model_validate(data)


def test_identical_eps_values_cannot_swap_character_positions():
    current = saved()
    data = current.model_dump(mode="json")
    eps = [a for a in current.narrative_amounts if a.per_share_basis]
    for n in data["text_numbers"]:
        if n["fact_id"] == str(eps[0].fact_id):
            n["fact_id"] = str(eps[1].fact_id)
        elif n["fact_id"] == str(eps[1].fact_id):
            n["fact_id"] = str(eps[0].fact_id)
    with pytest.raises(ValueError):
        DiligenceInputs.model_validate(data)


@pytest.mark.parametrize("suffix", ["% billion", " trillion"])
def test_unsupported_money_units_cannot_be_assumed_to_be_dollars(suffix):
    data = saved().narrative_amounts[0].model_dump(mode="json")
    text = data["source"]["raw_text"]
    text = text[: data["end"]] + suffix + text[data["end"] + len(" billion") :]
    data["source"].update(
        raw_text=text, raw_sha256=hashlib.sha256(text.encode()).hexdigest(), end=len(text)
    )
    data["scale"] = 1
    data["unit"] = "USD"
    if suffix.startswith("%"):
        data["end"] += 1
        data["value"] = "0.014"
        data["scale"] = 10**9
        data["unit"] = "billion USD"
    with pytest.raises(ValueError):
        NarrativeAmount.model_validate(data)


@pytest.mark.parametrize("resource", ["facts", "text_bytes", "snapshot_bytes"])
def test_new_amounts_are_counted_in_resource_limits(resource):
    current = saved()
    data = current.model_dump(mode="json")
    previous = DiligenceInputs.model_validate_json(
        (policies.previous_folder("amzn-2025") / "inputs.json").read_bytes()
    )
    if resource == "snapshot_bytes":
        data["resources"]["max_snapshot_bytes"] = len(previous.model_dump_json().encode())
    else:
        data["resources"]["max_" + resource] = getattr(previous.resources, "max_" + resource)
    with pytest.raises(ValueError, match=resource):
        DiligenceInputs.model_validate(data)


def test_text_verification_and_table_selection_keep_separate_sources():
    current = saved()
    for d in current.disclosures:
        verify_text_numbers(d.source, current)
    amount = current.narrative_amounts[0]
    with pytest.raises(InputUnavailableError, match="缺失"):
        Selection(current, amount.period, []).fact("narrative", amount.metric_code)
    # 即使绕过模型构造，数字核验仍拒绝没有冻结资格的段落事实。
    policy = current.policy.model_copy(
        update={
            "qualification_hashes": tuple(
                h for h in current.policy.qualification_hashes if h != amount.sha256
            )
        }
    )
    invalid = current.model_copy(update={"policy": policy})
    with pytest.raises(ValueError, match="已冻结事实"):
        verify_text_numbers(amount.source, invalid)


def test_tampered_claim_and_missing_source_cannot_pass_report_exit():
    current = saved()
    report = analyze_diligence(current)
    ids = {a.fact_id for a in current.narrative_amounts}
    claim = next(c for c in report.claims if c.source_id in ids)
    tampered = report.model_copy(
        update={
            "claims": tuple(
                c.model_copy(update={"scale": 1}) if c == claim else c for c in report.claims
            )
        }
    )
    with pytest.raises(ValueError, match="重放不一致"):
        verify_diligence(tampered, current)
    missing = report.model_copy(
        update={
            "citations": tuple(c for c in report.citations if claim.claim_id not in c.claim_ids)
        }
    )
    with pytest.raises(ValueError, match="重放不一致"):
        verify_diligence(missing, current)
