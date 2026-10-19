"""两条真实披露的单位、全部数字和复核责任不能在准入准备中混淆。"""

import copy
import json
from decimal import Decimal

import pytest
from scripts import p5_prepare_policy_numbers as policy

EVIDENCE = json.loads((policy.BASE / "followup-v1/r12-full-evidence.json").read_bytes())


def test_real_financial_roles_keep_units_scales_and_duplicate_eps_distinct():
    amzn = policy.classify(EVIDENCE[0]["full_block_text"], "amzn-2025")
    oracle = policy.classify(EVIDENCE[1]["full_block_text"], "orcl-2024")
    assert len(amzn) == 12 and len(oracle) == 6
    money = [n for n in amzn + oracle if n["candidate_kind"] == "financial"]
    assert [Decimal(n["absolute_value"]) for n in money] == [
        Decimal("1400000000"),
        Decimal("1000000000"),
        Decimal("0.10"),
        Decimal("0.10"),
        Decimal("434000000"),
    ]
    assert [n["unit"] for n in money] == ["USD", "USD", "USD/share", "USD/share", "USD"]
    assert len({n["metric_role"] for n in money}) == 5
    assert all(n["fact_id"] is None for n in money)


@pytest.mark.parametrize(
    "changed", ["extra_amount", "extra_year", "scale", "value", "date", "duplicate"]
)
def test_real_quote_mutations_cannot_hide_unclassified_numbers(changed):
    text = EVIDENCE[0]["full_block_text"]
    if changed == "extra_amount":
        text += " Additional expense was $ 7 million."
    elif changed == "extra_year":
        text += " Reference 2026."
    elif changed == "scale":
        text = text.replace("1.4 billion", "1.4 million")
    elif changed == "value":
        text = text.replace("1.4 billion", "1.5 billion")
    elif changed == "date":
        text = text.replace("January 1, 2025", "January 32, 2025")
    else:
        text += " or $ 0.10 per basic share"
    with pytest.raises(ValueError):
        policy.classify(text, "amzn-2025")


@pytest.mark.parametrize("changed", ["actor", "impact", "source", "block", "candidate"])
def test_real_review_cannot_be_reassigned_or_detached(changed):
    case = EVIDENCE[0]
    review = json.loads((policy.PACKET / "reviews/round-001/review.json").read_bytes())
    candidate = next(
        c
        for c in map(json.loads, (policy.PACKET / "candidates.jsonl").read_bytes().splitlines())
        if c["case_id"] == case["case_id"]
    )
    policy.verify_review(case, review, candidate)
    review = copy.deepcopy(review)
    field, value = {
        "actor": ("review_actor", "codex"),
        "impact": ("impact_judgment", "unknown"),
        "source": ("source_sha256", "0" * 64),
        "block": ("reviewed_narrative_sha256", "0" * 64),
        "candidate": ("candidate_sha256", "0" * 64),
    }[changed]
    review[field] = value
    with pytest.raises(ValueError, match="真实复核"):
        policy.verify_review(case, review, candidate)


def test_readiness_replays_without_publishing_unbound_disclosures():
    actual = policy.build_payloads()
    assert all((policy.OUT / name).read_bytes() == raw for name, raw in actual.items())
    summary = json.loads(actual["summary.json"])
    assert summary["classified_number_occurrences"] == 18
    assert summary["financial_number_occurrences"] == 5
    assert summary["date_number_occurrences"] == 13
    assert summary["qualified_financial_bindings_added"] == 0
    assert summary["runtime_disclosures_admitted"] == 0
    assert summary["model_send_attempts"] == 0
