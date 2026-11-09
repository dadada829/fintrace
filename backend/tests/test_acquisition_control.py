"""Offline version decisions and durable source controls; no official qualification."""

import hashlib
import json
import subprocess
import sys
import uuid
from datetime import UTC, datetime

import pytest

from app.acquisition.availability import source_access
from app.acquisition.contracts import (
    SelectionDecision,
    digest,
    eligible_candidates,
    select_candidate,
)
from app.acquisition.source_store import SourceLimitError, SourceStore
from tests.test_acquisition_contracts import discover
from tests.test_acquisition_source import make_store as make_store
from tests.test_acquisition_source import seed_discovery
from tests.test_acquisition_source import unpaced as unpaced


async def decision_fixture(tmp_path):
    intent, _, result, _ = await discover(tmp_path, "600519", "cn-sse")
    original = select_candidate(intent, result).candidate
    revised = original.model_copy(
        update={"candidate_id": "synthetic-revision", "revision_kind": "revised"}
    )
    result = result.model_copy(update={"candidates": (*result.candidates, revised)})
    decision = SelectionDecision(
        request_id=uuid.uuid4(),
        candidate=original,
        discovery_sha256=digest(result.model_dump(mode="json")),
        actor="server-operator",
        reason="isolated version decision",
        confirmed_at=datetime.now(UTC),
    )
    return intent, result, decision


async def test_decision_selects_exact_frozen_candidate_without_inventing_supersession(tmp_path):
    intent, result, decision = await decision_fixture(tmp_path)
    assert select_candidate(intent, result).status == "awaiting_confirmation"
    chosen = select_candidate(intent, result, decision=decision)
    assert chosen.candidate == decision.candidate and "操作者" in chosen.reason
    repeated = result.model_copy(update={"candidates": result.candidates * 2})
    assert len(eligible_candidates(intent, repeated)) == 2


@pytest.mark.parametrize("variation", ["digest", "candidate", "same_day", "identity_conflict"])
async def test_decision_cannot_override_source_or_temporal_evidence(tmp_path, variation):
    intent, result, decision = await decision_fixture(tmp_path)
    if variation == "digest":
        decision = decision.model_copy(update={"discovery_sha256": "0" * 64})
    elif variation == "candidate":
        decision = decision.model_copy(
            update={"candidate": decision.candidate.model_copy(update={"org_id": "other"})}
        )
    elif variation == "same_day":
        intent = intent.model_copy(update={"as_of": decision.candidate.disclosed_at})
    else:
        conflicted = decision.candidate.model_copy(update={"source_record_sha256": "a" * 64})
        result = result.model_copy(update={"candidates": (*result.candidates, conflicted)})
        decision = decision.model_copy(
            update={"discovery_sha256": digest(result.model_dump(mode="json"))}
        )
        assert select_candidate(intent, result).status == "awaiting_confirmation"
    with pytest.raises(ValueError):
        select_candidate(intent, result, decision=decision)


async def test_confirmation_cannot_fill_missing_discovery_pages(tmp_path):
    intent, result, decision = await decision_fixture(tmp_path)
    result = result.model_copy(update={"coverage_complete": False})
    assert select_candidate(intent, result, decision=decision).status == "coverage_incomplete"


async def test_source_status_survives_reconstruction_without_resetting_accounting(
    make_store, unpaced
):
    source = make_store()
    args, _, _, _ = await seed_discovery(source)
    before_usage = source.usage(args["acquisition_id"])
    before_manifest = source.path.read_bytes()
    with source.connect() as conn:
        before_requests = [
            tuple(r) for r in conn.execute("SELECT * FROM requests ORDER BY request_key")
        ]
        assert (
            conn.execute(
                "SELECT name FROM sqlite_master WHERE name='source_status_events'"
            ).fetchone()
            is None
        )
    config = {
        "source_manifest_file": str(source.path),
        "source_manifest_sha256": source.expected_sha256,
        "source_deployment_id": source.manifest.deployment_id,
    }
    assert source_access(config) == (True, None)
    disabled = await source.set_enabled(
        False, actor="deployment-operator", reason="isolated maintenance"
    )
    reopened = SourceStore(source.path, source.expected_sha256)
    with pytest.raises(SourceLimitError, match="停用"):
        reopened.require_enabled()
    assert source_access(config) == (False, "source_unavailable")
    enabled = await reopened.set_enabled(
        True, actor="deployment-operator", reason="isolated restoration"
    )
    assert enabled["version"] == disabled["version"] + 1
    assert source_access(config) == (True, None)
    assert source.path.read_bytes() == before_manifest
    assert source.usage(args["acquisition_id"]) == before_usage
    with source.connect() as conn:
        assert [
            tuple(r) for r in conn.execute("SELECT * FROM requests ORDER BY request_key")
        ] == before_requests
        assert [
            r[0] for r in conn.execute("SELECT enabled FROM source_status_events ORDER BY version")
        ] == [0, 1]
    assert source_access({}) == (False, "source_deployment_unavailable")
    assert source_access({**config, "source_deployment_id": "other"}) == (
        False,
        "source_deployment_changed",
    )


def test_local_admin_cli_changes_only_synthetic_deployment(make_store):
    source = make_store()
    result = subprocess.run(  # noqa: S603 - fixed local module and synthetic deployment paths
        [
            sys.executable,
            "-m",
            "app.acquisition.admin",
            "--manifest",
            str(source.path),
            "--sha256",
            source.expected_sha256,
            "--enabled",
            "false",
            "--reason",
            "isolated CLI test",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["enabled"] is False
    with pytest.raises(SourceLimitError):
        SourceStore(source.path, source.expected_sha256).require_enabled()


async def test_status_cannot_enable_a_manifest_without_source_authorization(make_store):
    source = make_store()
    manifest = source.manifest.model_copy(update={"enabled": False})
    raw = manifest.model_dump_json().encode()
    source.path.write_bytes(raw)
    source = SourceStore(source.path, hashlib.sha256(raw).hexdigest())
    with pytest.raises(SourceLimitError, match="部署清单"):
        await source.set_enabled(True, actor="operator", reason="isolated attempt")
