"""真实34条来源误拒双向回归：只认同一原 PDF 单词，异页、异格、错口径继续拒绝。"""

import copy
import gzip
import hashlib
import json
import sys
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from app.ingest.normalize import parse_number

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_gold_contract import load_manifest  # noqa: E402
from scripts.p2_gold_eval import (  # noqa: E402
    IDENTITY,
    PDFSourceProof,
    PDFWord,
    score_case,
    source_matches_gold,
)

FIXTURES = ROOT / "backend/tests/fixtures/p2/v4-consumed-regressions-v1"
QUERY = json.loads((FIXTURES / "tsingtao-query.json").read_bytes())
CAPTURE = json.loads((FIXTURES / "tsingtao-2024.json").read_bytes())
MANIFEST, DIGEST = load_manifest(ROOT / "docs/reviews/p2-core-labels-v4/manifest.json")
FACTS = [f for f in MANIFEST.facts if f.document_id == "ashare-600600-2024"]
PROOF = PDFSourceProof(
    document_id="ashare-600600-2024",
    document_sha256=CAPTURE["original_sha256"],
    words_by_page={
        int(page): tuple(PDFWord(tuple(w[:4]), w[4]) for w in data["words"])
        for page, data in CAPTURE["original_pages"].items()
    },
)


def actual_for(gold):
    matches = [
        f for f in QUERY["actual_facts"] if all(f[k] == gold.model_dump()[k] for k in IDENTITY)
    ]
    assert len(matches) == 1
    return copy.deepcopy(matches[0])


