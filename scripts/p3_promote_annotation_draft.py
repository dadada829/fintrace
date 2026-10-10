"""负责人将已回读的私有草案填入空白工作项；保留 pending，生成 VM 内复核册。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_annotation_source_parts import (
    assignment_documents,
    documents_preserved,
    validated_parts,
)
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import AccessManifest, GoldManifest, content_sha256
from scripts.p3_owner_annotation_workspace import (
    checked_review,
    content_valid,
    prepare_root,
    read_object,
)
from scripts.p3_seal_contract import private_path
from scripts.p3_seal_holdout import owner_file
from scripts.p3_split_gold import write_new


def review_book(gold: GoldManifest) -> str:
    lines = [
        "# 私有 AI 草案独立复核册",
        "",
        "状态：待独立复核；自动来源回读不代替语义/人工复核。",
        "原报告、问题、答案及逐项结论只留 VM；不要粘贴到工程聊天。",
        "",
    ]
    for case in gold.cases:
        lines += [
            "## " + case.gold_id,
            "",
            "待复核。题型：" + case.kind,
            "",
            case.query,
            "",
        ]
        for slot in case.answer_slots or []:
            lines += [
                f"数值：{slot.value}；单位：{slot.unit} × {slot.scale}；币种：{slot.currency}",
                "",
            ]
        for identity in case.financial_identities:
            lines += [
                "财务身份：" + json.dumps(identity.model_dump(mode="json"), ensure_ascii=False),
                "",
            ]
        for group in case.evidence_groups:
            lines += [f"必需证据组：{group.group_id} / {group.space}", ""]
            for source in group.alternatives:
                lines += [
                    "定位："
                    + json.dumps(source.locator.model_dump(mode="json"), ensure_ascii=False),
                    "来源摘要：" + source.source_sha256,
                    "",
                    source.quote,
                    "",
                ]
                if source.row_label is not None:
                    lines += [
                        "原行标签：" + source.row_label,
                        "原期间表头：" + str(source.period_header),
                        "",
                    ]
    for control in gold.negative_controls:
        lines += [
            "## " + control.control_id,
            "",
            "待语义及完整 corpus 前提复核：" + control.category,
            "",
            control.query,
            "",
            control.reason,
            "",
        ]
    lines += [
        "## 独立复核声明",
        "",
        "逐项实际复核后才登记 reviewed、复核者和当前内容的 canonical_sha256。",
        "负例原件种子证明与完整实库前提核验是不同层次；不能用前者代签后者。",
        "",
    ]
    return "\n".join(lines)


def promote(
    root: Path, workspace_name: str, run_name: str, *, extend: bool = False
) -> dict[str, Any]:
    root = prepare_root(root)
    workspace = private_path(root, workspace_name)
    run = private_path(root, run_name)
    receipt = run / "promotion.json"
    if receipt.exists():
        raise FileExistsError("promotion_version_already_exists")
    metadata = read_object(owner_file(root, workspace / "workspace.json"))
    validated_parts(metadata)
    aggregate = read_object(owner_file(root, run / "aggregate.json"))
    if (
        aggregate.get("status") != "automated_drafts_prepared"
        or aggregate.get("source_unit_mismatches") != 0
        or aggregate.get("independent_review_complete") is not False
        or aggregate.get("candidate_executed") is not False
    ):
        raise ValueError("draft_not_eligible_for_pending_promotion")
    raw_gold = owner_file(root, run / "gold.json")
    digest = content_sha256(raw_gold)
    access = AccessManifest.model_validate_json(owner_file(root, run / "gold.access.json"))
    if (
        digest != aggregate["private_draft_gold_sha256"]
        or access.artifact_sha256 != digest
        or access.visibility != "sealed_holdout"
        or access.prepared_by != "project_owner"
    ):
        raise ValueError("private_draft_hash_or_access_mismatch")
    gold = GoldManifest.model_validate_json(raw_gold)
    catalog = SourceCatalog.model_validate_json(owner_file(root, run / "sources.json"))
    if (
        gold.purpose != "pilot"
        or [d.model_dump(mode="json") for d in gold.documents] != metadata["documents"]
        or catalog.documents != gold.documents
    ):
        raise ValueError("draft_document_or_purpose_mismatch")
    if (
        len(gold.cases) != aggregate["positive_drafts"]
        or len(gold.negative_controls) != aggregate["negative_drafts"]
    ):
        raise ValueError("draft_count_mismatch")
    pending = {"status": "pending", "reviewer_id": None, "content_sha256": None}
    planned = {a["assignment_id"]: a for a in metadata["assignments"]}
    payloads = {c.gold_id: ("case", c.model_dump(mode="json")) for c in gold.cases}
    payloads.update(
        {c.control_id: ("control", c.model_dump(mode="json")) for c in gold.negative_controls}
    )
    sources_path = workspace / "sources.json"
    prior_sources = owner_file(root, sources_path) if sources_path.exists() else None
    if not payloads.keys() <= planned.keys() or (prior_sources is not None and not extend):
        raise ValueError("unknown_assignment_or_existing_source_catalog")
    if prior_sources is not None:
        prior_catalog = SourceCatalog.model_validate_json(prior_sources)
        new_units = {u.key: u for u in catalog.units}
        new_contexts = {c.cell_key: c for c in catalog.contexts}
        if (
            not documents_preserved(prior_catalog.documents, catalog.documents, metadata)
            or any(new_units.get(u.key) != u for u in prior_catalog.units)
            or any(new_contexts.get(c.cell_key) != c for c in prior_catalog.contexts)
        ):
            raise ValueError("existing_source_catalog_never_remove_or_modify")
    originals = {}
    untouched = {}
    replacements = {}
    for key, (carrier, value) in payloads.items():
        path = private_path(workspace, key + ".json")
        raw = owner_file(root, path)
        item = read_object(raw)
        source_documents = (
            assignment_documents(metadata, planned[key]["document_id"])
            if planned[key]["kind"]
            else None
        )
        content = content_valid(item, planned[key], source_documents=source_documents)
        if extend and content is not None:
            checked_review(item, content)
            if content.model_dump(mode="json") != value:
                raise ValueError("owner_work_already_exists_never_overwrite")
            untouched[key] = raw
            continue
        if (
            content is not None
            or item["review"] != pending
            or item["corpus_predicate_receipt_sha256"] is not None
        ):
            raise ValueError("owner_work_already_exists_never_overwrite")
        item[carrier] = value
        content_valid(item, planned[key], source_documents=source_documents)
        originals[key] = raw
        replacements[key] = item
    backup = private_path(run, "promotion-backup")
    staged = private_path(run, "promotion-staged")
    if backup.exists() or staged.exists():
        raise FileExistsError("promotion_transaction_already_exists")
    backup.mkdir(mode=0o700)
    staged.mkdir(mode=0o700)
    for key, raw in originals.items():
        path = backup / (key + ".json")
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(0o600)
        write_new(staged / (key + ".json"), replacements[key])
    if prior_sources is not None:
        with (backup / "sources.json").open("xb") as stream:
            stream.write(prior_sources)
        (backup / "sources.json").chmod(0o600)
    write_new(staged / "sources.json", catalog.model_dump(mode="json"))
    if (
        any(owner_file(root, workspace / (key + ".json")) != raw for key, raw in originals.items())
        or any(
            owner_file(root, workspace / (key + ".json")) != raw for key, raw in untouched.items()
        )
        or (owner_file(root, sources_path) if sources_path.exists() else None) != prior_sources
    ):
        raise ValueError("owner_work_changed_during_promotion")
    changed = []
    sources_created = False
    try:
        for key in replacements:
            os.replace(staged / (key + ".json"), workspace / (key + ".json"))
            changed.append(key)
        os.replace(staged / "sources.json", workspace / "sources.json")
        sources_created = True
    except OSError:
        for key in changed:
            rollback = staged / (key + ".rollback")
            with rollback.open("xb") as stream:
                stream.write(originals[key])
            rollback.chmod(0o600)
            os.replace(rollback, workspace / (key + ".json"))
        if sources_created:
            if prior_sources is None:
                sources_path.unlink()
            else:
                rollback = staged / "sources.rollback"
                with rollback.open("xb") as stream:
                    stream.write(prior_sources)
                rollback.chmod(0o600)
                os.replace(rollback, sources_path)
        raise
    book = run / "review.md"
    with book.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(review_book(gold))
    book.chmod(0o600)
    result = {
        "status": "pending_drafts_promoted",
        "positive_drafts": len(gold.cases),
        "negative_drafts": len(gold.negative_controls),
        "work_items_written": len(replacements),
        "existing_work_items_preserved": len(untouched),
        "existing_work_item_bytes_unchanged": all(
            owner_file(root, workspace / (key + ".json")) == raw for key, raw in untouched.items()
        ),
        "source_catalog_sha256": content_sha256(owner_file(root, workspace / "sources.json")),
        "private_gold_sha256": digest,
        "private_review_book_created": True,
        "independent_review_declarations_written": 0,
        "independent_review_complete": False,
        "live_corpus_predicates_verified": False,
        "private_content_returned": False,
        "candidate_executed": False,
        "formal_acceptance": False,
    }
    write_new(receipt, result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--workspace", default="annotation-workspace-v1")
    parser.add_argument("--run", required=True)
    parser.add_argument("--extend", action="store_true", help="仅追加空白项，原题和原来源必须保留")
    args = parser.parse_args()
    try:
        result = promote(args.root, args.workspace, args.run, extend=args.extend)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(
            json.dumps(
                {
                    "status": "pending_promotion_refused",
                    "error_type": type(exc).__name__,
                    "private_content_returned": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
