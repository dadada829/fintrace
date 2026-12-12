"""A-share stage payloads and source-backed atomic publication."""

import json
from dataclasses import replace
from hashlib import sha256
from unittest.mock import AsyncMock
from uuid import UUID

import pymupdf
import pytest

from app.api.product_quotes import coverage_quote_options, parse_quote_decision
from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import SourceLocatorModel
from app.rag.hydration import normalize_quote, quote_hash
from app.rag.original_pdf import read_pdf_regions
from tests.test_answer_a_share import _scope
from tests.test_answer_composite import _case_request
from tests.test_answer_synthesis import draft_payload, fake_provider, verification_payload


@pytest.mark.parametrize(
    "mode", ["verified", "forged_source", "final_source_lost", "unknown_claim"]
)
@pytest.mark.parametrize("staged", [False, True])
async def test_stage_context_preserves_originals_and_publishes_only_used_citations(
    monkeypatch, mode, staged
):
    question = "同一份报告内安装合同的收入确认时点是什么"
    case = _case_request(monkeypatch, disclosure=question)
    profile, _ = _scope()
    case.manager.file.answer_synthesis.a_share_profile = profile.model_copy(
        update={
            "metric_codes": profile.metric_codes | {"total_revenue"},
            "requirement_coverage_enabled": True,
            "stage_context_enabled": staged,
        }
    )
    case.text.query = question
    quote = "安装合同在客户验收时确认收入。试运行不视为验收。"
    alternative = "安装合同的验收依据由合同约定。"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for y, text in ((80, "12.5"), (120, quote), (160, alternative)):
            page.insert_text((80, y), text, fontname="china-s")
        raw = pdf.tobytes()
    digest = sha256(raw).hexdigest()
    regions = {
        reg.quote: reg
        for reg in read_pdf_regions(raw, source_sha256=digest, pages=frozenset({1}))
        if reg.kind == "line"
    }
    numeric = case.numeric.items[0].source_fragments[0]
    template = case.text.items[0]
    doc_id = UUID(numeric.doc_id)
    case.session.execute.return_value = {
        (doc_id, digest, numeric.source_version, "报告.pdf", "native_pdf"),
    }

    def bind(fragment, text, original):
        normalized = normalize_quote(text)
        fragment.document_hash = digest
        fragment.quote = text
        fragment.quote_normalized = normalized
        fragment.quote_hash = quote_hash(normalized)
        fragment.locators = [SourceLocatorModel(page_no=1, bbox=list(regions[original].bbox))]
        return fragment

    bind(numeric, "12.5", "12.5")
    claimed = "安装合同在开始试运行时确认收入。" if mode == "forged_source" else quote
    case.text.items = [
        template.model_copy(
            update={
                "evidence_id": f"Q{i}",
                "source_fragments": [
                    bind(template.source_fragments[0].model_copy(deep=True), text, raw_text)
                ],
            }
        )
        for i, (text, raw_text) in enumerate(((claimed, quote), (alternative, alternative)))
    ]
    fixture_deps = retrieve._deps
    loader = AsyncMock(side_effect=[raw, None if mode == "final_source_lost" else raw])
    monkeypatch.setattr(
        retrieve, "_deps", lambda request: replace(fixture_deps(request), original_source=loader)
    )
    guard = AsyncMock(return_value=None)
    monkeypatch.setattr(
        upload_product,
        "_profile_query",
        AsyncMock(return_value=(retrieve._parse(case.body), guard)),
    )
    refs = ("R01.topic", "R01.recognition_timing")

    async def choose(request, bundle, principal, *, requirement, **kwargs):
        options = tuple(coverage_quote_options(bundle, disclosure_only=True))
        quotes = {option.option_id: option.fragment.quote for option in options}
        return parse_quote_decision(
            {
                "ids": list(quotes),
                "complete": True,
                "missing": [],
                "support": [
                    {"id": "quote-0-0", "quote": claimed.split("。")[0], "aspect": ref}
                    for ref in refs
                ]
                + [{"id": "quote-1-0", "quote": alternative, "aspect": refs[0]}],
                "aspects": [{"ref": ref, "status": "covered", "reason": None} for ref in refs],
            },
            quotes,
            sent_options=options,
            required_aspects=requirement.aspect_refs,
        )

    monkeypatch.setattr(upload_product, "select_quotes", choose)
    draft = draft_payload()
    draft["claims"][0].update(text_template=quote, requirement_refs=list(refs))
    verification = verification_payload()
    verification["requirements"] = [
        {"requirement_ref": ref, "claim_ids": ["C01"], "status": "complete"} for ref in refs
    ]
    if mode == "unknown_claim":
        verification["claims"][0]["status"] = "unknown"
    calls = fake_provider(monkeypatch, draft=draft, verdict=verification)
    result = await upload_product.product_answer(case.request, case.body)
    assert result["analysis"]["complete"] is (mode == "verified")
    if mode == "verified":
        generation, verifier = [json.loads(body["messages"][1]["content"]) for _, body in calls]
        assert "claim_witness_refs" not in generation["context"]
        if staged:
            assert verifier["context"]["claim_witness_refs"] == {"C01": ["quote-0-0:1"]}
        assert verifier["deterministic_claim"]["numeric"]["exact_value"] == "12.5"
        assert "deterministic_claim" not in generation
        assert generation["context"]["quotes"][0]["quote"] == quote
        if staged:
            assert set(generation["context"]["aspect_witnesses"][0][1]) == {
                "quote-0-0:1",
                "quote-1-0:1",
            }
            assert all("evidence_id" not in item for item in generation["context"]["quotes"])
            assert result["synthesis"]["context_policy"] == "a-share-stage-context-v1"
        assert [citation["quote"] for citation in result["citations"]] == ["12.5", quote]
    else:
        assert not result["citations"] and not result["evidence"]["answer_slots"]
        if mode != "unknown_claim":
            assert result["analysis"]["reason_code"] == "source_identity_unavailable"
            assert result["evidence"]["items"] == []
        if mode == "forged_source":
            assert not calls
    assert loader.await_count == (2 if mode in {"verified", "final_source_lost"} else 1)
