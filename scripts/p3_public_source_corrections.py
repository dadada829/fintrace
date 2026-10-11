"""经负责人复核的公开原文来源更正；保留旧批准包及全部题目/数值分母。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.rag.original_html import read_html_regions
from scripts.p3_evidence_match import SourceCatalog, SourceUnit
from scripts.p3_gold_contract import GoldManifest, Source, canonical_sha256, content_sha256
from scripts.p3_public_corpus import PublicSource, verified_bytes


def apply_source_corrections(
    gold: GoldManifest,
    catalog: SourceCatalog,
    base_raw: bytes,
    directory: Path,
    sources: list[PublicSource],
) -> tuple[GoldManifest, SourceCatalog, dict[str, Any]]:
    request = json.loads((directory / "review-request.json").read_bytes())
    receipt = json.loads((directory / "review-receipt.json").read_bytes())
    if (
        request["schema_version"] != "p3-source-corrections-review-request-v1"
        or canonical_sha256(request["files"]) != request["packet_sha256"]
        or set(request["files"]) != {"corrections.json", "review.md"}
        or any(
            content_sha256((directory / name).read_bytes()) != digest
            for name, digest in request["files"].items()
        )
    ):
        raise ValueError("source_corrections_review_packet_drift")
    if (
        receipt.get("schema_version") != "p3-source-corrections-review-receipt-v1"
        or receipt.get("status") != "reviewed"
        or receipt.get("reviewer_role") != "owner"
        or receipt.get("packet_sha256") != request["packet_sha256"]
        or receipt.get("question_ids") != request["question_ids"]
        or receipt.get("actual_owner_response") not in {"通过", "三题来源更正复核通过"}
    ):
        raise ValueError("source_corrections_independent_review_missing")
    packet = json.loads((directory / "corrections.json").read_bytes())
    if (
        packet["schema_version"] != "p3-public-source-corrections-v1"
        or packet["base_gold_sha256"] != content_sha256(base_raw)
        or [r["gold_id"] for r in packet["corrections"]] != request["question_ids"]
        or len(set(request["question_ids"])) != len(request["question_ids"])
    ):
        raise ValueError("source_corrections_base_or_question_drift")
    index = {case.gold_id: case for case in gold.cases}
    originals = {source.document.document_id: source for source in sources}
    replacements = {}
    units = {unit.key: unit for unit in catalog.units}
    for correction in packet["corrections"]:
        case = index[correction["gold_id"]]
        if case.split not in {"train", "dev"} or case.query != correction["query"]:
            raise ValueError("source_corrections_public_question_changed")
        group = next(g for g in case.evidence_groups if g.group_id == correction["group_id"])
        old, new = (
            Source.model_validate(correction["old_source"]),
            Source.model_validate(correction["new_source"]),
        )
        if group.space != "narrative" or group.alternatives != [old]:
            raise ValueError("source_corrections_original_group_changed")
        if (
            new.document_id != old.document_id
            or new.source_sha256 != old.source_sha256
            or new.document_id not in case.allowed_document_ids
            or new.locator.kind != "html_anchor"
            or new.row_label is not None
            or new.period_header is not None
        ):
            raise ValueError("source_corrections_scope_or_source_changed")
        source = originals[new.document_id]
        if source.document.source_sha256 != new.source_sha256:
            raise ValueError("source_corrections_original_digest_mismatch")
        regions = read_html_regions(verified_bytes(source), source_sha256=new.source_sha256)
        matched = [r for r in regions if r.source_anchor == new.locator.source_anchor]
        if len(matched) != 1 or matched[0].quote != new.quote:
            raise ValueError("source_corrections_original_quote_or_anchor_mismatch")
        groups = [
            {**g.model_dump(mode="json"), "alternatives": [new.model_dump(mode="json")]}
            if g.group_id == group.group_id
            else g.model_dump(mode="json")
            for g in case.evidence_groups
        ]
        replacements[case.gold_id] = {**case.model_dump(mode="json"), "evidence_groups": groups}
        unit = SourceUnit(
            document_id=new.document_id,
            source_sha256=new.source_sha256,
            locator=new.locator,
            quote=new.quote,
            quote_sha256=new.quote_sha256,
            is_header=False,
            row_span=1,
            col_span=1,
        )
        units[unit.key] = unit
    corrected_gold = GoldManifest.model_validate(
        {
            **gold.model_dump(mode="json"),
            "cases": [replacements.get(c.gold_id, c.model_dump(mode="json")) for c in gold.cases],
        }
    )
    corrected_catalog = SourceCatalog.model_validate(
        {
            **catalog.model_dump(mode="json"),
            "units": [u.model_dump(mode="json") for u in units.values()],
        }
    )
    return (
        corrected_gold,
        corrected_catalog,
        {
            "base_approved_gold_sha256": content_sha256(base_raw),
            "packet_sha256": request["packet_sha256"],
            "review_receipt_sha256": content_sha256(
                (directory / "review-receipt.json").read_bytes()
            ),
            "question_ids": request["question_ids"],
            "questions_changed": len(replacements),
            "new_original_units": len(corrected_catalog.units) - len(catalog.units),
            "query_or_numeric_truth_changed": False,
            "source_kind": "verified_original_html_blocks",
        },
    )
