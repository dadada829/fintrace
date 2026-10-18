"""旧公开库真实六条向量的逐字输入、跨原件、模型/维数与协议拒绝回归。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import content_sha256  # noqa: E402
from scripts.p3_public_vector_reuse import compatible, index_rows, validate_pair  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures/p3"


def test_sourcefix_reuses_only_registered_predecessor():
    validate_pair("legacy-v1", "public-v2-20261011")
    validate_pair("public-v2-20261011", "public-v3-sourcefix-20261011")
    for source, target in [
        ("legacy-v1", "legacy-v1"),
        ("public-v3-sourcefix-20261011", "public-v2-20261011"),
        ("legacy-v1", "public-v3-sourcefix-20261011"),
        ("public-v2-20261011", "holdout"),
        ("development", "public-v3-sourcefix-20261011"),
    ]:
        with pytest.raises(ValueError, match="source_target_pair_not_registered"):
            validate_pair(source, target)


@pytest.fixture
def rows():
    raw = (FIXTURES / "public-vector-reuse-v1.json").read_bytes()
    assert content_sha256(raw) == "0637e62fc979591ea51acef5c9f8043fc363b45588c735684474bbc52b33ebae"
    return json.loads(raw)["rows"]


def descriptor():
    packet = ROOT / "docs/implementation/2026-10-10-p3-public-corpus-evidence"
    return json.loads((packet / "embedding-config.json").read_bytes())


def test_all_actual_vectors_require_exact_document_and_original_text(rows):
    index = index_rows(rows, model="BAAI/bge-m3", dimension=1024)
    for row in rows:
        assert index[(row["file_hash"], row["text"])]["vector"] == row["vector"]
        assert (row["file_hash"], row["text"] + " ") not in index
        assert ("0" * 64, row["text"]) not in index


def test_duplicate_identical_vector_chooses_stable_origin(rows):
    duplicate = {**rows[0], "chunk_id": "00000000-0000-0000-0000-000000000000"}
    index = index_rows([rows[0], duplicate], model="BAAI/bge-m3", dimension=1024)
    assert index[(duplicate["file_hash"], duplicate["text"])]["chunk_id"] == duplicate["chunk_id"]


def test_different_actual_vectors_for_same_input_cannot_be_chosen(rows):
    duplicate = {**rows[0], "vector": rows[1]["vector"]}
    assert duplicate["vector"] != rows[0]["vector"]
    index = index_rows([rows[0], duplicate, rows[0]], model="BAAI/bge-m3", dimension=1024)
    assert index[(duplicate["file_hash"], duplicate["text"])] is None


@pytest.mark.parametrize("mutation", ["model", "dimension", "nan", "boolean"])
def test_bad_model_or_actual_vector_is_rejected(rows, mutation):
    row = deepcopy(rows[0])
    if mutation == "model":
        row["model"] = "different-model"
    else:
        vector = json.loads(row["vector"])
        if mutation == "dimension":
            vector.pop()
        else:
            vector[0] = float("nan") if mutation == "nan" else True
        row["vector"] = json.dumps(vector)
    with pytest.raises(ValueError, match="actual_vector_invalid"):
        index_rows([row], model="BAAI/bge-m3", dimension=1024)


def test_actual_client_changes_do_not_change_public_embedding_protocol():
    old = (FIXTURES / "legacy-embedding-client-v1.snapshot.txt").read_bytes()
    assert content_sha256(old) == "d1e69f3da145f5e08835cbd2c834a3d2e335efac344870f2cf3dd854ba7768d2"
    new = (ROOT / "backend/app/embed/client.py").read_bytes()
    proof = compatible(descriptor(), descriptor(), old, new)
    assert proof["encoding_and_response_protocol_ast_identical"]
    assert proof["old_client_sha256"] != proof["current_client_sha256"]


@pytest.mark.parametrize("key", ["model", "dimension", "endpoint_sha256", "config_file_sha256"])
def test_configuration_drift_cannot_reuse_old_vectors(key):
    old = (FIXTURES / "legacy-embedding-client-v1.snapshot.txt").read_bytes()
    current = {**descriptor(), key: "changed"}
    with pytest.raises(ValueError, match="configuration_not_identical"):
        compatible(descriptor(), current, old, old)


def test_request_protocol_drift_cannot_reuse_old_vectors():
    old = (FIXTURES / "legacy-embedding-client-v1.snapshot.txt").read_bytes()
    changed = old.replace(b'"encoding_format": "float"', b'"encoding_format": "base64"')
    assert changed != old
    with pytest.raises(ValueError, match="encoding_protocol_changed"):
        compatible(descriptor(), descriptor(), old, changed)


@pytest.mark.parametrize(
    "before,after",
    [
        (b'"encoding_format": "float"', b'"encoding_format": "base64"'),
        (b"if bound is not None", b"if bound is None"),
        (b"self._request_sender = request_sender", b"self._request_sender = None"),
        (b"if self._request_sender else None", b"if True else None"),
        (
            b"request_sender: ModelRequestSender | None = None",
            b"request_sender: ModelRequestSender | None = True",
        ),
        (b"_is_retryable_status(status)", b"_is_retryable_status(200)"),
    ],
)
def test_unused_sender_projection_does_not_hide_wire_or_control_changes(before, after):
    old = (FIXTURES / "legacy-embedding-client-v1.snapshot.txt").read_bytes()
    current = (ROOT / "backend/app/embed/client.py").read_bytes()
    changed = current.replace(before, after)
    assert changed != current
    with pytest.raises(ValueError, match="encoding_protocol_changed"):
        compatible(descriptor(), descriptor(), old, changed)
