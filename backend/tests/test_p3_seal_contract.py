"""Task 4：真实 SQLite 提交/并发与公开元数据访问顺序；不消费真实 Holdout。"""

from __future__ import annotations

import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_seal_holdout as owner  # noqa: E402
from scripts.p3_gold_contract import content_sha256  # noqa: E402
from scripts.p3_seal_contract import (  # noqa: E402
    AccessEvent,
    AccessLedger,
    Boundary,
    private_path,
    require_owner,
)
from scripts.p3_split_contract import DocumentPlan  # noqa: E402

DOCS = ROOT / "docs/evaluation/p3"
PLAN = DocumentPlan.model_validate(json.loads((DOCS / "document-split-v1.json").read_bytes()))
REPORT_KEYS = sorted(
    {
        d.report_key
        for d in PLAN.roster.documents
        if d.document_id in ("aapl-2025", "ashare-000001-2024")
    }
)
SNAPSHOT = content_sha256((DOCS / "split-v1.json").read_bytes())
RUN = content_sha256((ROOT / "backend/tests/fixtures/p3/match-candidates-v1.json").read_bytes())


def example(kind, batch="public-pilot", snapshot=SNAPSHOT, **changes):
    raw = {
        "batch_id": batch,
        "snapshot_sha256": snapshot,
        "holdout_report_keys": REPORT_KEYS,
        "kind": kind,
        "actor": "preparer"
        if kind in ("preparation_access", "inputs_sealed")
        else "scorer"
        if kind == "scoring_access"
        else "broker",
        "artifact_sha256": SNAPSHOT if kind in ("inputs_sealed", "outputs_sealed") else None,
        "run_binding_sha256": RUN
        if kind in ("candidate_consumed", "outputs_sealed", "scoring_access")
        else None,
        "failure_code": "candidate_failed" if kind == "failed" else None,
    }
    raw.update(changes)
    return AccessEvent.model_validate(raw)


@pytest.fixture
def ledger(tmp_path):
    store = AccessLedger(tmp_path / "access.sqlite")
    store.create("pilot")
    return store


def prepare(ledger):
    ledger.append(example("preparation_access"))
    return ledger.append(example("inputs_sealed"))


def test_real_sqlite_flow_prefix_anchor_and_purpose_separation(ledger):
    anchor = prepare(ledger)
    assert ledger.receipt()["candidate_consumptions"] == 0
    for kind in ("candidate_consumed", "outputs_sealed", "scoring_access"):
        ledger.append(example(kind))
    result = ledger.receipt(anchor)
    assert result["purpose"] == "pilot" and result["events"] == 5
    assert (
        result["preparatory_accesses"]
        == result["candidate_consumptions"]
        == result["scoring_accesses"]
        == 1
    )
    assert not result["formal_acceptance"]
    assert AccessLedger(ledger.path).receipt() == result
    with pytest.raises(FileExistsError):
        ledger.create("formal")


def test_simultaneous_candidate_reads_commit_exactly_once(ledger):
    prepare(ledger)

    def access(_):
        try:
            ledger.append(example("candidate_consumed"))
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(access, range(16))) == 1
    assert ledger.receipt()["candidate_consumptions"] == 1


@pytest.mark.parametrize("kind", ("candidate_consumed", "outputs_sealed", "scoring_access"))
def test_out_of_order_reads_rejected_without_persistent_access(ledger, kind):
    ledger.append(example("preparation_access"))
    with pytest.raises(ValueError):
        ledger.append(example(kind))
    assert ledger.receipt()["candidate_consumptions"] == ledger.receipt()["scoring_accesses"] == 0


def test_failure_never_resets_consumption_or_allows_same_report_under_new_batch(ledger):
    prepare(ledger)
    ledger.append(example("candidate_consumed"))
    ledger.append(example("failed"))
    result = ledger.receipt()
    assert result["candidate_consumptions"] == 1 and result["failed_batches"] == 1
    with pytest.raises(ValueError):
        ledger.append(example("candidate_consumed"))
    ledger.append(example("preparation_access", batch="renamed-batch", snapshot="e" * 64))
    ledger.append(example("inputs_sealed", batch="renamed-batch", snapshot="e" * 64))
    with pytest.raises(ValueError, match="报告已经消费"):
        ledger.append(example("candidate_consumed", batch="renamed-batch", snapshot="e" * 64))
    assert ledger.receipt()["candidate_consumptions"] == 1


