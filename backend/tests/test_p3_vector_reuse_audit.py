"""复用审计的真实公开向量摘要与错原件/输入/值/模型/ID 拒绝。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_gold_contract import content_sha256
from scripts.p3_public_vector_reuse_audit import matches


@pytest.fixture
def actual_pair():
    raw = (Path(__file__).parent / "fixtures/p3/public-vector-reuse-v1.json").read_bytes()
    assert content_sha256(raw) == "0637e62fc979591ea51acef5c9f8043fc363b45588c735684474bbc52b33ebae"
    source = json.loads(raw)["rows"][0]
    row = {
        "id": source["chunk_id"],
        "file_hash": source["file_hash"],
        "model": source["model"],
        "dimension": len(json.loads(source["vector"])),
        "text_sha256": content_sha256(source["text"].encode()),
        "vector_sha256": content_sha256(source["vector"].encode()),
    }
    mapping = {
        "new_chunk_id": row["id"],
        "old_chunk_id": row["id"],
        "source_sha256": row["file_hash"],
        "exact_utf8_input_sha256": row["text_sha256"],
        "stored_vector_sha256": row["vector_sha256"],
    }
    return mapping, row


def test_metadata_signature_of_actual_source_is_exact(actual_pair):
    mapping, row = actual_pair
    assert matches(mapping, row, row, "BAAI/bge-m3")


@pytest.mark.parametrize(
    "field", ["id", "file_hash", "model", "dimension", "text_sha256", "vector_sha256"]
)
@pytest.mark.parametrize("side", ["old", "new"])
def test_corrupted_actual_metadata_is_rejected(actual_pair, field, side):
    mapping, row = actual_pair
    changed = deepcopy(row)
    changed[field] = 512 if field == "dimension" else "changed"
    assert not matches(
        mapping, changed if side == "old" else row, changed if side == "new" else row, "BAAI/bge-m3"
    )


def test_declared_mapping_cannot_hide_changed_stored_value(actual_pair):
    mapping, row = actual_pair
    mapping = {**mapping, "stored_vector_sha256": "0" * 64}
    assert not matches(mapping, row, row, "BAAI/bge-m3")
