"""Verify that new same-report evidence reached the published G3 claim."""

import json
from hashlib import sha256
from pathlib import Path

from app.answer.grounding import check_pdf_citations
from app.api.product_quotes import _matches_witness, coverage_quote_options
from app.api.schemas.retrieve import EvidenceBundleModel
from scripts.fintrace_v1_g3_gap_qualify import (
    first_pool_snapshot,
    qualify,
    read_sealed_receipts,
)


def _linked_citations(data: dict, coverage: dict, refs: set[str], sent: dict) -> list[dict]:
    links = {
        (quote, source)
        for segment in data["segments"]
        if segment.get("claim_id") in coverage["claim_ids"]
        for quote in refs.intersection(segment.get("quote_refs", ()))
        for source in segment["source_refs"]
    }
    return [
        citation
        for source, citation in zip(data["sources"], data["citations"], strict=True)
        if (source.get("quote_ref"), source["source_ref"]) in links
        and citation["evidence_id"] == sent[source["quote_ref"]]
        and all(
            source.get(key) == citation.get(key)
            for key in (
                "doc_id",
                "document_hash",
                "source_version",
                "parser_version",
                "locator_version",
                "quote_hash",
                "locators",
            )
        )
    ]


def _covers_new_witnesses(
    alternatives: list, baseline_quotes: list[str], citations: list[dict]
) -> bool:
    def was_available(witness):
        return any(_matches_witness(witness["quote"], quote) for quote in baseline_quotes)

    for group in alternatives:
        missing = [witness for witness in group if not was_available(witness)]
        if missing and all(
            any(
                _matches_witness(witness["quote"], citation["quote"])
                and any(loc["page_no"] == witness["page_no"] for loc in citation["locators"])
                for citation in citations
            )
            for witness in missing
        ):
            return True
    return False


def _verify_gain(off: dict, on: dict, qualification: dict, gold: dict, original: Path) -> dict:
    if on["status"] != 200 or not on["body"]["data"]["analysis"]["complete"]:
        return {"reason": "no_complete_delivery"}
    if len(off["requirement_diagnostics"]) != 1 or len(on["requirement_diagnostics"]) != 1:
        return {"reason": "missing_disclosure_diagnostics"}
    before = off["requirement_diagnostics"][0]
    after = on["requirement_diagnostics"][0]
    if (
        not before.get("retrieval")
        or not before.get("plan_sha256")
        or any(before.get(key) != after.get(key) for key in ("plan_sha256", "retrieval"))
        or before.get("attempt", {}).get("calibration_ref")
        != after.get("attempt", {}).get("calibration_ref")
    ):
        return {"reason": "initial_retrieval_changed"}
    supplement = after.get("supplement") or {}
    anchor = qualification["anchor_page"]
    if supplement.get("reason") != "verified_progress" or supplement["anchor_page"] != anchor:
        return {"reason": "no_verified_supplement_at_registered_anchor"}

    initial = EvidenceBundleModel.model_validate(off["initial_disclosure_bundle"])
    initial_ids = {item.evidence_id for item in initial.items}
    added = set(supplement["candidate_refs"]) - initial_ids
    baseline_quotes = [
        option.fragment.quote for option in coverage_quote_options(initial, disclosure_only=True)
    ]
    data = on["body"]["data"]
    selection = after.get("selection", {})
    sent = selection.get("sent", {})
    selected = {row["ref"]: row for row in selection.get("aspects", ())}
    delivered = {row["ref"]: row for row in after.get("output_coverage", ())}
    original_sha = gold["source_sha256"]
    try:
        raw = original.read_bytes()
    except OSError:
        return {"reason": "original_read_failed"}
    verified = []
    for aspect in qualification["aspect_refs"]:
        coverage = delivered.get(aspect, {})
        if coverage.get("status") != "complete" or aspect not in supplement["verified_aspects"]:
            continue
        refs = {
            ref
            for ref in selected.get(aspect, {}).get("novel_witness_refs", ())
            if ref in coverage["quote_refs"] and sent.get(ref) in added
        }
        linked = _linked_citations(data, coverage, refs, sent)
        citations = [
            citation
            for citation in linked
            if (citation["doc_id"], citation["document_hash"]) == (gold["doc_id"], original_sha)
            and all(
                type(loc["page_no"]) is int and abs(loc["page_no"] - anchor) <= 1
                for loc in citation["locators"]
            )
        ]
        if check_pdf_citations(raw, original_sha, citations) and _covers_new_witnesses(
            gold["aspects"][aspect], baseline_quotes, citations
        ):
            verified.append(aspect)
    return {
        "reason": (
            "verified"
            if len(verified) == len(qualification["aspect_refs"])
            else "new_published_witness_unverified"
        ),
        "verified_aspects": verified,
    }


def supplement_evidence(
    manifest_raw: bytes,
    gold_raw: bytes,
    capture: Path,
    originals: Path,
    off_archive: Path,
    on_archive: Path,
    *,
    enabled_capture: Path | None = None,
) -> dict:
    off_sha, off_receipts = read_sealed_receipts(manifest_raw, capture, enabled=False)
    on_sha, on_receipts = read_sealed_receipts(
        manifest_raw, enabled_capture or capture, enabled=True
    )
    qualification = qualify(
        manifest_raw, gold_raw, first_pool_snapshot(manifest_raw, off_sha, off_receipts), originals
    )
    for receipts, archive in ((off_receipts, off_archive), (on_receipts, on_archive)):
        for directory in archive.iterdir():
            if not directory.is_dir():
                continue
            case_id = directory.name
            if (
                case_id not in receipts
                or json.loads((directory / "response.json").read_bytes())
                != receipts[case_id][1]["body"]
            ):
                raise ValueError(
                    f"scored response differs from the sealed G3 receipt for {case_id}"
                )

    gold = {row["id"]: row for row in json.loads(gold_raw)["cases"]}
    verified_cases = []
    cases = []
    for entry in qualification["cases"]:
        case_id = entry["id"]
        if entry["reason"] != "qualified":
            result = {"reason": "benefit_case_unqualified"}
        elif case_id not in on_receipts:
            result = {"reason": "missing_enabled_receipt"}
        else:
            target = gold[case_id]
            result = _verify_gain(
                off_receipts[case_id][1],
                on_receipts[case_id][1],
                entry,
                target,
                originals / f"{target['source_sha256']}.pdf",
            )
        if result["reason"] == "verified":
            verified_cases.append(case_id)
        cases.append({"id": case_id, **result})
    return {
        "manifest_sha256": sha256(manifest_raw).hexdigest(),
        "off_index_sha256": off_sha,
        "on_index_sha256": on_sha,
        "verified_case_ids": verified_cases,
        "qualification": qualification,
        "blockers": qualification["blockers"],
        "cases": cases,
    }