@pytest.mark.parametrize("change", ("snapshot", "reports", "run", "actor"))
def test_same_batch_cannot_replace_snapshot_scope_or_processor(ledger, change):
    prepare(ledger)
    ledger.append(example("candidate_consumed"))
    updates = {}
    if change == "snapshot":
        updates["snapshot_sha256"] = "e" * 64
    elif change == "reports":
        updates["holdout_report_keys"] = ["e" * 64]
    elif change == "run":
        updates["run_binding_sha256"] = "e" * 64
    else:
        updates["actor"] = "preparer"
    with pytest.raises(ValueError):
        ledger.append(example("outputs_sealed", **updates))


def test_sql_updates_deletes_and_external_anchor_rollback_are_detected(ledger):
    prepare(ledger)
    anchor = ledger.append(example("candidate_consumed"))
    with sqlite3.connect(ledger.path) as conn:
        for statement in (
            "UPDATE events SET payload=payload",
            "DELETE FROM events",
            'UPDATE metadata SET purpose="formal"',
        ):
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(statement)
        # 模拟超出普通 API 的存储损坏：外部已发布消费收据仍能检测删尾。
        conn.execute("DROP TRIGGER no_event_delete")
        conn.execute("DELETE FROM events WHERE sequence=3")
    with pytest.raises(ValueError, match="外部封存"):
        ledger.receipt(anchor)


def test_tampered_chain_is_not_silently_reinitialized(ledger):
    prepare(ledger)
    with sqlite3.connect(ledger.path) as conn:
        conn.execute("DROP TRIGGER no_event_update")
        conn.execute("UPDATE events SET event_sha256=? WHERE sequence=1", ("e" * 64,))
    with pytest.raises(ValueError, match="哈希链"):
        ledger.receipt()
    with pytest.raises(ValueError):
        ledger.append(example("candidate_consumed"))


def test_missing_ledger_cannot_be_auto_created(tmp_path):
    ledger = AccessLedger(tmp_path / "missing.sqlite")
    with pytest.raises(ValueError):
        ledger.append(example("candidate_consumed"))
    assert not ledger.path.exists()


@pytest.mark.parametrize("commit_failure", (False, True))
def test_candidate_commit_precedes_input_read_and_failure_blocks_read(
    tmp_path, monkeypatch, commit_failure
):
    # 直接验证 broker 顺序；仅使用已见公开 sentinel。POSIX 权限另列未验证，不作伪证明。
    root = tmp_path / "namespace"
    control = root / "batches/public-pilot/control"
    control.mkdir(parents=True)
    global_control = root / "ledger"
    global_control.mkdir()
    ledger = AccessLedger(global_control / "access.sqlite")
    ledger.create("formal")
    prepare(ledger)
    boundary = Boundary(
        schema_version="p3-private-boundary-v1",
        owner_uid=0,
        runner_uid=2001,
        scorer_uid=2002,
        engineer_uids=[1001],
        privileged_engineering_access_absent_record_sha256=SNAPSHOT,
    )
    protocol_raw = json.loads((DOCS / "lexical-ab-gates-v1.json").read_bytes())
    protocol_raw["status"] = "adopted-frozen"
    protocol_raw["adoption"].update(
        lexical_experiment_rules="adopted",
        new_thresholds_and_policies="adopted",
        record_sha256=SNAPSHOT,
    )
    protocol_raw["bindings"] = dict.fromkeys(protocol_raw["bindings"], SNAPSHOT)
    from scripts.p3_protocol_contract import ProtocolGates

    protocol = ProtocolGates.model_validate(protocol_raw)
    policy = owner.policy_sha256(protocol)
    from scripts.p3_gold_contract import GoldManifest

    gold = GoldManifest.model_validate(
        json.loads((ROOT / "backend/tests/fixtures/p3/public-gold-v2.json").read_bytes())
    )
    requests = json.dumps(owner.candidate_input(gold).model_dump(mode="json")).encode()
    (control / "requests.json").write_bytes(requests)
    binding = {
        "batch_id": "public-pilot",
        "snapshot_sha256": SNAPSHOT,
        "holdout_report_keys": REPORT_KEYS,
        "protocol_sha256": policy,
        "adoption_record_sha256": SNAPSHOT,
        "requests_sha256": content_sha256(requests),
    }
    (control / "batch.json").write_text(json.dumps(binding), encoding="utf-8")
    sealed = content_sha256((control / "batch.json").read_bytes())
    protocol_raw["bindings"]["sealed_input_manifest_sha256"] = sealed
    protocol_path = root / "protocol.json"
    protocol_path.write_text(json.dumps(protocol_raw), encoding="utf-8")
    (control / "boundary.json").write_text(
        json.dumps(boundary.model_dump(mode="json")), encoding="utf-8"
    )
    guard = {
        "schema_version": "p3-private-live-guard-receipt-v1",
        "status": "validated",
        "corpus_sha256": SNAPSHOT,
        "processor_config_sha256": SNAPSHOT,
        "read_only_snapshot_verified": True,
        "live_probe_artifact_sha256": SNAPSHOT,
    }
    guard_path = root / "guard.json"
    guard_path.write_text(json.dumps(guard), encoding="utf-8")
    run = {
        "schema_version": "p3-private-run-binding-v1",
        "snapshot_sha256": SNAPSHOT,
        "protocol_sha256": policy,
        "corpus_sha256": SNAPSHOT,
        "candidate_matrix_sha256": SNAPSHOT,
        "processor_config_sha256": SNAPSHOT,
        "validated_guard_receipt_sha256": content_sha256(guard_path.read_bytes()),
    }
    run_path = root / "run.json"
    run_path.write_text(json.dumps(run), encoding="utf-8")
    from argparse import Namespace

    args = Namespace(
        command="candidate",
        batch_id="public-pilot",
        expected_head=None,
        run_binding=run_path,
        protocol=protocol_path,
        guard_receipt=guard_path,
    )
    reads = []

    def files(_, path):
        if path.name == "requests.json":
            reads.append(path)
            assert ledger.receipt()["candidate_consumptions"] == 1
        return path.read_bytes()

    monkeypatch.setattr(owner, "owner_file", files)

    def reject(self, event):
        raise sqlite3.OperationalError("commit failed")

    published = []
    monkeypatch.setattr(owner, "publish", lambda *values: published.append(values))
    if commit_failure:
        monkeypatch.setattr(AccessLedger, "append", reject)
        with pytest.raises(sqlite3.OperationalError):
            owner.access(args, root, boundary)
        assert not reads and not published and ledger.receipt()["candidate_consumptions"] == 0
    else:
        owner.access(args, root, boundary)
        assert len(reads) == len(published) == 1


