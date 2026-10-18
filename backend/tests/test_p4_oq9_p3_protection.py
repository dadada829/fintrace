"""保护指纹与既有 P3/P4 协议的一致性，以及内容漂移不能伪装成通过。"""

import hashlib
import json
from copy import deepcopy

import pytest
from scripts import p4_oq9_p3_protection as audit
from scripts.p3_gold_contract import canonical_sha256


@pytest.mark.parametrize("hashes", [[], ["a" * 64], ["a" * 64] * 2, ["0" * 64, "f" * 64]])
def test_streaming_hashes_match_both_frozen_protocols(hashes):
    result = audit.digest_rows(iter(hashes), 10)
    assert result == {
        "rows": len(hashes),
        "row_content_sha256": canonical_sha256(hashes),
        "p4_table_sha256": hashlib.sha256(
            ("\n".join(hashes) + f"\nrows={len(hashes)}").encode()
        ).hexdigest(),
    }


@pytest.mark.parametrize("hashes", [["bad"], ["A" * 64], ["f" * 64, "0" * 64], [None]])
def test_bad_or_unsorted_digest_cannot_produce_manifest(hashes):
    with pytest.raises(ValueError):
        audit.digest_rows(iter(hashes), 10)


def test_limit_checks_the_extra_row_without_consuming_remaining_input():
    consumed = []

    def stream():
        for index in range(100):
            consumed.append(index)
            yield "a" * 64

    with pytest.raises(ValueError, match="scan_limit"):
        audit.digest_rows(stream(), 3)
    assert consumed == [0, 1, 2, 3]


def test_actual_v4_frozen_manifest_is_validated_before_access():
    historical = audit.historical_manifest()
    assert historical["corpus"]["runtime"]["name"] == "public-v4-complete-source-20261011"
    assert historical["corpus"]["tables"]["table_cells"]["rows"] == 1300169


def test_history_comparison_rejects_same_count_content_and_dependency_changes():
    history = audit.historical_manifest()
    current = {
        "tables": {
            "public." + name: record for name, record in history["corpus"]["tables"].items()
        },
        "dependencies": deepcopy(history["corpus"]["environment"]),
    }
    assert audit.compare_history(current, history)["passed"]
    changed = deepcopy(current)
    changed["tables"]["public.table_cells"]["row_content_sha256"] = "0" * 64
    result = audit.compare_history(changed, history)
    assert not result["passed"]
    assert result["table_changes"] == ["public.table_cells"]
    changed = deepcopy(current)
    changed["dependencies"]["functions"][0]["definition"] += " changed"
    result = audit.compare_history(changed, history)
    assert not result["passed"]
    assert result["dependency_changes"] == ["functions"]


def test_protected_snapshot_rejects_writer_before_any_connection(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("写角色不得发起保护库连接")

    monkeypatch.setattr(audit.psycopg, "connect", forbidden)
    dsn = "postgresql+asyncpg://fintrace_eval_v4_ingest:fixture@192.168.100.128:15432/fintrace_eval_20261011_v4"
    with pytest.raises(ValueError, match="target_or_role_forbidden"):
        audit.capture_database(dsn, None)


def prepare_collect(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    history_path = tmp_path / audit.HISTORY
    history_path.parent.mkdir(parents=True)
    history_path.write_text("{}", encoding="utf-8")
    dsn = "postgresql+asyncpg://fintrace_eval_v4_readonly:fixture@192.168.100.128:15432/fintrace_eval_20261011_v4"
    monkeypatch.setattr(audit, "dotenv_values", lambda path: {"FINTRACE_P3_READ_DATABASE_URL": dsn})
    frozen = {"rows": 1, "row_content_sha256": "a" * 64}
    monkeypatch.setattr(
        audit,
        "historical_manifest",
        lambda: {"corpus": {"tables": {"documents": frozen}, "environment": {}}},
    )
    current = {
        "runtime": audit.RUNTIME.describe(),
        "tables": {"public.documents": frozen, "public.dynamic_config": {"rows": 0}},
        "dependencies": {},
    }
    before = tmp_path / "before"
    before.mkdir()
    audit.write_new(before / "snapshot.json", current)
    audit.write_new(
        before / "manifest.json",
        {"snapshot_sha256": audit.sha((before / "snapshot.json").read_bytes())},
    )
    return current, before


def test_changed_control_table_cannot_pass_using_only_old_business_baseline(tmp_path, monkeypatch):
    current, before = prepare_collect(tmp_path, monkeypatch)
    changed = deepcopy(current)
    changed["tables"]["public.dynamic_config"]["rows"] = 1
    monkeypatch.setattr(audit, "capture_container", lambda key: None)
    monkeypatch.setattr(audit, "capture_database", lambda dsn, container: changed)
    out = tmp_path / "after"
    assert audit.collect(out, tmp_path / "unused-key", before) == 1
    result = json.loads((out / "manifest.json").read_bytes())
    assert result["historical_comparison"]["passed"]
    assert result["before_after_equal"] is False
    assert not result["passed"]
    assert json.loads((out / "snapshot.json").read_bytes()) == changed


def test_tampered_before_snapshot_is_rejected_before_remote_access(tmp_path, monkeypatch):
    _, before = prepare_collect(tmp_path, monkeypatch)
    (before / "snapshot.json").write_text("{}", encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("基线被改写后不得开始远程采集")

    monkeypatch.setattr(audit, "capture_container", forbidden)
    with pytest.raises(ValueError, match="before_snapshot_bytes_changed"):
        audit.collect(tmp_path / "after", tmp_path / "unused-key", before)
    assert not (tmp_path / "after").exists()
