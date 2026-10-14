"""已批准的延迟政策变更不能降低质量门、恢复旧失败或制造正式绑定。"""

import json
import shutil
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_adopted_protocol import ROOT, load_adopted
from scripts.p3_gold_contract import content_sha256
from scripts.p3_protocol_contract import ProtocolGates
from scripts.p3_public_fullchain_perf import judge_round


def row(i, elapsed=100, *, health="healthy"):
    stages = ("lexical_wall_narrative", "lexical_wall_table")
    return {
        "gold_id": str(i),
        "elapsed_ms": elapsed,
        "status": "executed",
        "health": health,
        "durations_ms": {"fanout_wall": 80, **dict.fromkeys(stages, 40)},
        "spans": [
            {"stage": s, "elapsed_ms": 40, "error_type": None, "result_status": "ok"}
            for s in stages
        ],
    }


def gates():
    return load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json")


def test_actual_v2_preserves_every_policy_except_latency_reporting():
    new = gates()
    old = load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v1/gates.json")
    assert new.readiness() == []
    assert len(new.readiness(require_bindings=True)) == 8
    assert new.acceptance == old.acceptance
    assert new.calibration == old.calibration
    assert new.dev_winner == old.dev_winner
    assert new.budgets == old.budgets
    assert new.performance.whole_retrieval_p95_abs_max_ms == 13000
    with pytest.raises(ValidationError):
        ProtocolGates.model_validate(new.model_dump(mode="json"))


@pytest.mark.parametrize("change", ["quality", "lexical", "reliability", "binding", "receipt"])
def test_resigning_package_cannot_expand_authorized_policy(tmp_path, change):
    directory = tmp_path / "v2"
    shutil.copytree(ROOT / "docs/evaluation/p3/protocol-adopted-v2", directory)
    path = directory / "gates.json"
    data = json.loads(path.read_bytes())
    if change == "quality":
        data["acceptance"]["single_hop_recall_at_10_min"] = 0.5
    elif change == "lexical":
        data["performance"]["lexical_p95_abs_max_ms"] = 100
    elif change == "reliability":
        data["dev_winner"]["degraded_ratio_max"] = 1
    elif change == "binding":
        data["bindings"]["source_roster_sha256"] = "b" * 64
    else:
        receipt = directory / "adoption.json"
        payload = json.loads(receipt.read_bytes())
        payload["authorization_quote"] = "unauthorized replacement"
        receipt.write_bytes(json.dumps(payload).encode())
        data["adoption"]["record_sha256"] = content_sha256(receipt.read_bytes())
    path.write_bytes(json.dumps(data).encode())
    hashes = {
        n: content_sha256((directory / n).read_bytes())
        for n in ("adoption.json", "gates.json", "gates.schema.json", "protocol.md")
    }
    (directory / "files.sha256.json").write_bytes(json.dumps(hashes).encode())
    with pytest.raises(ValueError, match="receipt_or_policy_mismatch"):
        load_adopted(path)


def test_latency_miss_remains_visible_and_old_protocol_still_rejects():
    new, old = gates(), load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v1/gates.json")
    rows = [row(i, 24516) for i in range(100)]
    result = judge_round(rows, new.performance, new.dev_winner)
    assert result["passed"] and result["reliability_passed"]
    assert not result["whole_latency_target_met"]
    assert result["latency_status"] == "latency_target_missed"
    assert not judge_round(rows, old.performance)["passed"]


@pytest.mark.parametrize("fault", ["lexical", "failed", "original", "degraded", "missing"])
def test_other_failures_remain_blocking(fault):
    new = gates()
    rows = [row(i, 24516) for i in range(100)]
    if fault == "lexical":
        for r in rows:
            r["spans"][0]["elapsed_ms"] = 50.00001
    elif fault == "failed":
        rows[-1]["status"] = "execution_error"
    elif fault == "original":
        rows[-1]["spans"].append({"stage": "original_source_io", "error_type": "OSError"})
    elif fault == "degraded":
        for r in rows[:11]:
            r["health"] = "degraded"
    else:
        rows[-1]["spans"].pop()
        rows[-1]["durations_ms"].pop("lexical_wall_table")
    assert not judge_round(rows, new.performance, new.dev_winner)["passed"]


def test_exact_degraded_limit_and_missing_reliability_policy():
    new = gates()
    rows = [row(i, health="degraded" if i < 10 else "healthy") for i in range(100)]
    assert judge_round(rows, new.performance, new.dev_winner)["passed"]
    with pytest.raises(ValueError, match="reliability_policy_missing"):
        judge_round(rows, new.performance)
