"""Task 4：真实 30 份元数据与 7 题公开 Gold 重放及隔离失败变体。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_split_gold as cli  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256, load_gold  # noqa: E402
from scripts.p3_protocol_contract import ProtocolGates  # noqa: E402
from scripts.p3_seal_contract import AccessEvent, Boundary  # noqa: E402
from scripts.p3_seal_holdout import (  # noqa: E402
    CandidateInput,
    GuardReceipt,
    GuidelineReceipt,
    RunBinding,
    candidate_input,
    policy_sha256,
)
from scripts.p3_split_contract import (  # noqa: E402
    DocumentPlan,
    QuestionRegistration,
    SplitArtifact,
    SplitRoster,
    audit_registry,
    make_document_plan,
    register_gold,
    split_readiness,
)

DOCS = ROOT / "docs/evaluation/p3"
FIXTURES = ROOT / "backend/tests/fixtures/p3"


@pytest.fixture
def data():
    plan = DocumentPlan.model_validate(json.loads((DOCS / "document-split-v1.json").read_bytes()))
    gold, digest = load_gold(
        FIXTURES / "public-gold-v2.json",
        FIXTURES / "public-gold-v2.access.json",
        operator="engineer",
    )
    return plan, gold, digest, register_gold(plan, gold, digest)


def test_real_split_golden_and_fixed_denominators(data):
    plan, _, _, rows = data
    stored = SplitArtifact.model_validate(json.loads((DOCS / "split-v1.json").read_bytes()))
    assert audit_registry(plan, rows) == stored.audit
    assert stored.audit["unique_documents"] == 30
    assert [stored.audit["matrix"][s]["documents"] for s in ("train", "dev", "holdout")] == [
        14,
        10,
        6,
    ]
    assert [
        stored.audit["matrix"][s]["retrieval_questions"] for s in ("train", "dev", "holdout")
    ] == [4, 0, 0]
    assert len(rows) == 7 and sum(len(row.evidence_spaces) for row in rows) == 11
    assert stored.audit["qualified_holdout_documents_declared"] == 0
    assert stored.audit["holdout_minimum"] == 6
    assert all(not values for values in stored.audit["document_family_intersections"].values())
    assert all(not values for values in stored.audit["query_family_intersections"].values())
    assert not stored.task4_formal_ready and not stored.formal_acceptance


@pytest.mark.parametrize(
    "model,name",
    (
        (SplitRoster, "split-roster-v1"),
        (DocumentPlan, "document-split-v1"),
        (SplitArtifact, "split-v1"),
        (Boundary, "private-boundary-v1"),
        (AccessEvent, "private-access-event-v1"),
        (RunBinding, "private-run-binding-v1"),
        (GuidelineReceipt, "guideline-pilot-receipt-v1"),
        (GuardReceipt, "private-live-guard-receipt-v1"),
        (CandidateInput, "private-candidate-input-v1"),
    ),
)
def test_split_and_private_schemas_are_byte_frozen(model, name):
    expected = (json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n").encode()
    assert (DOCS / f"{name}.schema.json").read_bytes() == expected


def test_row_order_and_duplicate_link_order_do_not_change_plan(data):
    plan, _, _, _ = data
    raw = plan.roster.model_dump(mode="json")
    raw["documents"].reverse()
    assert make_document_plan(SplitRoster.model_validate(raw)).model_dump() == plan.model_dump()
    raw["document_links"] = [{"left": "aapl-2025", "right": "ashare-000001-2024"}]
    first = make_document_plan(SplitRoster.model_validate(raw))
    raw["document_links"] += [{"left": "ashare-000001-2024", "right": "aapl-2025"}]
    assert make_document_plan(SplitRoster.model_validate(raw)).model_dump() == first.model_dump()


def test_mirror_does_not_inflate_document_denominator(data):
    plan, _, _, _ = data
    raw = plan.roster.model_dump(mode="json")
    alias = deepcopy(next(d for d in raw["documents"] if d["document_id"] == "aapl-2025"))
    alias["document_id"] = "aapl-same-bytes-mirror"
    alias["family_id"] = "separately-named-mirror"
    raw["documents"].append(alias)
    revised = make_document_plan(SplitRoster.model_validate(raw))
    audit = audit_registry(revised, [])
    assert audit["unique_documents"] == 30 and audit["holdout_minimum"] == 6
    assert audit["matrix"]["train"]["source_variants"] == 15
    assert revised.index()[alias["document_id"]].group_id == revised.index()["aapl-2025"].group_id


@pytest.mark.parametrize("method", ("family", "bytes", "relation", "report"))
def test_whole_family_conflict_is_rejected_before_gold_read(data, method):
    plan, _, _, _ = data
    raw = plan.roster.model_dump(mode="json")
    apple = next(d for d in raw["documents"] if d["document_id"] == "aapl-2025")
    msft = next(d for d in raw["documents"] if d["document_id"] == "msft-2025")
    if method == "family":
        msft["family_id"] = apple["family_id"].upper()
    elif method == "relation":
        raw["document_links"] = [{"left": apple["document_id"], "right": msft["document_id"]}]
    else:
        msft["entity_key"], msft["report_year"] = apple["entity_key"], apple["report_year"]
        if method == "bytes":
            msft["source_sha256"] = apple["source_sha256"]
    with pytest.raises(ValueError):
        make_document_plan(SplitRoster.model_validate(raw))


def test_cross_document_question_requires_pre_registered_related_group(data):
    plan, _, _, rows = data
    raw = rows[0].model_dump(mode="json")
    raw["document_ids"] = ["aapl-2025", "ashare-000001-2024"]
    raw["allowed_document_ids"] = raw["document_ids"]
    row = QuestionRegistration.model_validate(raw)
    with pytest.raises(ValueError, match="出题前"):
        audit_registry(plan, [row])
    roster = plan.roster.model_dump(mode="json")
    roster["document_links"] = [{"left": "aapl-2025", "right": "ashare-000001-2024"}]
    related = make_document_plan(SplitRoster.model_validate(roster))
    assert audit_registry(related, [row])["matrix"]["train"]["questions"] == 1


@pytest.mark.parametrize("explicit", (False, True))
def test_near_duplicate_query_family_cannot_cross_split(data, explicit):
    plan, _, _, rows = data
    raw = rows[0].model_dump(mode="json")
    raw.update(
        gold_id="dev-negative",
        split="dev",
        document_ids=["msft-2025"],
        allowed_document_ids=["msft-2025"],
        kind=None,
        control_category="no_evidence",
        evidence_spaces=[],
    )
    raw["query_family"] = "near-duplicate-other-name" if explicit else rows[0].query_family.upper()
    second = QuestionRegistration.model_validate(raw)
    if explicit:
        roster = plan.roster.model_dump(mode="json")
        roster["query_family_links"] = [
            {"left": rows[0].query_family, "right": raw["query_family"]}
        ]
        plan = make_document_plan(SplitRoster.model_validate(roster))
    with pytest.raises(ValueError, match="query family"):
        audit_registry(plan, [rows[0], second])


def test_adding_31st_report_recalculates_minimum_seven(data):
    plan, _, _, _ = data
    raw = plan.roster.model_dump(mode="json")
    row = deepcopy(raw["documents"][0])
    row.update(
        document_id="additional-year-regression",
        report_year=2030,
        family_id="additional-year-family",
        source_sha256=None,
        requested_split="train",
        exposure="seen",
    )
    raw["documents"].append(row)
    audit = audit_registry(make_document_plan(SplitRoster.model_validate(raw)), [])
    assert audit["unique_documents"] == 31 and audit["holdout_minimum"] == 7


def test_invalid_or_incomplete_metadata_cannot_be_dropped(data):
    plan, _, _, _ = data
    for mode in ("duplicate", "unknown_link", "bad_hash", "seen_holdout", "hash_identity_conflict"):
        raw = plan.roster.model_dump(mode="json")
        if mode == "duplicate":
            raw["documents"].append(deepcopy(raw["documents"][0]))
        elif mode == "unknown_link":
            raw["document_links"] = [{"left": "missing", "right": "aapl-2025"}]
        elif mode == "seen_holdout":
            raw["documents"][0]["requested_split"] = "holdout"
        elif mode == "hash_identity_conflict":
            raw["documents"][1]["source_sha256"] = raw["documents"][0]["source_sha256"]
        else:
            raw["documents"][0]["source_sha256"] = "not-a-digest"
        with pytest.raises(ValueError):
            SplitRoster.model_validate(raw)


def test_empty_slices_and_failed_questions_keep_denominators(data):
    plan, _, _, rows = data
    reasons = split_readiness(plan, rows)
    assert "qualified_unseen_holdout_ratio_below_20_percent" in reasons
    assert "dev/SEC/en/type_coverage_incomplete" in reasons
    assert "holdout/A_SHARE/zh/type_coverage_incomplete" in reasons
    assert audit_registry(plan, rows)["matrix"]["train"]["questions"] == 7
    with pytest.raises(ValueError):
        audit_registry(plan, [*rows, rows[0]])


@pytest.mark.parametrize("change", ("hash", "entity", "scope"))
def test_gold_cannot_resplit_or_replace_document_identity(data, change):
    plan, gold, digest, _ = data
    doc = gold.documents[0]
    fields = (
        {"source_sha256": "e" * 64}
        if change == "hash"
        else {"entity_key": "different"}
        if change == "entity"
        else {"split": "dev"}
    )
    revised = gold.model_copy(
        update={"documents": [doc.model_copy(update=fields), *gold.documents[1:]]}
    )
    with pytest.raises(ValueError):
        register_gold(plan, revised, digest)


@pytest.mark.parametrize("change", ("denominator", "incomplete", "ready", "plan"))
def test_rehashing_tampered_split_still_fails(change):
    raw = json.loads((DOCS / "split-v1.json").read_bytes())
    if change == "denominator":
        raw["audit"]["unique_documents"] = 20
    elif change == "incomplete":
        raw["incomplete"] = []
    elif change == "ready":
        raw["task4_formal_ready"] = True
    else:
        raw["document_plan"]["groups"][0]["split"] = "holdout"
    raw.pop("split_sha256")
    raw["split_sha256"] = canonical_sha256(raw)
    with pytest.raises(ValueError):
        SplitArtifact.model_validate(raw)


def test_binding_changes_do_not_create_policy_hash_cycle():
    raw = json.loads((DOCS / "lexical-ab-gates-v1.json").read_bytes())
    initial = policy_sha256(ProtocolGates.model_validate(raw))
    raw["bindings"] = dict.fromkeys(raw["bindings"], "e" * 64)
    assert policy_sha256(ProtocolGates.model_validate(raw)) == initial
    raw["budgets"]["narrative_lexical"] = 41
    assert policy_sha256(ProtocolGates.model_validate(raw)) != initial


def test_public_cli_formal_returns_incomplete_and_cannot_overwrite(tmp_path, monkeypatch, capsys):
    output = tmp_path / "split.json"
    argv = [
        "p3_split_gold.py",
        "audit",
        "--plan",
        str(DOCS / "document-split-v1.json"),
        "--gold",
        str(FIXTURES / "public-gold-v2.json"),
        "--access-manifest",
        str(FIXTURES / "public-gold-v2.access.json"),
        "--formal",
        "--output",
        str(output),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    assert cli.main() == 2
    assert json.loads(output.read_bytes()) == json.loads((DOCS / "split-v1.json").read_bytes())
    assert not json.loads(capsys.readouterr().out)["task4_formal_ready"]
    before = output.read_bytes()
    assert cli.main() == 1 and output.read_bytes() == before


def test_sealed_gold_is_denied_before_body_read(tmp_path, monkeypatch, capsys):
    sidecar = tmp_path / "access.json"
    sidecar.write_text(
        json.dumps(
            {
                "schema_version": "p3-gold-access-v1",
                "artifact_sha256": "a" * 64,
                "visibility": "sealed_holdout",
                "prepared_by": "project_owner",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p3_split_gold.py",
            "audit",
            "--plan",
            str(DOCS / "document-split-v1.json"),
            "--gold",
            str(tmp_path / "never-opened.json"),
            "--access-manifest",
            str(sidecar),
            "--output",
            str(tmp_path / "out.json"),
        ],
    )
    assert cli.main() == 1
    assert json.loads(capsys.readouterr().out)["error_type"] == "PermissionError"


@pytest.mark.parametrize(
    "field", ("rules", "runner_uid", "privileged_engineering_access_absent_record_sha256")
)
def test_missing_boundary_fields_never_pass(field):
    raw = {
        "schema_version": "p3-private-boundary-v1",
        "owner_uid": 0,
        "runner_uid": 2001,
        "scorer_uid": 2002,
        "engineer_uids": [1001],
        "privileged_engineering_access_absent_record_sha256": "a" * 64,
    }
    if field == "rules":
        raw["engineer_uids"] = [0]
    else:
        raw.pop(field)
    with pytest.raises(ValidationError):
        Boundary.model_validate(raw)


@pytest.mark.parametrize("count", (True, 50.0, 49, "50"))
def test_guideline_pilot_cannot_coerce_missing_or_wrong_counts(count):
    with pytest.raises(ValueError):
        GuidelineReceipt.model_validate(
            {
                "schema_version": "p3-guideline-pilot-receipt-v1",
                "status": "reviewed",
                "train_dev_questions": count,
                "independently_reviewed_artifact_sha256": "a" * 64,
            }
        )


def test_unknown_query_family_links_remain_incomplete_and_json_stable(data):
    plan, _, _, rows = data
    raw = plan.roster.model_dump(mode="json")
    raw["query_family_links"] = [{"left": "not-registered-yet", "right": rows[0].query_family}]
    plan = make_document_plan(SplitRoster.model_validate(raw))
    result = audit_registry(plan, rows)
    assert result == json.loads(json.dumps(result))
    assert "query_family_registration_incomplete" in split_readiness(plan, rows)


def test_candidate_projection_excludes_gold_truth_and_controls(data):
    _, gold, _, _ = data
    payload = candidate_input(gold).model_dump(mode="json")
    assert len(payload["requests"]) == 7
    assert all(
        set(row) == {"gold_id", "query", "allowed_document_ids"} for row in payload["requests"]
    )
    payload["requests"][0]["answer_slots"] = gold.cases[0].answer_slots[0].model_dump(mode="json")
    with pytest.raises(ValueError):
        CandidateInput.model_validate(payload)