def test_engineering_windows_entry_denied_before_gold_read(tmp_path, monkeypatch, capsys):
    boundary = {
        "schema_version": "p3-private-boundary-v1",
        "owner_uid": 0,
        "runner_uid": 2001,
        "scorer_uid": 2002,
        "engineer_uids": [1001],
        "privileged_engineering_access_absent_record_sha256": SNAPSHOT,
    }
    path = tmp_path / "boundary.json"
    path.write_text(json.dumps(boundary), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p3_seal_holdout.py",
            "seal",
            "--root",
            str(tmp_path),
            "--boundary",
            str(path),
            "--gold",
            str(tmp_path / "never-read.json"),
        ],
    )

    def denied(*args):
        raise PermissionError("工程环境不属于私有准备角色")

    monkeypatch.setattr(owner, "require_owner", denied)
    assert owner.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["error_type"] == "PermissionError" and not result["formal_acceptance"]


def test_live_platform_permission_gate_is_not_a_role_string(tmp_path):
    boundary = Boundary(
        schema_version="p3-private-boundary-v1",
        owner_uid=0,
        runner_uid=2001,
        scorer_uid=2002,
        engineer_uids=[1001],
        privileged_engineering_access_absent_record_sha256=SNAPSHOT,
    )
    # 当前 Windows 主机必须在访问正文前失败；不把 Linux VM 的实际权限标成通过。
    import os

    if os.name == "nt":
        with pytest.raises(PermissionError):
            require_owner(tmp_path, boundary)
    else:
        with pytest.raises(PermissionError):
            require_owner(Path("/"), boundary)


def test_private_path_traversal_is_rejected(tmp_path):
    with pytest.raises(PermissionError):
        private_path(tmp_path, "../outside")


def test_sqlite_handles_released_after_commit_and_rejected_event(ledger):
    prepare(ledger)
    with pytest.raises(ValueError):
        ledger.append(example("scoring_access"))
    ledger.receipt()
    renamed = ledger.path.with_name("moved-pilot.sqlite")
    ledger.path.rename(renamed)
    renamed.rename(ledger.path)
    assert ledger.receipt()["events"] == 2
