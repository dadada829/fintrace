"""在负责人环境登记真实复核回复；保留旧工作区，仅回传聚合状态。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

from scripts.p3_annotation_source_parts import assignment_documents
from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold
from scripts.p3_owner_annotation_workspace import (
    check,
    checked_review,
    content_valid,
    frozen_metadata,
    prepare_root,
    read_object,
)
from scripts.p3_seal_contract import private_path
from scripts.p3_seal_holdout import owner_file
from scripts.p3_split_contract import DocumentPlan
from scripts.p3_split_gold import write_new


def record(root: Path, previous: str, target: str, draft: str, reviewed_sha: str) -> dict:
    root = prepare_root(root)
    old, new, book = (private_path(root, n) for n in (previous, target, draft))
    if old == new or new.exists():
        raise ValueError("new_review_version_required")
    if content_sha256(owner_file(root, book / "review.md")) != reviewed_sha:
        raise ValueError("owner_review_book_changed")
    gold, gold_sha = load_gold(
        book / "gold.json", book / "gold.access.json", operator="project_owner"
    )
    if len(gold.cases) != 40 or len(gold.negative_controls) != 21:
        raise ValueError("owner_review_denominator_changed")
    plan = DocumentPlan.model_validate(
        read_object(Path("metadata/document-split-v3.json").read_bytes())
    )
    source = read_object(Path("metadata/source-roster-snapshot-v2.json").read_bytes())
    metadata = frozen_metadata(root, old, plan, source)
    expected_content = {c.gold_id: canonical_sha256(c.model_dump(mode="json")) for c in gold.cases}
    expected_content.update(
        {c.control_id: canonical_sha256(c.model_dump(mode="json")) for c in gold.negative_controls}
    )
    reviewed_items = {}
    for assignment in metadata["assignments"]:
        name = assignment["assignment_id"]
        item = read_object(owner_file(root, old / (name + ".json")))
        content = content_valid(
            item,
            assignment,
            source_documents=assignment_documents(metadata, assignment["document_id"])
            if assignment["kind"]
            else None,
        )
        if (
            content is None
            or canonical_sha256(content.model_dump(mode="json")) != expected_content[name]
        ):
            raise ValueError("owner_review_content_changed")
        item["review"] = {
            "status": "reviewed",
            "reviewer_id": "project_owner",
            "content_sha256": expected_content[name],
        }
        if not checked_review(item, content):
            raise ValueError("owner_review_binding_failed")
        reviewed_items[name] = item
    if len(reviewed_items) != 61:
        raise ValueError("owner_review_assignment_changed")
    # 全部内容与实际复核包相同后才生成新版本；历史工作区不写入。
    shutil.copytree(old, new)
    os.chmod(new, 0o700)
    for name, item in reviewed_items.items():
        path = new / (name + ".json")
        path.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(path, 0o600)
    receipt = {
        "schema_version": "p3-owner-private-review-receipt-v1",
        "reviewer_id": "project_owner",
        "owner_reply": "通过",
        "reviewed_book_sha256": reviewed_sha,
        "reviewed_gold_sha256": gold_sha,
        "reviewed_source_catalog_sha256": content_sha256(owner_file(root, book / "sources.json")),
        "reviewed_items": expected_content,
        "reviewed_count": 61,
        "scope": "annotation_content_only",
        "formal_acceptance": False,
        "source_part_qualification_approved": False,
        "isolation_approved": False,
    }
    write_new(new / "owner-review-receipt.json", receipt)
    result = check(root, target, plan, source)
    result["owner_review_receipt_sha256"] = content_sha256(
        (new / "owner-review-receipt.json").read_bytes()
    )
    result["reviewed_book_sha256"] = reviewed_sha
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--previous", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--draft", required=True)
    p.add_argument("--reviewed-sha", required=True)
    a = p.parse_args()
    try:
        result = record(a.root, a.previous, a.target, a.draft, a.reviewed_sha)
    except Exception as exc:  # noqa: BLE001 — 私有题目与正文禁止回传异常内容。
        print(
            json.dumps(
                {
                    "status": "owner_review_record_refused",
                    "error_type": type(exc).__name__,
                    "private_content_returned": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
