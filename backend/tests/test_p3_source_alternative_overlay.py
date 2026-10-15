"""真实两题与负责人绑定收据；来源增补只能追加，不能绕过批准或更改问题。"""

import copy
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import Case
from scripts.p3_source_alternative_overlay import apply_to_cases, approved_packet
from scripts.p3_source_dispute_audit import train_case

FIXTURE = Path(__file__).parent / "fixtures/p3/source-alternative-approved-train-v1.zip"


@pytest.fixture
def data(tmp_path):
    with zipfile.ZipFile(FIXTURE) as archive:
        archive.extractall(tmp_path)
    packet, _ = approved_packet(tmp_path / "packet")
    cases = {
        v["gold_id"]: Case.model_validate_json(json.dumps(v))
        for v in json.loads((tmp_path / "base-train-cases.json").read_bytes())["cases"]
    }
    catalog = SourceCatalog.model_validate_json((tmp_path / "base-catalog.json").read_bytes())
    return tmp_path, packet, cases, catalog


def test_approved_actual_cases_keep_all_fields_and_append_one_disclosure_alternative(data):
    _, packet, cases, catalog = data
    old = {k: c.model_dump(mode="json") for k, c in cases.items()}
    before_catalog = catalog.model_dump(mode="json")
    overlay, derived = apply_to_cases(cases, catalog, packet)
    assert {k: c.model_dump(mode="json") for k, c in cases.items()} == old
    assert catalog.model_dump(mode="json") == before_catalog
    assert len(derived.units) == len(catalog.units) + 1
    assert derived.units[:-1] == catalog.units
    for key, case in overlay.items():
        result = case.model_dump(mode="json")
        assert {k: v for k, v in result.items() if k != "evidence_groups"} == {
            k: v for k, v in old[key].items() if k != "evidence_groups"
        }
        for original, current in zip(cases[key].evidence_groups, case.evidence_groups, strict=True):
            if original.group_id != "disclosure":
                assert current == original
            else:
                assert current.alternatives[:-1] == original.alternatives
                assert len(current.alternatives) == 2
                assert (
                    current.alternatives[-1].locator.source_anchor == "html[1]>body[1]>div[191]#1"
                )


@pytest.mark.parametrize(
    "change", ["missing", "role", "packet_hash", "questions", "response", "scope"]
)
def test_receipt_must_be_owner_approval_of_exact_packet_and_questions(data, change):
    directory, *_ = data
    path = directory / "packet/review-receipt.json"
    receipt = json.loads(path.read_bytes())
    if change == "missing":
        path.unlink()
    else:
        key, value = {
            "role": ("reviewer_role", "engineer"),
            "packet_hash": ("packet_sha256", "0" * 64),
            "questions": ("question_ids", []),
            "response": ("actual_owner_response", "待复核"),
            "scope": ("approved_scope", "replace_all"),
        }[change]
        receipt[key] = value
        path.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(ValueError, match="owner_approval"):
        approved_packet(directory / "packet")


@pytest.mark.parametrize(
    "name", ["alternatives.json", "review.md", "original.zip", "window-audit.json"]
)
def test_bound_packet_changes_are_rejected_before_applying(data, name):
    directory, *_ = data
    path = directory / "packet" / name
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="review_packet_changed"):
        approved_packet(directory / "packet")


def test_overlay_cannot_be_applied_twice(data):
    _, packet, cases, catalog = data
    overlay, derived = apply_to_cases(cases, catalog, packet)
    with pytest.raises(ValueError, match="duplicate_source_unit"):
        apply_to_cases(overlay, derived, packet)


@pytest.mark.parametrize("change", ["split", "query", "group", "source"])
def test_actual_case_drift_or_unapproved_source_is_rejected(data, change):
    _, packet, cases, catalog = data
    key = next(iter(cases))
    if change == "split":
        cases[key] = cases[key].model_copy(update={"split": "dev"})
    elif change == "query":
        cases[key] = cases[key].model_copy(update={"query": cases[key].query + "changed"})
    else:
        packet = copy.deepcopy(packet)
        if change == "group":
            packet["proposals"][0]["existing_alternatives"] = []
        else:
            packet["proposals"][0]["proposed_addition"]["document_id"] = "different"
    with pytest.raises(ValueError):
        apply_to_cases(cases, catalog, packet)


@pytest.mark.parametrize("query", ["unknown-dev", "unknown-holdout"])
def test_unapproved_id_is_rejected_without_decoding_gold(query):
    with pytest.raises(ValueError, match="non_train_query_forbidden"):
        train_case(b"not JSON", query, set())
