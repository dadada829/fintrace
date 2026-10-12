"""将负责人真实新增附件资格回复绑定私有元数据；不修改历史工作区。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

from scripts.p3_annotation_source_parts import validated_parts
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_owner_annotation_workspace import (
    check,
    frozen_metadata,
    prepare_root,
    read_object,
)
from scripts.p3_seal_contract import private_path
from scripts.p3_split_contract import DocumentPlan
from scripts.p3_split_gold import write_new


def record(root: Path, previous: str, target: str, approved_sha: str) -> dict:
    root = prepare_root(root)
    old, new = (private_path(root, n) for n in (previous, target))
    if old == new or new.exists():
        raise ValueError("new_source_qualification_version_required")
    plan = DocumentPlan.model_validate(
        read_object(Path("metadata/document-split-v3.json").read_bytes())
    )
    source = read_object(Path("metadata/source-roster-snapshot-v2.json").read_bytes())
    metadata = frozen_metadata(root, old, plan, source)
    parts = validated_parts(metadata)
    if len(parts) != 1 or parts[0].document.source_sha256 != approved_sha:
        raise ValueError("approved_source_part_changed")
    receipt = {
        "schema_version": "p3-owner-source-part-qualification-v1",
        "reviewer_id": "project_owner",
        "owner_reply": "通过",
        "source_parts_sha256": canonical_sha256([p.model_dump(mode="json") for p in parts]),
        "historically_unseen_before_annotation": True,
        "project_use_permitted": True,
        "same_reviewed_family": True,
        "approved_source_sha256": approved_sha,
        "formal_acceptance": False,
        "isolation_approved": False,
    }
    shutil.copytree(old, new)
    os.chmod(new, 0o700)
    write_new(new / "source-part-qualification.json", receipt)
    result = check(root, target, plan, source)
    result["source_part_qualification_receipt_sha256"] = content_sha256(
        (new / "source-part-qualification.json").read_bytes()
    )
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--previous", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--approved-sha", required=True)
    a = p.parse_args()
    try:
        result = record(a.root, a.previous, a.target, a.approved_sha)
    except Exception as exc:  # noqa: BLE001 — 私有输入/驱动异常禁止回传。
        print(
            json.dumps(
                {
                    "status": "source_part_qualification_refused",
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
