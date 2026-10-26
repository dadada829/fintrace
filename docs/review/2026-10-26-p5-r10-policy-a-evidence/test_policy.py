"""已采纳 A 政策的精确边界、范围和真实四案归属；不连接数据库。"""

# 固定目录先进入搜索路径；assert 仅用于测试。
# ruff: noqa: S101

import copy
import sys
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_policy import BASE, CASES, ROOT, assignment, build, classify, load, sha, validate_policy

from app.diligence.contracts import FactsSnapshot, SnapshotArtifact


@pytest.mark.parametrize(
    "amount,index",
    [
        ("0.000000001", 0),
        ("99999999.999999999", 0),
        ("100000000", 1),
        ("999999999.999999999", 1),
        ("1000000000", 2),
        ("9999999999.999999999", 2),
        ("10000000000", 3),
        ("99999999999.999999999", 3),
        ("100000000000", 4),
        ("999999999999999999999", 4),
    ],
)
def test_all_exact_boundaries_go_to_right_band(amount, index):
    policy = load(BASE / "policy.json")
    with localcontext() as context:
        context.prec = 6
        assert classify(Decimal(amount), "USD", policy) == policy["bands"][index]["label"]


@pytest.mark.parametrize(
    "amount", [None, Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
def test_missing_nonpositive_or_nonfinite_revenue_is_unassigned(amount):
    assert classify(amount, "USD", load(BASE / "policy.json")) is None


@pytest.mark.parametrize("currency", ["CNY", "usd", None])
def test_no_implicit_currency_conversion(currency):
    assert classify(Decimal("1000000000"), currency, load(BASE / "policy.json")) is None


@pytest.mark.parametrize("amount", [100000000, 1.0, True, "100000000"])
def test_non_decimal_input_is_rejected(amount):
    with pytest.raises(ValueError, match="Decimal"):
        classify(amount, "USD", load(BASE / "policy.json"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("peer_minimum", 3),
        ("peer_iqr_multiplier", "1.5"),
        ("company_profiles_approved", True),
        ("production_enabled", True),
        ("rubrik_common_saas_profile_deferred", False),
        ("cross_category_requires_separate_evidence", False),
    ],
)
def test_user_policy_choice_does_not_approve_other_parameters(field, value):
    policy = load(BASE / "policy.json")
    policy[field] = value
    with pytest.raises(ValueError, match="不批准"):
        validate_policy(policy)


def test_boundary_and_label_mutation_cannot_reuse_policy_identity():
    policy = load(BASE / "policy.json")
    for kind in ("boundary", "label"):
        changed = copy.deepcopy(policy)
        if kind == "boundary":
            changed["bands"][0]["upper"] = "90000000"
        else:
            changed["bands"][0]["label"] = "adr0063-a-v1:arbitrary"
        with pytest.raises(ValueError, match="偏离"):
            validate_policy(changed)


def test_four_actual_revenues_are_scaled_and_bound_without_profile_approval():
    values = build()
    assert values == load(BASE / "size-assignments.json")
    assert {v["ticker"]: v["revenue_usd"] for v in values} == {
        "S": "1001278000",
        "OKTA": "2919000000",
        "CRWD": "4812005000",
        "RBRK": "1316191000",
    }
    assert {v["candidate_size_band"] for v in values} == {"adr0063-a-v1:usd-revenue:1b-to-10b"}
    assert all(
        v["economic_group"] is None
        and not v["profile_receipt_issued"]
        and not v["business_peer_admitted"]
        and not v["new_human_profile_approval"]
        for v in values
    )


def test_scale_assignment_does_not_use_gross_profit():
    policy = load(BASE / "policy.json")
    artifact = SnapshotArtifact.model_validate_json((ROOT / CASES["CRWD"]).read_bytes())
    before = assignment("CRWD", artifact, policy)
    data = artifact.snapshot.model_dump(mode="json")
    for fact in data["facts"]:
        if fact["metric_code"] == "gross_profit":
            fact["value"] = fact["source"]["cell_value"] = "0"
            fact["source"]["raw_text"] = "0"
            fact["source"]["raw_sha256"] = sha(b"0")
    snapshot = FactsSnapshot.model_validate(data)
    changed = SnapshotArtifact(snapshot_sha256=snapshot.sha256, snapshot=snapshot)
    after = assignment("CRWD", changed, policy)
    assert before["candidate_size_band"] == after["candidate_size_band"]
    assert before["source_fact_id"] == after["source_fact_id"]
    assert before["snapshot_sha256"] != after["snapshot_sha256"]
