"""使用真实Train事实/计算交付检验离线交付审计；网络与漂移须被拦截。"""

import copy
import json
import socket
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_basic_rag_replay import no_network, numeric_slots, verify_archived_run
from scripts.p3_gold_contract import Case, Document, content_sha256


@pytest.fixture
def records():
    return json.loads(
        (Path(__file__).parent / "fixtures/p3/basic-rag-numeric-train-v1.json").read_bytes()
    )["records"]


@pytest.mark.parametrize("kind", ["fact", "calculation"])
def test_real_frozen_numeric_carriers_and_calculation_inputs_pass(records, kind):
    row = records[kind]
    case = Case.model_validate(row["case"])
    docs = {d["document_id"]: Document.model_validate(d) for d in row["documents"]}
    assert numeric_slots(case, row["bundle"], row["request"], row["binding"], docs) == len(
        case.answer_slots
    )


@pytest.mark.parametrize("kind", ["fact", "calculation"])
@pytest.mark.parametrize(
    "defect", ["answer_value", "identity_period", "source_fact_id", "currency"]
)
def test_real_carrier_mutations_are_not_accepted_as_same_number(records, kind, defect):
    row = copy.deepcopy(records[kind])
    bundle = row["bundle"]
    if defect == "answer_value":
        bundle["answer_slots"][0]["value"] = "-999"
    elif defect == "currency":
        bundle["answer_slots"][0]["currency"] = "invalid"
    else:
        fact = next(i for i in bundle["items"] if i["source_type"] == "fact")
        fact["period_end" if defect == "identity_period" else "fact_id"] = "invalid"
    with pytest.raises(ValueError, match="numeric_identity_value_or_inputs"):
        numeric_slots(
            Case.model_validate(row["case"]),
            bundle,
            row["request"],
            row["binding"],
            {d["document_id"]: Document.model_validate(d) for d in row["documents"]},
        )


def test_offline_guard_blocks_connection_before_network_io():
    with (
        no_network(),
        socket.socket() as connection,
        pytest.raises(RuntimeError, match="offline_network_forbidden"),
    ):
        connection.connect(("127.0.0.1", 9))


def test_archive_member_digest_is_checked_even_when_zip_digest_is_valid(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    manifest = b"{}\n"
    (run / "files.sha256.json").write_bytes(manifest)
    archive = tmp_path / "part.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("run/files.sha256.json", manifest)
    record = {
        "part": archive.name,
        "path": "run/files.sha256.json",
        "bytes": len(manifest),
        "sha256": content_sha256(manifest),
    }
    index = {
        "raw_members": 1,
        "parts": [
            {
                "file": archive.name,
                "bytes": archive.stat().st_size,
                "sha256": content_sha256(archive.read_bytes()),
            }
        ],
        "members": [record],
    }
    path = tmp_path / "index.json"
    path.write_text(json.dumps(index), encoding="utf-8")
    assert verify_archived_run(run, path)["archive_members"] == 1
    index["members"].append({"part": archive.name, "path": "extra", "bytes": 0, "sha256": "0" * 64})
    path.write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ValueError, match="archive_population_changed"):
        verify_archived_run(run, path)


def test_corrupted_archive_does_not_reach_sample_parsing(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "files.sha256.json").write_bytes(b"{}")
    (tmp_path / "part.zip").write_bytes(b"corrupt")
    index = {
        "members": [{"path": "run/files.sha256.json", "sha256": content_sha256(b"{}")}],
        "parts": [{"file": "part.zip", "bytes": 7, "sha256": "0" * 64}],
    }
    path = tmp_path / "index.json"
    path.write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ValueError, match="archive_part_drift"):
        verify_archived_run(run, path)