def test_query_is_the_complete_sealed_production_failure():
    evidence = QUERY["evidence"]
    raw = gzip.decompress((ROOT / evidence["path"]).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == evidence["original_details_sha256"]
    failed = json.loads(raw)
    assert QUERY["actual_facts"] == failed["actual_facts"]
    assert len(QUERY["actual_facts"]) == 159
    assert len(FACTS) == len(failed["cases"]) == 34
    assert all(c["serious_errors"] == ["gold_source_mismatch"] for c in failed["cases"])
    assert DIGEST == "690723aa58f883209778fe16ed76273ea421e1d960de9ffc502f7bed69e84172"
    assert evidence["original_sha256"] == PROOF.document_sha256


@pytest.mark.parametrize("gold", FACTS, ids=lambda f: f.case_id)
def test_each_real_false_rejection_requires_the_same_unique_original_pdf_word(gold):
    fact = actual_for(gold)
    assert Decimal(fact["value"]) == Decimal(gold.value)
    assert not fact["source_errors"]
    assert not source_matches_gold(fact["source"], gold)
    assert score_case(gold, [fact])["serious_errors"] == ["gold_source_mismatch"]
    result = score_case(gold, [fact], pdf_proof=PROOF)
    assert result["status"] == "match" and not result["serious_errors"]
    receipt = result["source_equivalence"]
    assert receipt["document_sha256"] == PROOF.document_sha256
    assert receipt["page"] == fact["source"]["page"]
    assert parse_number(receipt["word_text"]) == Decimal(gold.value)


@pytest.mark.parametrize("gold", FACTS, ids=lambda f: f.case_id)
@pytest.mark.parametrize(
    "field,wrong",
    [
        ("metric_code", "deliberately_wrong_metric"),
        ("scope", "parent"),
        ("period_type", "duration"),
        ("period_start", "2024-01-01"),
        ("period_end", "2022-12-31"),
        ("unit", "千"),
        ("scale", 1000),
        ("currency", "USD"),
    ],
)
def test_same_original_word_misbound_in_every_identity_dimension_remains_severe(gold, field, wrong):
    fact = actual_for(gold)
    fact[field] = wrong
    result = score_case(gold, [fact], pdf_proof=PROOF)
    assert result["status"] == "mismatch"
    assert result["serious_errors"] == ["caliber_mismatch"]
    assert score_case(gold, [], pdf_proof=PROOF)["status"] == "no_data"


@pytest.mark.parametrize(
    "field,wrong",
    [
        ("document_sha256", "0" * 64),
        ("document_sha256", None),
        ("page", 86),
        ("page", None),
        ("bbox", None),
        ("bbox", [0, 0, 1, 1]),
        ("bbox", [0, 0, 600, 800]),
        ("bbox", [0, 0, float("inf"), 800]),
    ],
)
def test_missing_cross_document_cross_page_or_ambiguous_geometry_is_rejected(field, wrong):
    gold = FACTS[0]
    fact = actual_for(gold)
    fact["source"][field] = wrong
    result = score_case(gold, [fact], pdf_proof=PROOF)
    assert result["status"] == "mismatch"
    assert result["serious_errors"] == ["gold_source_mismatch"]


def test_other_period_with_identical_amount_cannot_replace_the_gold_word():
    # 原文商誉两年金额相同，但来自不同列的两个原词。
    gold = next(f for f in FACTS if f.metric_code == "goodwill" and f.period_end == "2024-12-31")
    fact = actual_for(gold)
    prior = actual_for(
        next(f for f in FACTS if f.metric_code == "goodwill" and f.period_end == "2023-12-31")
    )
    assert Decimal(prior["value"]) == Decimal(gold.value)
    fact["source"] = prior["source"]
    result = score_case(gold, [fact], pdf_proof=PROOF)
    assert result["serious_errors"] == ["gold_source_mismatch"]
    assert score_case(gold, [prior], pdf_proof=PROOF)["status"] == "no_data"


def test_parent_word_cannot_replace_the_consolidated_word():
    gold = FACTS[0]
    fact = actual_for(gold)
    parent = next(
        f
        for f in QUERY["actual_facts"]
        if f["scope"] == "parent"
        and f["metric_code"] == gold.metric_code
        and f["period_end"] == gold.period_end
    )
    fact["source"] = parent["source"]
    result = score_case(gold, [fact], pdf_proof=PROOF)
    assert result["serious_errors"] == ["gold_source_mismatch"]
    assert score_case(gold, [parent], pdf_proof=PROOF)["status"] == "no_data"


def test_duplicate_original_words_and_wrong_proof_document_are_rejected():
    gold = FACTS[0]
    fact = actual_for(gold)
    pages = {p: words + words for p, words in PROOF.words_by_page.items()}
    for proof in (
        replace(PROOF, document_id="another-document"),
        replace(PROOF, words_by_page=pages),
    ):
        result = score_case(gold, [fact], pdf_proof=proof)
        assert result["serious_errors"] == ["gold_source_mismatch"]


def test_original_word_proof_never_overrides_a_bad_value_or_source_audit():
    gold = FACTS[0]
    fact = actual_for(gold)
    fact["value"] = str(Decimal(gold.value) * 1000)
    assert score_case(gold, [fact], pdf_proof=PROOF)["serious_errors"] == ["value_magnitude_1000"]
    fact = actual_for(gold)
    fact["source_errors"] = ["invalid_source_origin"]
    assert score_case(gold, [fact], pdf_proof=PROOF)["serious_errors"] == ["invalid_source_origin"]


def test_pdf_proof_rejects_changed_bytes_before_any_parsing():
    with pytest.raises(ValueError, match="原文 hash 不匹配"):
        PDFSourceProof.from_pdf(
            b"different bytes",
            document_id=PROOF.document_id,
            expected_sha256=PROOF.document_sha256,
            pages={85},
        )


def test_pdf_reader_uses_original_word_geometry_and_verified_bytes():
    import pymupdf

    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "17,978,772,896")
        data = pdf.tobytes()
    proof = PDFSourceProof.from_pdf(
        data,
        document_id="reader-boundary",
        expected_sha256=hashlib.sha256(data).hexdigest(),
        pages={1},
    )
    assert set(proof.words_by_page) == {1}
    assert len(proof.words_by_page[1]) == 1
    assert proof.words_by_page[1][0].text == "17,978,772,896"
    assert proof.words_by_page[1][0].bbox[0] == 72
