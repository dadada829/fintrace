"""F-01：正式协议预检必须拒绝删门、删绑定和非法摘要。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_protocol_contract as contract  # noqa: E402
from scripts.p3_prepare_protocol import proposal  # noqa: E402
from scripts.p3_protocol_contract import ProtocolGates  # noqa: E402

GATES = ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json"
BINDING_KEYS = (
    "source_roster_sha256",
    "split_sha256",
    "train_dev_corpus_sha256",
    "sealed_input_manifest_sha256",
    "candidate_matrix_sha256",
    "producer_model_config_sha256",
    "p2_approval_integrity_consumption_sha256",
    "isolation_roles_logs_and_consumption_entry_sha256",
)


def adopted_payload() -> dict[str, Any]:
    """只在内存填入契约测试摘要，不制作实际采纳或数据绑定。"""
    data = cast(dict[str, Any], json.loads(GATES.read_bytes()))
    data["status"] = "adopted-frozen"
    data["adoption"].update(
        lexical_experiment_rules="adopted",
        new_thresholds_and_policies="adopted",
        record_sha256="a" * 64,
    )
    data["bindings"] = dict.fromkeys(BINDING_KEYS, "b" * 64)
    return data


def test_original_review_probe_cannot_authorize_empty_gates_and_bindings():
    data = adopted_payload()
    data["adoption"]["record_sha256"] = "invalid"
    for section in ("bindings", "acceptance", "ceiling", "budgets", "dev_winner"):
        data[section] = {}
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


@pytest.mark.parametrize(
    "section",
    (
        "adoption",
        "gold",
        "budgets",
        "ceiling",
        "dev_winner",
        "acceptance",
        "holdout_independent",
        "consumption",
        "coverage",
        "denominators",
        "metrics",
        "producer_compatibility",
        "bindings",
        "invalidation",
    ),
)
def test_empty_required_sections_are_rejected(section):
    data = adopted_payload()
    data[section] = {}
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


@pytest.mark.parametrize("key", BINDING_KEYS)
def test_missing_binding_key_is_not_an_empty_iteration_success(key):
    data = adopted_payload()
    del data["bindings"][key]
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


@pytest.mark.parametrize("key", BINDING_KEYS)
def test_explicit_null_binding_is_incomplete_not_invalid_draft(key):
    data = adopted_payload()
    data["bindings"][key] = None
    gates = ProtocolGates.model_validate(data)
    assert gates.readiness() == []
    assert gates.readiness(require_bindings=True) == [f"数据绑定缺项：bindings.{key}"]


@pytest.mark.parametrize("value", ("invalid", "z" * 64, "A" * 64, "a" * 63, 123, True))
@pytest.mark.parametrize(
    "section,key",
    (
        ("adoption", "record_sha256"),
        ("bindings", "source_roster_sha256"),
        ("acceptance", "p2_v5_manifest_sha256"),
    ),
)
def test_digest_fields_reject_non_sha256_values(section, key, value):
    data = adopted_payload()
    data[section][key] = value
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


@pytest.mark.parametrize(
    "section,key",
    (
        ("budgets", "narrative_lexical"),
        ("ceiling", "recall_min"),
        ("dev_winner", "failed_max"),
        ("acceptance", "scope_contamination"),
        ("holdout_independent", "binary_int_gate"),
    ),
)
def test_missing_required_gate_is_rejected(section, key):
    data = adopted_payload()
    del data[section][key]
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


def test_unknown_binding_does_not_replace_a_required_binding():
    data = adopted_payload()
    data["bindings"]["source_roster_sha25"] = data["bindings"].pop("source_roster_sha256")
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


def test_complete_declared_protocol_passes_only_declaration_preflight():
    gates = ProtocolGates.model_validate(adopted_payload())
    assert gates.readiness(require_bindings=True) == []


def test_real_draft_preserves_adoption_and_binding_blockers():
    gates = ProtocolGates.model_validate(json.loads(GATES.read_bytes()))
    failures = gates.readiness(require_bindings=True)
    assert len(gates.readiness()) == 4
    assert len(failures) == 12
    assert all(f"数据绑定缺项：bindings.{key}" in failures for key in BINDING_KEYS)


@pytest.mark.parametrize(
    "path",
    (
        ("budgets", "rrf", "top"),
        ("acceptance", "multi_hop_if_implemented", "budget_overshoot"),
        ("bm25", "train_grid", "table", "b"),
        ("coverage", "negative_control_min_count_per_category", "holdout"),
        ("performance", "load_profile", "formal_requests_per_round_min"),
        ("performance", "budget_selection", "round_up_ms", "lexical"),
        ("statistics", "small_group_policy", "min_for_ci"),
        ("calibration", "min_positive_negative_per_path", "dev", "negative"),
        ("calibration", "dev_pass_thresholds", "false_positive_rate_max"),
        ("metrics", "ndcg_relevance_gain_ideal_dedup_contract", "relevance", "none"),
        ("producer_compatibility", "allowed_nonsevere_difference_policy", "unscored_max"),
    ),
)
def test_nested_required_gate_cannot_be_deleted(path):
    data = adopted_payload()
    parent = data
    for key in path[:-1]:
        parent = parent[key]
    del parent[path[-1]]
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


@pytest.mark.parametrize(
    "section,key,value",
    (
        ("budgets", "narrative_lexical", 0),
        ("budgets", "narrative_lexical", True),
        ("budgets", "deliver_top", 11),
        ("ceiling", "recall_min", 1.1),
        ("ceiling", "recall_min", float("nan")),
        ("ceiling", "spaces", ["table", "table"]),
        ("acceptance", "scope_contamination", 1),
        ("coverage", "negative_control_categories", ["ambiguous"] * 7),
    ),
)
def test_malformed_gate_values_are_rejected(section, key, value):
    data = adopted_payload()
    data[section][key] = value
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(data)


def test_pending_d2_d3_cannot_be_omitted_from_adoption_check():
    data = adopted_payload()
    data["adoption"]["d2_d3"] = "pending"
    assert ProtocolGates.model_validate(data).readiness() == ["adoption.d2_d3 未采纳"]


def test_protocol_generator_remains_compatible_without_changing_real_draft():
    pilot = (
        ROOT / "docs/implementation/2026-10-06-p3-task01-bootstrap-evidence/public-pilot-perf.json"
    )
    assert proposal(pilot).model_dump(mode="json") == json.loads(GATES.read_bytes())


@pytest.mark.parametrize(
    "case,exit_code,status",
    (
        ("invalid", 1, "invalid_input"),
        ("draft", 2, "protocol_incomplete"),
        ("complete", 0, "protocol_ready"),
    ),
)
def test_cli_distinguishes_invalid_incomplete_and_declared_ready(
    case, exit_code, status, tmp_path, monkeypatch, capsys
):
    data = adopted_payload() if case != "draft" else json.loads(GATES.read_bytes())
    if case == "invalid":
        data["adoption"]["record_sha256"] = "PRIVATE_INVALID_DIGEST"
        data["bindings"] = {}
    path = tmp_path / "gates.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["p3_protocol_contract.py", str(path), "--require-bindings"])
    assert contract.main() == exit_code
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert result["status"] == status
    assert result["formal_acceptance"] is False
    assert "PRIVATE_INVALID_DIGEST" not in output.out + output.err
    assert "Traceback" not in output.out + output.err
