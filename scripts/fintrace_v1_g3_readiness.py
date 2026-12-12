"""Check whether a frozen V1 G3 supplement batch can start formal pairing."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.fintrace_v1_g2_intake import verify_intake
from scripts.fintrace_v1_rag_ablation import canonical_digest

_SHA256 = re.compile(r"[0-9a-f]{64}")
_SCHEMA = "fintrace-v1-g3-readiness-v1"
_INPUTS = ("handoff", "signoff", "g1", "g2", "qualification", "resource_plan")


def _load(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def _positive_limit(value) -> bool:
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return False
    return amount.is_finite() and amount > 0


def check_readiness(
    manifest_path: Path,
    handoff: Path,
    *,
    signoff: Path | None = None,
    g1: Path | None = None,
    g2: Path | None = None,
    qualification: Path | None = None,
    resource_plan: Path | None = None,
) -> dict:
    frozen, manifest_sha = _load(manifest_path)
    if (
        frozen["schema"] != "fintrace-v1-ablation-manifest-v1"
        or frozen["feature"] != "gap_retrieval_enabled"
    ):
        raise ValueError("a frozen G3 supplement manifest is required")
    identity = frozen["identity"]
    if identity.keys() != {
        "candidate_sha256",
        "corpus_sha256",
        "authorization_sha256",
        "gold_sha256",
        "resource_plan_sha256",
    } or any(not _SHA256.fullmatch(digest) for digest in identity.values()):
        raise ValueError(
            "the manifest must bind candidate, corpus, authorization, Gold and resources"
        )

    cases = frozen["cases"]
    ids = {case["id"] for case in cases}
    if len(ids) != len(cases) or any(
        not _SHA256.fullmatch(case["request_sha256"])
        or any(type(case[key]) is not bool for key in ("expected_complete", "benefit_group"))
        for case in cases
    ):
        raise ValueError("the manifest must register distinct cases with explicit eligibility")
    benefit = {case["id"] for case in cases if case["benefit_group"]}
    answerable = {case["id"] for case in cases if case["expected_complete"]}
    limits = frozen["limits"]
    blockers = []
    if benefit - answerable or len(benefit) < max(10, limits["min_positives"]):
        blockers.append("insufficient_or_invalid_benefit_roster")
    if len(answerable) < 12 or not ids - answerable:
        blockers.append("incomplete_disclosure_roster")
    if (
        limits["min_gain_bp"] < 1000
        or limits["min_correct_bp"] < 8000
        or not 0 < limits["max_p95_ms"] <= 60000
        or limits["max_supplements"] != 1
        or not all(_positive_limit(limits[key]) for key in ("max_case_cny", "max_arm_cny"))
    ):
        blockers.append("invalid_g3_limits")

    intake = verify_intake(handoff, signoff)
    approved = {}
    if signoff is None:
        blockers.append("independent_source_and_gold_signoff_missing")
    else:
        signoff_record, signoff_digest = _load(signoff)
        if (
            intake["signoff_sha256"] != signoff_digest
            or intake["run_manifest_sha256"] != manifest_sha
            or intake["gold_sha256"] != identity["gold_sha256"]
        ):
            raise ValueError("independent signoff differs from the frozen G3 manifest or Gold")
        approved = signoff_record.get("g3", {})

    inputs = {}
    signed_reports_sha = canonical_digest(intake.get("signed_report_sha256", {}))
    for stage, path in (("g1", g1), ("g2", g2)):
        if path is None:
            blockers.append(f"{stage}_acceptance_missing")
            continue
        receipt, digest = _load(path)
        inputs[f"{stage}_sha256"] = digest
        if (
            approved.get(f"{stage}_sha256") != digest
            or receipt.get("gate") != stage.upper()
            or receipt.get("mode") != "independent"
            or receipt.get("status") != "passed"
            or receipt.get("blockers") != []
            or receipt.get("candidate_sha256") != identity["candidate_sha256"]
            or receipt.get("corpus_sha256") != identity["corpus_sha256"]
            or receipt.get("handoff_sha256") != intake["handoff_sha256"]
            or receipt.get("signed_reports_sha256") != signed_reports_sha
        ):
            blockers.append(f"{stage}_acceptance_unverified")

    qualification_binding = None
    if qualification is None:
        blockers.append("benefit_qualification_missing")
    else:
        receipt, digest = _load(qualification)
        inputs["qualification_sha256"] = digest
        rows = receipt["cases"]
        qualification_binding = {
            "baseline_index_sha256": receipt.get("baseline_index_sha256"),
            "qualification_payload_sha256": canonical_digest(receipt),
        }
        if (
            approved.get("qualification_sha256") != digest
            or receipt["manifest_sha256"] != manifest_sha
            or not _SHA256.fullmatch(receipt.get("baseline_index_sha256", ""))
            or receipt["blockers"] != []
            or receipt["registered_benefit_cases"] != len(benefit)
            or receipt["qualified_benefit_cases"] != len(benefit)
            or len(rows) != len(benefit)
            or {row["id"] for row in rows} != benefit
            or any(row["reason"] != "qualified" for row in rows)
        ):
            blockers.append("benefit_qualification_unverified")

    if resource_plan is None:
        blockers.append("resource_plan_missing")
    else:
        plan, digest = _load(resource_plan)
        inputs["resource_plan_sha256"] = digest
        if (
            digest != identity["resource_plan_sha256"]
            or plan.get("limits") != limits
            or any(not plan.get(key) for key in ("provider_ref", "endpoint_ref", "model_ref"))
        ):
            blockers.append("resource_plan_unverified")
        authorization = approved.get("resource_authorization", {})
        if (
            authorization.get("resource_plan_sha256") != digest
            or not authorization.get("approved_by")
            or not authorization.get("approved_at")
        ):
            blockers.append("separate_cost_authorization_unverified")

    return {
        "schema": _SCHEMA,
        "status": "ready_for_formal_pairing" if not blockers else "blocked",
        "manifest_sha256": manifest_sha,
        "source_and_gold": intake,
        "answerable_cases": len(answerable),
        "registered_benefit_cases": len(benefit),
        "receipt_sha256": inputs,
        "qualification_binding": qualification_binding,
        "blockers": blockers,
    }


def write_readiness(output: Path, manifest: Path, **inputs: Path | None) -> dict:
    result = check_readiness(manifest, **inputs)
    references = {}
    for name, path in inputs.items():
        if path is None:
            continue
        try:
            references[name] = os.path.relpath(path.resolve(), output.resolve().parent)
        except ValueError:
            # Windows cannot make a relative path across volume boundaries.
            references[name] = str(path.resolve())
    with output.open("x", encoding="utf-8") as stream:
        json.dump({**result, "input_paths": references}, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return result


def recheck_readiness(path: Path, manifest: Path, *, manifest_sha256: str) -> dict:
    """Revalidate the actual admission inputs before accepting a formal score."""
    saved, digest = _load(path)
    if (
        saved.get("schema") != _SCHEMA
        or saved.get("status") != "ready_for_formal_pairing"
        or saved.get("manifest_sha256") != manifest_sha256
        or saved.get("blockers") != []
    ):
        raise ValueError("the G3 readiness receipt does not admit this frozen manifest")
    references = saved.pop("input_paths", {})
    if (
        not isinstance(references, dict)
        or references.keys() != set(_INPUTS)
        or any(not isinstance(value, str) or not value for value in references.values())
    ):
        raise ValueError("the G3 readiness receipt is missing its admission inputs")
    current = check_readiness(
        manifest, **{key: path.parent / value for key, value in references.items()}
    )
    if current != saved or current["blockers"]:
        raise ValueError("the G3 admission inputs changed after readiness was recorded")
    return {
        "readiness_sha256": digest,
        "signoff_sha256": current["source_and_gold"]["signoff_sha256"],
        **current["receipt_sha256"],
        **current["qualification_binding"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "handoff", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    for name in ("signoff", "g1", "g2", "qualification", "resource-plan"):
        parser.add_argument(f"--{name}", type=Path)
    args = parser.parse_args()
    result = write_readiness(
        args.output,
        args.manifest,
        handoff=args.handoff,
        signoff=args.signoff,
        g1=args.g1,
        g2=args.g2,
        qualification=args.qualification,
        resource_plan=args.resource_plan,
    )
    if result["blockers"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
