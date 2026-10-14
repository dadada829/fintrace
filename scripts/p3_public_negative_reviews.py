"""加载负责人批准的剩余 37 条公开负例；原五条收据继续独立核验。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.p3_gold_contract import canonical_sha256, content_sha256

ROOT = Path(__file__).resolve().parents[1]
REMAINING_REVIEW = ROOT / "docs/evaluation/p3/public-negative-semantic-remaining-reviewed-v1"
REVIEW_PACKET = ROOT / "docs/evaluation/p3/public-negative-semantic-remaining-v1"
# 绑定真实用户批准的原始收据；复制后重新签摘要不能制造新的负责人批准。
OWNER_RECEIPT_SHA = "bff28427da063273670b82411f0acb3ab9f70d1dedf3bab6b8baad6a23cabc69"
OLD_RECEIPT_SHA = "a1bb7b54053f04f43ab3a2fcd2962e46ddb33d18e4caf39bb2ac3a39de24cd0f"
REVIEW_REQUEST_SHA = "fb19ba4f3825d915a4373fe71dbdf21b37f662878e62f7848878c18b89c42487"


def load_remaining_review(
    directory: Path | None, proposals: list[dict[str, Any]]
) -> dict[str, Any]:
    """收据只授权冻结的标签和前提，不包含候选响应或校准批准。"""
    if directory is None:
        return {}
    receipt_raw = (directory / "owner-approval.json").read_bytes()
    if content_sha256(receipt_raw) != OWNER_RECEIPT_SHA:
        raise ValueError("remaining_negative_owner_receipt_drift")
    receipt = json.loads(receipt_raw)
    request_raw = (REVIEW_PACKET / "review-request.json").read_bytes()
    if content_sha256(request_raw) != REVIEW_REQUEST_SHA:
        raise ValueError("remaining_negative_review_request_drift")
    request = json.loads(request_raw)
    for name, digest in request["files"].items():
        if Path(name).name != name or content_sha256((REVIEW_PACKET / name).read_bytes()) != digest:
            raise ValueError("remaining_negative_review_package_drift")
    if (
        receipt.get("status") != "reviewed"
        or receipt.get("reviewer_role") != "owner"
        or receipt.get("authorization_source") != "current_user_instruction"
        or receipt.get("actual_user_response") != "已审阅，37 条语义复核通过"
        or receipt.get("review_request_sha256") != REVIEW_REQUEST_SHA
        or receipt.get("package_sha256") != canonical_sha256(request["files"])
        or receipt.get("package_sha256") != request["package_sha256"]
        or receipt.get("candidate_outputs_included") is not False
        or receipt.get("independent_review_complete") != 37
        or receipt.get("proposals_sha256") != request.get("proposal_snapshot_sha256")
    ):
        raise ValueError("remaining_negative_review_not_authorized_or_bound")
    records = json.loads((REVIEW_PACKET / "controls-and-preconditions.json").read_bytes())
    keys = {r["control"]["control_id"] for r in records}
    controls = {p["control"]["control_id"]: p for p in proposals}
    if (
        len(records) != 37
        or len(keys) != 37
        or len(controls) != len(proposals)
        or set(receipt["controls"]) != keys
        or not keys <= controls.keys()
    ):
        raise ValueError("remaining_negative_review_controls_incomplete")
    reviewed = {}
    for row in records:
        control = row["control"]
        key = control["control_id"]
        proof = row["precondition"]
        approved = receipt["controls"][key]
        proposal = controls[key]
        if (
            control != proposal["control"]
            or approved["control_sha256"] != canonical_sha256(control)
            or approved["source_sha256"] != proposal["precondition"]["source_sha256"]
            or proof["source_sha256"] != approved["source_sha256"]
            or proof["seed_ids"] != proposal["precondition"]["seed_case_ids"]
            or approved["expected_sufficiency"] != control["expected_sufficiency"]
            or approved["category"] != control["category"]
            or proof["corpus_predicate_verified"] is not True
        ):
            raise ValueError("remaining_negative_control_or_source_drift")
        reviewed[key] = {
            "source_sha256": approved["source_sha256"],
            "review_package_sha256": receipt["package_sha256"],
            "review_receipt_sha256": OWNER_RECEIPT_SHA,
            "review_expected_sufficiency": approved["expected_sufficiency"],
            "approved_predicate": proof["predicate"],
            "approved_corpus_sha256": proof["corpus_sha256"],
            "review_scope": "remaining_37_frozen_labels_and_preconditions",
        }
    return reviewed


def combine_reviews(
    previous: dict[str, Any], remaining: dict[str, Any], proposals: list[dict[str, Any]]
) -> dict[str, Any]:
    """新增批准必须与原五条无交集并完整覆盖冻结的 42 条。"""
    if not remaining:
        return previous
    required = {p["control"]["control_id"] for p in proposals}
    if (
        len(previous) != 5
        or len(remaining) != 37
        or previous.keys() & remaining.keys()
        or previous.keys() | remaining.keys() != required
        or any(r["review_receipt_sha256"] != OLD_RECEIPT_SHA for r in previous.values())
    ):
        raise ValueError("public_negative_combined_review_incomplete_or_drifted")
    return {**previous, **remaining}


def verify_current_review(
    review: dict[str, Any],
    *,
    source_sha: str,
    corpus_sha: str,
    passed: bool,
    details: dict[str, Any],
) -> None:
    """新的通用批准不覆盖工程前提失败；与被批准的原语料和谓词逐项比较。"""
    if (
        not passed
        or review["source_sha256"] != source_sha
        or review["approved_corpus_sha256"] != corpus_sha
        or review["approved_predicate"] != details
    ):
        raise ValueError("reviewed_negative_current_corpus_or_predicate_drift")
