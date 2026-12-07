import json
import sys
from hashlib import sha256
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_g3_gap_qualify import first_pool_from_baseline, qualify
from scripts.fintrace_v1_g3_gap_verify import _verify_gain
from scripts.fintrace_v1_rag_ablation import canonical_digest


def packed(value):
    return json.dumps(value).encode()


@pytest.fixture
def frozen_inputs(tmp_path):
    clauses = [
        "Accounting policies for warranty provisions.",
        "Initial measurement uses the best estimate.",
        "Expected refunds are discounted when material.",
        "An alternative method for initial measurement.",
    ]
    with pymupdf.open() as pdf:
        for quote in clauses:
            pdf.new_page().insert_text((60, 80), quote)
        raw = pdf.tobytes()
    original = sha256(raw).hexdigest()
    (tmp_path / f"{original}.pdf").write_bytes(raw)
    bbox = [50, 60, 500, 105]
    witnesses = [
        {"quote": quote, "page_no": page, "bbox": bbox}
        for page, quote in enumerate(clauses, start=1)
    ]
    gold = {
        "id": "benefit",
        "doc_id": "same-report",
        "source_sha256": original,
        "anchor_page": 1,
        "aspects": {"R01.measurement_method": [[witnesses[1]]]},
    }
    fragment = {
        "doc_id": gold["doc_id"],
        "document_hash": original,
        "source_version": 1,
        "parser_version": "1",
        "locator_version": "1",
        "quote_normalization_version": "1",
        "quote": clauses[0],
        "quote_normalized": clauses[0],
        "quote_hash": sha256(clauses[0].encode()).hexdigest(),
        "locators": [{"page_no": 1, "bbox": bbox}],
    }
    registered = {
        "id": "benefit",
        "benefit_group": True,
        "expected_complete": True,
        "request_sha256": "f" * 64,
    }
    snapshot = {
        "id": "benefit",
        "request_sha256": registered["request_sha256"],
        "bundle": {
            "schema_version": "evidence-bundle-v1",
            "bundle_id": "first",
            "query": "How is the warranty provision measured?",
            "intent": "text_evidence",
            "route": "narrative",
            "probe_reason": "",
            "constraints": {},
            "items": [
                {
                    "evidence_id": "initial",
                    "source_type": "narrative",
                    "source_fragments": [fragment],
                }
            ],
            "requirements": [],
            "answer_slots": [],
            "sufficiency": "sufficient",
            "retrieval_health": "normal",
            "reason_codes": [],
            "gaps": [],
            "warnings": [],
            "channel_diagnostics": [],
        },
    }

    def inputs(*, include_snapshot=True):
        gold_raw = packed({"cases": [gold]})
        manifest = packed(
            {
                "schema": "fintrace-v1-ablation-manifest-v1",
                "feature": "gap_retrieval_enabled",
                "identity": {"gold_sha256": sha256(gold_raw).hexdigest()},
                "limits": {"min_positives": 10},
                "cases": [registered, dict(registered, id="control", benefit_group=False)],
            }
        )
        first_pool = packed(
            {
                "manifest_sha256": sha256(manifest).hexdigest(),
                "gap_retrieval_enabled": False,
                "cases": [snapshot] if include_snapshot else [],
            }
        )
        return manifest, gold_raw, first_pool, tmp_path

    return inputs, gold, witnesses, fragment


@pytest.mark.parametrize(
    ("alternatives", "expected"),
    [
        ([[1]], "qualified"),
        ([[0], [1]], "already_covered"),
        ([[2], [1]], "qualified"),
        ([[1, 2]], "outside_supplement_window"),
        ([[2], [3]], "outside_supplement_window"),
    ],
)
def test_required_witness_sets_are_checked_against_pool_and_window(
    frozen_inputs, alternatives, expected
):
    inputs, gold, witnesses, _ = frozen_inputs
    gold["aspects"]["R01.measurement_method"] = [
        [witnesses[index] for index in group] for group in alternatives
    ]
    result = qualify(*inputs())
    assert len(result["cases"]) == result["registered_benefit_cases"] == 1
    assert result["qualified_benefit_cases"] == int(expected == "qualified")
    assert result["cases"][0]["reason"] == expected
    assert "insufficient_benefit_denominator" in result["blockers"]
    assert ("unqualified_registered_case" in result["blockers"]) == (expected != "qualified")


def test_wrong_location_and_wrong_document_do_not_qualify(frozen_inputs):
    inputs, _, witnesses, fragment = frozen_inputs
    witnesses[1]["page_no"] = 1
    assert qualify(*inputs())["cases"][0]["reason"] == "witness_not_at_original_location"
    fragment["doc_id"] = "another-report"
    assert qualify(*inputs())["cases"][0]["reason"] == "initial_pool_source_mismatch"


