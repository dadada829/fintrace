"""Task 5：冻结真实公开 corpus 的 schema、内容与生产绑定。"""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_build_corpus_manifest import (  # noqa: E402
    ContainerEvidence,
    CorpusManifest,
    canonical_container_content,
)
from scripts.p3_gold_contract import canonical_sha256, content_sha256  # noqa: E402

EVIDENCE = ROOT / "docs/review/2026-10-12-p3-corpus-manifest-evidence"


def actual_manifest():
    return json.loads((EVIDENCE / "manifest.json").read_bytes())


def test_actual_corpus_manifest_and_schema_golden():
    data = actual_manifest()
    manifest = CorpusManifest.model_validate(data)
    assert (
        manifest.corpus_sha256 == "4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8"
    )
    assert len(manifest.corpus.documents) == 24
    assert manifest.corpus.tables["chunks"].rows == 72630
    assert manifest.corpus.tables["table_cells"].rows == 1300169
    schema = ROOT / "docs/evaluation/p3/corpus-manifest-v1.schema.json"
    assert (
        content_sha256(schema.read_bytes())
        == "0cf930efb973f58842e4ea70230d0fd77f57799fdcce6494eca7443d3c9dc109"
    )
    assert json.loads(schema.read_bytes()) == CorpusManifest.model_json_schema()
    assert "timestamp" not in data["corpus"]
    assert manifest.corpus.environment["generated_fts"]["attgenerated"] == "s"


@pytest.mark.parametrize(
    "field", ["chunks_snapshot_sha256", "source_bytes", "tables", "environment"]
)
def test_same_count_content_or_environment_change_cannot_keep_old_digest(field):
    data = actual_manifest()
    old = data["corpus_sha256"]
    corpus = data["corpus"]
    if field == "chunks_snapshot_sha256":
        corpus[field] = "0" * 64
    elif field == "source_bytes":
        corpus[field][next(iter(corpus[field]))] = "0" * 64
    elif field == "tables":
        corpus[field]["chunks"]["row_content_sha256"] = "0" * 64
    else:
        corpus[field]["generated_fts"]["expression"] += " changed"
    assert canonical_sha256(corpus) != old
    with pytest.raises(ValidationError, match="content_hash_mismatch"):
        CorpusManifest.model_validate(data)


def test_missing_table_or_vector_coverage_is_rejected_even_with_new_digest():
    for mutation in ("missing", "vectors"):
        data = deepcopy(actual_manifest())
        if mutation == "missing":
            del data["corpus"]["tables"]["facts"]
        else:
            data["corpus"]["tables"]["chunk_embeddings"]["rows"] -= 1
        data["corpus_sha256"] = canonical_sha256(data["corpus"])
        with pytest.raises(ValidationError, match="incomplete"):
            CorpusManifest.model_validate(data)


def test_actual_container_mount_order_does_not_change_frozen_content_or_manifest():
    observed = [
        json.loads(line)
        for line in (ROOT / "backend/tests/fixtures/p3/public-container-order-v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    expected = actual_manifest()["corpus"]["environment"]["container"]
    assert len({canonical_sha256(row) for row in observed}) == 2
    assert all(
        canonical_container_content(ContainerEvidence.model_validate(row)) == expected
        for row in observed
    )
    assert (
        actual_manifest()["corpus_sha256"]
        == "4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8"
    )


@pytest.mark.parametrize(
    "mutation", ["source", "destination", "rw", "missing", "duplicate", "extra_field"]
)
def test_mount_content_changes_are_still_visible_after_canonical_order(mutation):
    expected = actual_manifest()["corpus"]["environment"]["container"]
    changed = deepcopy(expected)
    if mutation == "source":
        changed["mounts"][0]["Source"] += "/changed"
    elif mutation == "destination":
        changed["mounts"][0]["Destination"] += "/changed"
    elif mutation == "rw":
        changed["mounts"][0]["RW"] = not changed["mounts"][0]["RW"]
    elif mutation == "missing":
        changed["mounts"].pop()
    elif mutation == "duplicate":
        changed["mounts"].append(deepcopy(changed["mounts"][0]))
    else:
        changed["mounts"][0]["extra"] = "visible"
    assert canonical_container_content(ContainerEvidence.model_validate(changed)) != expected
