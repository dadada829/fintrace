"""Check sealed G3 supplement cases against their initial disclosure bundles and PDFs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "backend"), str(root)]

from app.api.product_quotes import _matches_witness, coverage_quote_options
from app.api.schemas.retrieve import EvidenceBundleModel
from app.rag.original_pdf import read_pdf_boxes
from scripts.fintrace_v1_rag_ablation import canonical_digest

_SHA256 = re.compile(r"[0-9a-f]{64}")
_ARCHIVE_CASE_ID = re.compile(r"[A-Za-z0-9._-]+")


def _indexed(rows: list[dict]) -> dict[str, dict]:
    cases = {row["id"]: row for row in rows}
    if len(cases) != len(rows):
        raise ValueError("duplicate case ID")
    return cases


def read_sealed_receipts(
    manifest_raw: bytes, archive: Path, *, enabled: bool
) -> tuple[str, dict[str, tuple[str, dict]]]:
    """Verify the capture index and read only its frozen first-pass responses."""
    mode = "on" if enabled else "off"
    name = "enabled-pool-index.json" if enabled else "initial-pool-index.json"
    index_raw = (archive / name).read_bytes()
    index = json.loads(index_raw)
    expected_sha = sha256(manifest_raw).hexdigest()
    if (
        index["schema"] != "fintrace-v1-g3-initial-pool-v1"
        or index["manifest_sha256"] != expected_sha
        or index["gap_retrieval_enabled"] is not enabled
    ):
        raise ValueError("receipt index differs from the frozen supplement manifest")
    roster = _indexed(json.loads(manifest_raw)["cases"])
    entries = _indexed(index["cases"])
    if entries.keys() - roster.keys():
        raise ValueError("baseline index includes unregistered cases")

    receipts = {}
    for case_id, item in entries.items():
        if not _ARCHIVE_CASE_ID.fullmatch(case_id):
            raise ValueError(f"invalid baseline case ID: {case_id}")
        raw = (archive / "http" / f"{mode}-{case_id}.json").read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != item["receipt_sha256"]:
            raise ValueError(f"{mode} receipt digest differs for {case_id}")
        receipt = json.loads(raw)
        request_sha = canonical_digest(receipt["request"])
        if (
            receipt["mode"] != mode
            or type(receipt["attempt"]) is not int
            or receipt["attempt"] != 1
            or receipt["id"].replace("/", "-") != case_id
            or request_sha != roster[case_id]["request_sha256"]
            or (
                not enabled
                and any(
                    row.get("supplement") is not None for row in receipt["requirement_diagnostics"]
                )
            )
        ):
            raise ValueError(f"invalid {mode} first-pass receipt for {case_id}")
        receipts[case_id] = (digest, receipt)
    return sha256(index_raw).hexdigest(), receipts


def first_pool_snapshot(manifest_raw: bytes, index_sha: str, receipts: dict) -> bytes:
    snapshots = []
    for case_id, (digest, receipt) in receipts.items():
        snapshot = {
            "id": case_id,
            "request_sha256": canonical_digest(receipt["request"]),
            "receipt_sha256": digest,
            "allowed_doc_ids": receipt["request"]["allowed_doc_ids"],
        }
        if receipt["status"] != 200:
            snapshot["failure"] = "initial_pool_http_failure"
        elif receipt.get("initial_disclosure_bundle") is None:
            snapshot["failure"] = "missing_initial_disclosure_bundle"
        else:
            snapshot["bundle"] = receipt["initial_disclosure_bundle"]
        snapshots.append(snapshot)
    return json.dumps(
        {
            "manifest_sha256": sha256(manifest_raw).hexdigest(),
            "gap_retrieval_enabled": False,
            "baseline_index_sha256": index_sha,
            "cases": snapshots,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def first_pool_from_baseline(manifest_raw: bytes, baseline: Path) -> bytes:
    index_sha, receipts = read_sealed_receipts(manifest_raw, baseline, enabled=False)
    return first_pool_snapshot(manifest_raw, index_sha, receipts)


def _inspect_case(gold: dict, initial: dict, original: Path) -> dict:
    options = coverage_quote_options(
        EvidenceBundleModel.model_validate(initial["bundle"]), disclosure_only=True
    )
    source = gold["source_sha256"]
    anchor = gold["anchor_page"]
    if not options or any(
        (option.fragment.doc_id, option.fragment.document_hash) != (gold["doc_id"], source)
        for option in options
    ):
        return {"reason": "initial_pool_source_mismatch"}
    if not any(
        locator.page_no == anchor and locator.bbox
        for option in options
        for locator in option.fragment.locators
    ):
        return {"reason": "anchor_missing_from_initial_pool"}

    aspects = gold["aspects"]
    if not aspects or any(
        not groups or any(not group for group in groups) for groups in aspects.values()
    ):
        raise ValueError("each required aspect needs a nonempty list of witness alternatives")
    witnesses = [witness for groups in aspects.values() for group in groups for witness in group]
    try:
        raw = original.read_bytes()
        boxes = read_pdf_boxes(
            raw,
            source_sha256=source,
            locations=tuple((row["page_no"], tuple(row["bbox"])) for row in witnesses),
        )
    except (OSError, RuntimeError, ValueError):
        return {"reason": "original_read_failed"}
    if any(
        not row["quote"].strip() or not _matches_witness(row["quote"], text)
        for row, text in zip(witnesses, boxes, strict=True)
    ):
        return {"reason": "witness_not_at_original_location"}

    def in_initial_pool(witness: dict) -> bool:
        return any(_matches_witness(witness["quote"], option.fragment.quote) for option in options)

    missing = []
    unreachable = []
    for aspect, groups in aspects.items():
        if any(all(in_initial_pool(witness) for witness in group) for group in groups):
            continue
        missing.append(aspect)
        if not any(
            all(
                in_initial_pool(witness) or abs(witness["page_no"] - anchor) <= 1
                for witness in group
            )
            for group in groups
        ):
            unreachable.append(aspect)
    if not missing:
        return {"reason": "already_covered"}
    if unreachable:
        return {"reason": "outside_supplement_window", "aspect_refs": unreachable}
    return {"reason": "qualified", "aspect_refs": missing, "anchor_page": anchor}


def qualify(manifest_raw: bytes, gold_raw: bytes, first_pool_raw: bytes, originals: Path) -> dict:
    manifest = json.loads(manifest_raw)
    digest = sha256(manifest_raw).hexdigest()
    first_pool = json.loads(first_pool_raw)
    if (
        manifest["schema"] != "fintrace-v1-ablation-manifest-v1"
        or manifest["feature"] != "gap_retrieval_enabled"
        or first_pool.get("gap_retrieval_enabled") is not False
        or first_pool["manifest_sha256"] != digest
        or sha256(gold_raw).hexdigest() != manifest["identity"]["gold_sha256"]
    ):
        raise ValueError("qualification inputs differ from the frozen supplement manifest")
    minimum = manifest["limits"]["min_positives"]
    if type(minimum) is not int or minimum < 10:
        raise ValueError("G3 supplement qualification requires at least 10 benefit cases")
    roster = _indexed(manifest["cases"])
    gold = _indexed(json.loads(gold_raw)["cases"])
    snapshots = _indexed(first_pool["cases"])
    if snapshots.keys() - roster.keys() or gold.keys() - roster.keys():
        raise ValueError("qualification includes unregistered cases")

    cases = []
    request_digests = set()
    for case_id, case in roster.items():
        if type(case["benefit_group"]) is not bool:
            raise ValueError("benefit group membership must be explicit")
        if not case["benefit_group"]:
            continue
        if case["expected_complete"] is not True:
            raise ValueError("benefit cases must be answerable")
        request_digest = case["request_sha256"]
        if not _SHA256.fullmatch(request_digest) or request_digest in request_digests:
            raise ValueError(f"invalid or duplicate benefit request for {case_id}")
        request_digests.add(request_digest)
        if case_id not in snapshots or case_id not in gold:
            result = {"reason": "missing_qualification_input"}
        else:
            initial = snapshots[case_id]
            target = gold[case_id]
            source = target["source_sha256"]
            if initial["request_sha256"] != request_digest or not _SHA256.fullmatch(source):
                raise ValueError(f"invalid request or original binding for {case_id}")
            failure = initial.get("failure")
            if failure is not None:
                if failure not in (
                    "initial_pool_http_failure",
                    "missing_initial_disclosure_bundle",
                ):
                    raise ValueError(f"invalid baseline failure for {case_id}")
                result = {"reason": failure}
            elif (
                "allowed_doc_ids" in initial and target["doc_id"] not in initial["allowed_doc_ids"]
            ):
                result = {"reason": "original_outside_baseline_request"}
            else:
                result = _inspect_case(target, initial, originals / f"{source}.pdf")
        cases.append({"id": case_id, **result})
    blocked = [case["id"] for case in cases if case["reason"] != "qualified"]
    qualified = len(cases) - len(blocked)
    blockers = ["unqualified_registered_case"] if blocked else []
    if qualified < minimum:
        blockers.append("insufficient_benefit_denominator")
    return {
        "manifest_sha256": digest,
        "first_pool_sha256": sha256(first_pool_raw).hexdigest(),
        **(
            {"baseline_index_sha256": first_pool["baseline_index_sha256"]}
            if "baseline_index_sha256" in first_pool
            else {}
        ),
        "registered_benefit_cases": len(cases),
        "qualified_benefit_cases": qualified,
        "blockers": blockers,
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "gold", "originals", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--baseline", type=Path, help="Sealed initial pool capture directory")
    inputs.add_argument("--first-pool", type=Path, help="Previously prepared pool JSON")
    args = parser.parse_args()
    manifest_raw = args.manifest.read_bytes()
    first_pool = (
        first_pool_from_baseline(manifest_raw, args.baseline)
        if args.baseline is not None
        else args.first_pool.read_bytes()
    )
    result = qualify(
        manifest_raw,
        args.gold.read_bytes(),
        first_pool,
        args.originals,
    )
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    if result["blockers"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