def test_missing_input_is_retained_and_changed_gold_is_rejected(frozen_inputs):
    inputs, _, _, _ = frozen_inputs
    manifest, gold, pool, originals = inputs(include_snapshot=False)
    assert qualify(manifest, gold, pool, originals)["cases"] == [
        {"id": "benefit", "reason": "missing_qualification_input"}
    ]
    with pytest.raises(ValueError, match="differ from the frozen"):
        qualify(manifest, gold + b"\n", pool, originals)


def test_ten_distinct_qualified_requests_clear_the_denominator_gate(frozen_inputs):
    inputs, _, _, _ = frozen_inputs
    manifest_raw, gold_raw, pool_raw, originals = inputs()
    manifest, gold, pool = map(json.loads, (manifest_raw, gold_raw, pool_raw))
    registered, annotations, snapshots = (
        artifact["cases"][0] for artifact in (manifest, gold, pool)
    )
    manifest["cases"], gold["cases"], pool["cases"] = [], [], []
    for index in range(10):
        case_id = f"benefit-{index}"
        request_digest = sha256(case_id.encode()).hexdigest()
        manifest["cases"].append(dict(registered, id=case_id, request_sha256=request_digest))
        gold["cases"].append(dict(annotations, id=case_id))
        pool["cases"].append(dict(snapshots, id=case_id, request_sha256=request_digest))

    gold_raw = packed(gold)
    manifest["identity"]["gold_sha256"] = sha256(gold_raw).hexdigest()
    manifest_raw = packed(manifest)
    pool["manifest_sha256"] = sha256(manifest_raw).hexdigest()
    result = qualify(manifest_raw, gold_raw, packed(pool), originals)
    assert result["qualified_benefit_cases"] == 10
    assert result["blockers"] == []

    manifest["cases"][-1]["request_sha256"] = manifest["cases"][0]["request_sha256"]
    manifest_raw = packed(manifest)
    pool["manifest_sha256"] = sha256(manifest_raw).hexdigest()
    with pytest.raises(ValueError, match="duplicate benefit request"):
        qualify(manifest_raw, gold_raw, packed(pool), originals)


@pytest.fixture
def baseline_capture(frozen_inputs, tmp_path):
    inputs, gold, _, _ = frozen_inputs
    manifest_raw, gold_raw, pool_raw, originals = inputs()
    manifest = json.loads(manifest_raw)
    snapshot = json.loads(pool_raw)["cases"][0]
    request = {"query": snapshot["bundle"]["query"], "allowed_doc_ids": [gold["doc_id"]]}
    manifest["cases"][0]["request_sha256"] = canonical_digest(request)
    manifest_raw = packed(manifest)
    baseline = tmp_path / "baseline"
    (baseline / "http").mkdir(parents=True)
    path = baseline / "http" / "off-benefit.json"
    receipt = {
        "mode": "off",
        "attempt": 1,
        "status": 200,
        "id": "benefit",
        "request": request,
        "requirement_diagnostics": [{}],
        "initial_disclosure_bundle": snapshot["bundle"],
    }

    def seal():
        raw = packed(receipt)
        path.write_bytes(raw)
        (baseline / "initial-pool-index.json").write_bytes(
            packed(
                {
                    "schema": "fintrace-v1-g3-initial-pool-v1",
                    "manifest_sha256": sha256(manifest_raw).hexdigest(),
                    "gap_retrieval_enabled": False,
                    "cases": [{"id": "benefit", "receipt_sha256": sha256(raw).hexdigest()}],
                }
            )
        )

    return manifest_raw, gold_raw, originals, baseline, path, receipt, seal


def test_qualification_reads_sealed_baseline_and_rejects_modified_bytes(baseline_capture):
    manifest, gold, originals, baseline, path, _, seal = baseline_capture
    seal()
    pool = first_pool_from_baseline(manifest, baseline)
    result = qualify(manifest, gold, pool, originals)
    assert result["qualified_benefit_cases"] == 1
    assert (
        result["baseline_index_sha256"]
        == sha256((baseline / "initial-pool-index.json").read_bytes()).hexdigest()
    )
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="receipt digest differs"):
        first_pool_from_baseline(manifest, baseline)


