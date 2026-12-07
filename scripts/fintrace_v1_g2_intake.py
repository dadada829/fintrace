"""Verify G2 public originals and signed metadata without opening sealed Gold."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from hashlib import file_digest, sha256
from pathlib import Path

_SHA256 = re.compile(r"[0-9a-f]{64}")
_CNINFO_ATTACHMENT = re.compile(
    r"https://static\.cninfo\.com\.cn/finalpage/\d{4}-\d\d-\d\d/\d+\.pdf", re.I
)


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _reviewer_ref(review: dict) -> str:
    reviewer = review.get("reviewer_ref", "").strip()
    if (
        not reviewer
        or not review.get("signed_at")
        or review.get("independent_of_tuning") is not True
    ):
        raise ValueError("independent Gold review needs an identified reviewer and attestation")
    return reviewer


def verify_intake(handoff_path: Path, signoff_path: Path | None = None) -> dict:
    source_root = handoff_path.resolve().parent
    raw_handoff = handoff_path.read_bytes()
    handoff = json.loads(raw_handoff)
    handoff_sha = sha256(raw_handoff).hexdigest()
    reports = {}
    announcement_ids: set[str] = set()
    hashes: set[str] = set()
    for issuer in handoff["issuers"]:
        for report in issuer["reports"]:
            report_id = report["id"]
            sha = report["sha256"]
            announcement_id = str(report["announcement_id"])
            if (
                report_id != f"{issuer['code']}-{report['year']}"
                or report_id in reports
                or announcement_id in announcement_ids
                or sha in hashes
                or report["status"] != "source_prechecked"
                or not _SHA256.fullmatch(sha)
                or not _CNINFO_ATTACHMENT.fullmatch(report["url"])
            ):
                raise ValueError(f"invalid or duplicate official report: {report_id}")
            path = (source_root / report["file"]).resolve()
            if (
                not path.is_relative_to(source_root)
                or not path.is_file()
                or path.stat().st_size != report["bytes"]
                or _sha(path) != sha
            ):
                raise ValueError(f"missing or changed original: {report_id}")
            reports[report_id] = (issuer["code"], report["year"], sha)
            announcement_ids.add(announcement_id)
            hashes.add(sha)

    result = {
        "handoff_sha256": handoff_sha,
        "verified_originals": len(reports),
        "candidate_engineering_manifest_sha256": handoff["candidate_engineering_manifest_sha256"],
        "status": "pending_source_and_gold_signoff",
    }
    if signoff_path is None:
        return result

    raw_signoff = signoff_path.read_bytes()
    signoff = json.loads(raw_signoff)
    if signoff["handoff_sha256"] != handoff_sha:
        raise ValueError("signoff belongs to a different source handoff")
    custodian = signoff["custodian"]
    if not custodian.get("reviewer_ref") or not custodian.get("signed_at"):
        raise ValueError("source approval needs an identified custodian and signoff date")
    accepted = set()
    years: dict[str, set[int]] = defaultdict(set)
    industries: dict[str, set[str]] = defaultdict(set)
    for source in custodian["accepted_reports"]:
        key = source["id"]
        registered = reports.get(key)
        section = source["industry_section"]
        if (
            key in accepted
            or registered is None
            or source["sha256"] != registered[2]
            or source["private_exposure_cleared"] is not True
            or not re.fullmatch(r"[A-IK-T]", section)
        ):
            raise ValueError(f"unverified, duplicate, or financial-sector signed source: {key}")
        accepted.add(key)
        years[registered[0]].add(registered[1])
        industries[registered[0]].add(section)
    if (
        len(years) < 8
        or any(not any(year + 1 in available for year in available) for available in years.values())
        or len(set().union(*industries.values())) < 3
    ):
        raise ValueError(
            "signed sources do not meet the issuer, consecutive-year, or industry minimum"
        )

    gold = signoff["gold"]
    run_manifest_sha = signoff.get("run_manifest_sha256")
    if run_manifest_sha is not None and not _SHA256.fullmatch(run_manifest_sha):
        raise ValueError("invalid run manifest digest in signoff")
    if (
        not _SHA256.fullmatch(gold["sha256"])
        or not gold["sealed_ref"]
        or not gold["calculation_policy"]
        or not gold["disagreement_record_ref"]
        or sorted(gold["report_ids"]) != sorted(accepted)
        or _reviewer_ref(gold["annotation"]) == _reviewer_ref(gold["review"])
    ):
        raise ValueError(
            "sealed Gold must match the signed sources and have two distinct reviewers"
        )
    return result | {
        "status": "source_and_gold_metadata_verified",
        "signoff_sha256": sha256(raw_signoff).hexdigest(),
        "gold_sha256": gold["sha256"],
        "run_manifest_sha256": run_manifest_sha,
        "signed_issuer_count": len(years),
        "signed_report_count": len(accepted),
        "signed_report_sha256": {key: reports[key][2] for key in sorted(accepted)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--signoff", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_intake(args.handoff, args.signoff), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
