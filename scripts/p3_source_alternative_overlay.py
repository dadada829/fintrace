"""负责人批准的来源增补叠加版本；旧 Gold、目录、样本与原生分值只读。"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.rag.original_html import read_html_regions
from scripts.p3_corpus_guard import file_sha
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    SourceUnit,
    covers,
)
from scripts.p3_gold_contract import Case, Source, canonical_sha256, content_sha256, normalize_quote
from scripts.p3_public_binding import unique_subquote
from scripts.p3_source_dispute_audit import train_case
from scripts.p3_split_gold import write_new
from scripts.p3_support_semantic_audit import frozen_run, original_train_row


def approved_packet(directory: Path) -> tuple[dict, dict]:
    request = json.loads((directory / "review-request.json").read_bytes())
    receipt_path = directory / "review-receipt.json"
    if not receipt_path.is_file():
        raise ValueError("source_alternative_owner_approval_missing")
    receipt = json.loads(receipt_path.read_bytes())
    expected = {
        "alternatives.json",
        "original-paragraphs.json",
        "original.zip",
        "review.md",
        "window-audit.json",
    }
    if (
        request["schema_version"] != "p3-source-alternative-review-request-v1"
        or set(request["files"]) != expected
        or canonical_sha256(request["files"]) != request["packet_sha256"]
    ):
        raise ValueError("source_alternative_review_request_changed")
    if any(file_sha(directory / name) != digest for name, digest in request["files"].items()):
        raise ValueError("source_alternative_review_packet_changed")
    if (
        receipt.get("schema_version") != "p3-source-alternative-review-receipt-v1"
        or receipt.get("status") != "reviewed"
        or receipt.get("reviewer_role") != "owner"
        or receipt.get("packet_sha256") != request["packet_sha256"]
        or receipt.get("question_ids") != request["question_ids"]
        or receipt.get("actual_owner_response") not in {"通过", "2题来源增补通过"}
        or receipt.get("approved_scope")
        != "keep_existing_alternative_add_disclosure_anchor_191_and_source_unit_for_two_train_cases"
    ):
        raise ValueError("source_alternative_owner_approval_mismatch")
    packet = json.loads((directory / "alternatives.json").read_bytes())
    if [p["gold_id"] for p in packet["proposals"]] != request["question_ids"]:
        raise ValueError("source_alternative_approved_questions_changed")
    return packet, receipt


def apply_to_cases(
    cases: dict[str, Case], catalog: SourceCatalog, packet: dict
) -> tuple[dict[str, Case], SourceCatalog]:
    """只追加来源，整道问题、数值槽、原有来源和其他组均保留。"""
    if set(cases) != {p["gold_id"] for p in packet["proposals"]} or any(
        c.split != "train" for c in cases.values()
    ):
        raise ValueError("source_alternative_non_train_or_unapproved_case")
    unit = SourceUnit.model_validate(packet["proposed_source_unit"])
    if any(u.document_id == unit.document_id and u.locator == unit.locator for u in catalog.units):
        raise ValueError("source_alternative_duplicate_source_unit")
    document = next((d for d in catalog.documents if d.document_id == unit.document_id), None)
    if (
        document is None
        or document.source_sha256 != unit.source_sha256
        or document.split != "train"
    ):
        raise ValueError("source_alternative_source_document_mismatch")
    overlaid = {}
    for proposal in packet["proposals"]:
        case = cases[proposal["gold_id"]]
        if proposal["split"] != "train" or case.query != proposal["query"]:
            raise ValueError("source_alternative_question_changed")
        group = next((g for g in case.evidence_groups if g.group_id == proposal["group_id"]), None)
        if (
            group is None
            or group.space != "narrative"
            or [s.model_dump(mode="json") for s in group.alternatives]
            != proposal["existing_alternatives"]
        ):
            raise ValueError("source_alternative_existing_group_changed")
        addition = Source.model_validate(proposal["proposed_addition"])
        if (
            addition.document_id not in case.allowed_document_ids
            or (
                addition.document_id,
                addition.source_sha256,
                addition.locator,
                addition.quote,
                addition.quote_sha256,
            )
            != (unit.document_id, unit.source_sha256, unit.locator, unit.quote, unit.quote_sha256)
            or addition.locator.kind != "html_anchor"
            or addition.row_label is not None
            or addition.period_header is not None
        ):
            raise ValueError("source_alternative_addition_not_original_unit")
        new_group = group.model_copy(update={"alternatives": [*group.alternatives, addition]})
        overlaid[case.gold_id] = case.model_copy(
            update={
                "evidence_groups": [
                    new_group if g.group_id == group.group_id else g for g in case.evidence_groups
                ]
            }
        )
    return overlaid, SourceCatalog.model_validate(
        {**catalog.model_dump(), "units": [*catalog.units, unit]}
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--train-run", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    packet, receipt = approved_packet(args.packet)
    manifest = frozen_run(args.train_run, "support-verification-train-v3")
    gold_raw = (args.binding / "gold.json").read_bytes()
    source_raw = (args.binding / "sources.json").read_bytes()
    if (
        content_sha256(gold_raw) != packet["base_gold_sha256"]
        or content_sha256(source_raw) != packet["base_source_catalog_sha256"]
    ):
        raise ValueError("source_alternative_base_version_changed")
    access = json.loads((args.binding / "gold.access.json").read_bytes())
    if (
        access["visibility"] != "public_train_dev"
        or access["artifact_sha256"] != packet["base_gold_sha256"]
    ):
        raise ValueError("source_alternative_non_public_base_forbidden")
    ids = set(receipt["question_ids"])
    cases = {key: train_case(gold_raw, key, ids) for key in receipt["question_ids"]}
    catalog = SourceCatalog.model_validate_json(source_raw)
    with zipfile.ZipFile(args.packet / "original.zip") as archive:
        if archive.namelist() != ["aapl-2025-original.htm"]:
            raise ValueError("source_alternative_original_archive_changed")
        raw_original = archive.read(archive.namelist()[0])
    unit = SourceUnit.model_validate(packet["proposed_source_unit"])
    regions = read_html_regions(raw_original, source_sha256=unit.source_sha256)
    originals = [r for r in regions if r.source_anchor == unit.locator.source_anchor]
    if len(originals) != 1 or originals[0].quote != unit.quote:
        raise ValueError("source_alternative_original_quote_changed")
    overlaid, new_catalog = apply_to_cases(cases, catalog, packet)
    plans = json.loads((args.train_run / "plan.json").read_bytes())["cases"]
    audit = json.loads((args.packet / "window-audit.json").read_bytes())
    derived = []
    for window in audit["windows"]:
        plan = next(
            p for p in plans if (p["query_id"], p["path"]) == (window["query_id"], window["path"])
        )
        original = original_train_row(plan, args.baseline)
        if (
            window["sample_sha256"] != plan["sample_sha256"]
            or window["frozen_support_label"] != original["support_label"]
            or window["frozen_matched_groups"] != original["full_source_score"]["matched_groups"]
        ):
            raise ValueError("source_alternative_frozen_baseline_changed")
        # 重新执行新增组严格匹配；其余未变组复用冻结来源证明。
        disclosure_proved = False
        case = overlaid[plan["query_id"]]
        group = next(g for g in case.evidence_groups if g.group_id == "disclosure")
        for match in window["proposed_source_matches"]:
            actual = plan["bundle"]["items"][match["item_index"]]["source_fragments"][
                match["fragment_index"]
            ]
            if actual != match["fragment"]:
                raise ValueError("source_alternative_delivered_fragment_changed")
            quote = normalize_quote(actual["quote"])
            part = unique_subquote(actual["quote"], unit.quote)
            if (
                actual["document_hash"] != unit.source_sha256
                or actual["quote_normalized"] != quote
                or actual["quote_hash"] != content_sha256(quote.encode())
                or not any(
                    loc["source_anchor"] == unit.locator.source_anchor for loc in actual["locators"]
                )
                or part is None
            ):
                raise ValueError("source_alternative_original_fragment_invalid")
            item = plan["bundle"]["items"][match["item_index"]]
            candidate = MatchCandidate(
                candidate_id=item["evidence_id"],
                catalog_sha256=new_catalog.fingerprint,
                parser_version=new_catalog.parser_version,
                locator_version="locator-v1",
                normalization_version="quote-norm-v1",
                space="narrative",
                table_kind=None,
                references=[SourceReference(unit_key=unit.key, quote=part)],
                fact=None,
                calculation=None,
            )
            disclosure_proved |= covers(candidate, group, case=case, catalog=new_catalog).hit
        matched = set(window["frozen_matched_groups"])
        if disclosure_proved:
            matched.add("disclosure")
        label = int(matched == {g.group_id for g in case.evidence_groups})
        derived.append(
            {
                "query_id": plan["query_id"],
                "path": plan["path"],
                "split": "train",
                "sample_file": plan["sample_file"],
                "sample_sha256": plan["sample_sha256"],
                "base_support_label": plan["support_label"],
                "reviewed_support_label": label,
                "native_score": plan["score"],
                "native_item_scores": copy.deepcopy(plan["native_item_scores"]),
                "inherited_matched_groups": window["frozen_matched_groups"],
                "new_disclosure_source_unit": unit.key,
            }
        )
    if len(derived) != 8 or len({(r["query_id"], r["path"]) for r in derived}) != 8:
        raise ValueError("source_alternative_window_denominator_changed")
    args.output.mkdir(parents=True, exist_ok=False)
    write_new(
        args.output / "train-cases.json",
        {"cases": [overlaid[key].model_dump(mode="json") for key in receipt["question_ids"]]},
    )
    write_new(args.output / "source-catalog.json", new_catalog.model_dump(mode="json"))
    write_new(
        args.output / "reviewed-train-labels.json",
        {
            "rows": derived,
            "prior_sample_files_changed": False,
            "production_labels_registered": False,
            "thresholds_fitted": 0,
            "formal_acceptance": False,
        },
    )
    write_new(
        args.output / "overlay.json",
        {
            "schema_version": "p3-approved-source-alternative-overlay-v1",
            "base_gold_sha256": packet["base_gold_sha256"],
            "base_source_catalog_sha256": packet["base_source_catalog_sha256"],
            "review_packet_sha256": receipt["packet_sha256"],
            "review_receipt_sha256": file_sha(args.packet / "review-receipt.json"),
            "question_ids": receipt["question_ids"],
            "new_catalog_fingerprint": new_catalog.fingerprint,
            "cases_changed": len(overlaid),
            "source_units_added": 1,
            "original_alternatives_retained": True,
            "registered_windows": len(derived),
            "labels_changed": sum(
                r["base_support_label"] != r["reviewed_support_label"] for r in derived
            ),
            "new_model_calls": 0,
            "new_database_connections": 0,
            "dev_label_rows_parsed": 0,
            "production_behavior_changed": False,
            "base_files_changed": False,
            "formal_acceptance": False,
        },
    )
    if (
        file_sha(args.binding / "gold.json") != packet["base_gold_sha256"]
        or file_sha(args.binding / "sources.json") != packet["base_source_catalog_sha256"]
    ):
        raise ValueError("source_alternative_base_files_modified")
    approved_packet(args.packet)
    if any(file_sha(args.train_run / name) != digest for name, digest in manifest.items()):
        raise ValueError("source_alternative_frozen_train_run_changed")
    write_new(
        args.output / "files.sha256.json",
        {p.name: file_sha(p) for p in args.output.iterdir() if p.is_file()},
    )
    print(
        json.dumps(
            {
                "cases_changed": len(overlaid),
                "registered_windows": len(derived),
                "labels_changed": sum(
                    r["base_support_label"] != r["reviewed_support_label"] for r in derived
                ),
                "model_calls": 0,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
