"""真实问句逐字保留、固定窗口下标及私有入口拒绝的回归。"""

import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_calibration_inputs import load_eligibility_supplement, load_supplement
from scripts.p3_gold_contract import content_sha256
from scripts.p3_rerank_scope_probe import (
    ROOT,
    apply_scores,
    build_plan,
    delivered_documents,
    require_registered_run,
    scope_variants,
)

from app.rerank.client import RerankItem


def frozen_member(name):
    directory = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"
    index = json.loads((directory / "calibration-measurement-v2-results-index.json").read_bytes())
    record = next(r for r in index["members"] if r["path"] == name)
    with zipfile.ZipFile(directory / record["part"]) as archive:
        raw = archive.read(name)
    assert content_sha256(raw) == record["sha256"]
    return json.loads(raw)


def frozen_sample(number):
    return frozen_member(f"run/samples/{number:03d}.json")


def test_all_18_actual_negative_questions_keep_fiscal_topic_and_exclusion_body_verbatim():
    rows = [*load_supplement(), *load_eligibility_supplement()]
    assert len(rows) == 18
    for row in rows:
        original, source = row["control"]["query"], row["source"]
        variants = scope_variants(original, source["document_id"], source["language"])
        assert variants["wrapped"] == original
        body = (
            original.split("报告，", 1)[1]
            if source["language"] == "zh"
            else original.split("report, ", 1)[1]
        )
        assert variants["focused"] == body
        assert "2028" in variants["focused"]


def test_real_positive_question_round_trips_with_only_scope_metadata_added():
    data = json.loads(
        (ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json").read_bytes()
    )
    positives = [
        c for c in data["cases"] if c["split"] == "train" and len(c["allowed_document_ids"]) == 1
    ]
    assert positives
    for case in positives:
        name = case["allowed_document_ids"][0]
        variants = scope_variants(case["query"], name, "zh" if name.startswith("ashare-") else "en")
        restored = scope_variants(
            variants["wrapped"], name, "zh" if name.startswith("ashare-") else "en"
        )
        assert variants["focused"] == restored["focused"] == case["query"]


def test_scope_prefix_cannot_override_the_hard_document_scope():
    row = load_supplement()[0]
    with pytest.raises(ValueError, match="prefix_conflicts"):
        scope_variants(row["control"]["query"], "different-document", row["source"]["language"])


@pytest.mark.parametrize("query", ["", " ", "Using only the frozen aapl-2025 report, "])
def test_missing_semantic_body_is_rejected(query):
    with pytest.raises(ValueError, match="body_missing"):
        scope_variants(query, "aapl-2025", "en")


@pytest.mark.parametrize("number", [64, 129])
def test_actual_score_indexes_are_mapped_without_turning_numeric_ineligibility_into_zero(number):
    row = frozen_sample(number)
    bundle = row["bundle"]
    indexes = [
        i for i, item in enumerate(bundle["items"]) if item["source_type"] in {"table", "narrative"}
    ]
    responses = [
        RerankItem(index=j, score=bundle["items"][i]["rerank_score"]) for j, i in enumerate(indexes)
    ]
    assert apply_scores(bundle, list(reversed(responses)), indexes) == row["score"]
    with pytest.raises(ValueError, match="does_not_cover_fixed_window"):
        apply_scores(bundle, responses[:-1], indexes)
    with pytest.raises(ValueError, match="does_not_cover_fixed_window"):
        apply_scores(bundle, [responses[0]] * len(responses), indexes)


def test_other_source_directories_are_rejected_before_reading_any_content(tmp_path):
    require_registered_run(ROOT / "backend/var/p3-public-calibration-measurement-v2")
    for path in [tmp_path, ROOT / "backend/var/private-holdout"]:
        with pytest.raises(ValueError, match="requires_registered_public"):
            require_registered_run(path)


def test_actual_temporary_evidence_ids_are_not_used_as_database_chunk_ids():
    row = frozen_sample(64)
    inputs = frozen_member("run/inputs.json")
    item = row["bundle"]["items"][0]
    fragment = item["source_fragments"][0]

    def execute(statement):
        assert statement == "SELECT doc_id,file_hash FROM documents"
        return SimpleNamespace(
            fetchall=lambda: [
                {"doc_id": fragment["doc_id"], "file_hash": fragment["document_hash"]}
            ]
        )

    ctx = SimpleNamespace(connection=SimpleNamespace(execute=execute))
    plans, excluded = build_plan(ctx, [row], {"inputs": inputs})
    assert not excluded and len(plans) == 1
    plan = plans[0]
    assert plan["evidence_ids"][0] == item["evidence_id"]
    assert plan["documents"][0] == "\n\n".join(f["quote"] for f in item["source_fragments"])
    assert plan["original_score"] == 0.9842866063117981


def test_missing_delivered_original_cannot_be_replaced_with_a_guessed_chunk_text():
    row = frozen_sample(64)
    row["bundle"]["items"][0]["source_fragments"] = []
    with pytest.raises(ValueError, match="original_text_missing"):
        delivered_documents(row["bundle"])