@pytest.mark.parametrize(
    "override",
    [
        {"mode": "on"},
        {"attempt": 2},
        {"requirement_diagnostics": [{"supplement": {"reason": "verified_progress"}}]},
        {"request": {"query": "Different query", "allowed_doc_ids": ["same-report"]}},
    ],
)
def test_baseline_cannot_be_replaced_with_an_ineligible_attempt(baseline_capture, override):
    manifest, _, _, baseline, _, receipt, seal = baseline_capture
    receipt.update(override)
    seal()
    with pytest.raises(ValueError, match="invalid off first-pass receipt"):
        first_pool_from_baseline(manifest, baseline)


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"status": 503}, "initial_pool_http_failure"),
        ({"initial_disclosure_bundle": None}, "missing_initial_disclosure_bundle"),
    ],
)
def test_baseline_failures_remain_in_the_registered_denominator(baseline_capture, override, reason):
    manifest, gold, originals, baseline, _, receipt, seal = baseline_capture
    receipt.update(override)
    seal()
    result = qualify(manifest, gold, first_pool_from_baseline(manifest, baseline), originals)
    assert result["registered_benefit_cases"] == 1
    assert result["qualified_benefit_cases"] == 0
    assert result["cases"] == [{"id": "benefit", "reason": reason}]


def test_prepared_pool_cannot_override_qualification_verdict(frozen_inputs):
    inputs, _, _, _ = frozen_inputs
    manifest, gold, pool_raw, originals = inputs()
    pool = json.loads(pool_raw)
    pool["cases"][0]["failure"] = "qualified"
    with pytest.raises(ValueError, match="invalid baseline failure"):
        qualify(manifest, gold, packed(pool), originals)


@pytest.fixture
def published_supplement(frozen_inputs):
    inputs, gold, witnesses, _ = frozen_inputs
    _, _, pool, originals = inputs()
    source = gold["source_sha256"]
    aspect = "R01.measurement_method"
    anchor = gold["anchor_page"]
    witness = witnesses[1]
    citation = {
        "evidence_id": "supplemented",
        "doc_id": gold["doc_id"],
        "document_hash": source,
        "quote": witness["quote"],
        "quote_normalized": witness["quote"],
        "quote_hash": sha256(witness["quote"].encode()).hexdigest(),
        "locators": [{"page_no": witness["page_no"], "bbox": witness["bbox"]}],
    }
    source_ref = {**citation, "source_ref": "S1", "quote_ref": "quote-1-0"}
    retrieval = {"hydrated_chunk_ids": ["initial"]}
    off = {
        "initial_disclosure_bundle": json.loads(pool)["cases"][0]["bundle"],
        "requirement_diagnostics": [{"plan_sha256": "plan", "retrieval": retrieval}],
    }
    on = {
        "status": 200,
        "requirement_diagnostics": [
            {
                "plan_sha256": "plan",
                "retrieval": dict(retrieval),
                "supplement": {
                    "reason": "verified_progress",
                    "anchor_page": anchor,
                    "candidate_refs": ["supplemented"],
                    "verified_aspects": [aspect],
                },
                "selection": {
                    "sent": {"quote-1-0": "supplemented"},
                    "aspects": [{"ref": aspect, "novel_witness_refs": ["quote-1-0"]}],
                },
                "output_coverage": [
                    {
                        "ref": aspect,
                        "status": "complete",
                        "quote_refs": ["quote-1-0"],
                        "claim_ids": ["C01"],
                    }
                ],
            }
        ],
        "body": {
            "data": {
                "analysis": {"complete": True},
                "segments": [
                    {"claim_id": "C01", "source_refs": ["S1"], "quote_refs": ["quote-1-0"]}
                ],
                "sources": [source_ref],
                "citations": [citation],
            }
        },
    }
    qualification = {"aspect_refs": [aspect], "anchor_page": anchor}
    return off, on, qualification, gold, originals / f"{source}.pdf"


def test_verified_supplement_is_linked_from_the_claim_to_same_pdf(published_supplement):
    result = _verify_gain(*published_supplement)
    assert result == {"reason": "verified", "verified_aspects": ["R01.measurement_method"]}


@pytest.mark.parametrize(
    "mutation",
    ["claim_link", "wrong_version", "wrong_box", "not_novel", "retrieval_changed"],
)
def test_a_complete_response_without_the_frozen_witness_earns_no_supplement_credit(
    published_supplement, mutation
):
    _, on, _, _, _ = published_supplement
    data = on["body"]["data"]
    diagnostics = on["requirement_diagnostics"][0]
    if mutation == "claim_link":
        data["segments"][0]["source_refs"] = []
    elif mutation == "wrong_version":
        for row in (data["sources"][0], data["citations"][0]):
            row["document_hash"] = "b" * 64
    elif mutation == "wrong_box":
        for row in (data["sources"][0], data["citations"][0]):
            row["locators"][0]["bbox"] = [1, 1, 20, 20]
    elif mutation == "not_novel":
        diagnostics["selection"]["aspects"][0]["novel_witness_refs"] = []
    elif mutation == "retrieval_changed":
        diagnostics["retrieval"] = {"hydrated_chunk_ids": ["other"]}

    result = _verify_gain(*published_supplement)

    assert result["reason"] == (
        "initial_retrieval_changed"
        if mutation == "retrieval_changed"
        else "new_published_witness_unverified"
    )
