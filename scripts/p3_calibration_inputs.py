"""公开校准的真实批准输入与补充原件前提；不读取 Holdout。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import (
    GoldManifest,
    NegativeControl,
    canonical_sha256,
    content_sha256,
    normalize_quote,
)
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p3_public_source_corrections import apply_source_corrections

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "docs/evaluation/p3/public-calibration-negative-supplement-v1"
APPROVAL = ROOT / "docs/evaluation/p3/public-calibration-negative-supplement-reviewed-v1"
REQUEST_SHA = "d6592e7b41f401a31e2191dd977c87861d24b051c3d52966945d8f04e3ac7975"
APPROVAL_SHA = "05b1e94453ff55af889d7e3b3b3e84f5531c9391798c75ada11d18b007994b78"
ELIGIBILITY_PACKET = (
    ROOT / "docs/evaluation/p3/public-calibration-eligibility-negative-supplement-v1"
)
ELIGIBILITY_APPROVAL = (
    ROOT / "docs/evaluation/p3/public-calibration-eligibility-negative-supplement-reviewed-v1"
)
ELIGIBILITY_REQUEST_SHA = "c167efe9854732879f1bf88b93da7c096e36a35f34ae699aa4d066494cf3bd5c"
ELIGIBILITY_APPROVAL_SHA = "177e5c8aa425b7c336fb863446b1c33d6f1a5ed491d8371bdef0fe064b8ec7c2"
PROBABILISTIC_NEGATIVE_CATEGORIES = frozenset({"no_evidence", "missing_fact", "unknown_metric"})


def verify_positive_annotation(env: Any) -> dict[str, Any]:
    draft = ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1"
    approved = ROOT / "docs/evaluation/p3/public-train-dev-160-reviewed-v1"
    corrections = ROOT / "docs/review/2026-10-11-p3-adobe-source-corrections-evidence"
    owner_sha = "5a116e463734095e43d6958962b16d7fd4aa257cf9cee174f3cc773cd9b7e8ca"
    correction_sha = "3bf863d92a003bbe6a8125797f6181f5e99e9be4d17ffbfb1f05ba32d2fb450c"
    if (
        content_sha256((approved / "owner-approval.json").read_bytes()) != owner_sha
        or content_sha256((corrections / "review-receipt.json").read_bytes()) != correction_sha
    ):
        raise ValueError("calibration_positive_owner_approval_drift")
    receipt = json.loads((approved / "annotation-review-receipt.json").read_bytes())
    raw = (draft / "gold.json").read_bytes()
    if receipt["status"] != "reviewed" or content_sha256(raw) != receipt["gold_sha256"]:
        raise ValueError("calibration_positive_gold_not_reviewed")
    sources, _ = inventory()
    gold, _, correction = apply_source_corrections(
        GoldManifest.model_validate_json(raw),
        SourceCatalog.model_validate_json((draft / "sources.json").read_bytes()),
        raw,
        corrections,
        sources,
    )
    expected = {c.gold_id: c.model_dump(mode="json", exclude={"binding"}) for c in gold.cases}
    actual = {c.gold_id: c.model_dump(mode="json", exclude={"binding"}) for c in env.gold.cases}
    if actual != expected:
        raise ValueError("calibration_positive_requirements_or_sources_unapproved")
    return {
        "questions_verified": len(actual),
        "owner_receipt_sha256": owner_sha,
        "source_correction_receipt_sha256": correction_sha,
        "approved_source_corrections": correction["questions_changed"],
        "bound_gold_sha256": env.gold_sha,
        "runtime_sufficiency_used_as_label": False,
    }


def load_supplement(packet: Path = PACKET, approval: Path = APPROVAL) -> list[dict[str, Any]]:
    return _load_reviewed_packet(packet, approval, REQUEST_SHA, APPROVAL_SHA, 12)


def load_eligibility_supplement(
    packet: Path = ELIGIBILITY_PACKET, approval: Path = ELIGIBILITY_APPROVAL
) -> list[dict[str, Any]]:
    return _load_reviewed_packet(
        packet, approval, ELIGIBILITY_REQUEST_SHA, ELIGIBILITY_APPROVAL_SHA, 6
    )


def _load_reviewed_packet(
    packet: Path, approval: Path, request_sha: str, approval_sha: str, population: int
) -> list[dict[str, Any]]:
    request_raw = (packet / "review-request.json").read_bytes()
    approval_raw = (approval / "owner-approval.json").read_bytes()
    if content_sha256(request_raw) != request_sha or content_sha256(approval_raw) != approval_sha:
        raise ValueError("calibration_supplement_review_drift")
    request, receipt = json.loads(request_raw), json.loads(approval_raw)
    for name, digest in request["files"].items():
        if Path(name).name != name or content_sha256((packet / name).read_bytes()) != digest:
            raise ValueError("calibration_supplement_original_packet_drift")
    if (
        receipt["status"] != "reviewed"
        or receipt["reviewer_role"] != "owner"
        or receipt["actual_user_response"] != "通过"
        or receipt["authorization_source"] != "current_user_instruction"
        or receipt["review_request_sha256"] != request_sha
        or receipt["package_sha256"] != canonical_sha256(request["files"])
        or receipt["candidate_outputs_included"] is not False
        or receipt["calibration_thresholds_approved"] is not False
        or receipt["independent_review_complete"] != population
    ):
        raise ValueError("calibration_supplement_review_scope_invalid")
    rows = json.loads((packet / "controls-and-original-contexts.json").read_bytes())
    keys = {r["control"]["control_id"] for r in rows}
    if len(rows) != population or len(keys) != population or set(receipt["controls"]) != keys:
        raise ValueError("calibration_supplement_fixed_population_drift")
    for row in rows:
        control = NegativeControl.model_validate(row["control"])
        approved = receipt["controls"][control.control_id]
        if (
            approved["control_sha256"] != canonical_sha256(row["control"])
            or approved["source_sha256"] != row["source"]["source_sha256"]
            or approved["expected_sufficiency"] != "insufficient"
            or control.expected_sufficiency != "insufficient"
            or approved["split"] != control.split
            or control.split != row["source"]["split"]
            or row["source"]["exposure"] != "seen"
            or control.document_ids != [row["source"]["document_id"]]
        ):
            raise ValueError("calibration_supplement_control_or_source_drift")
    return rows


def verify_supplement_sources(
    env: Any, rows: list[dict[str, Any]], *, owner_receipt_sha256: str = APPROVAL_SHA
) -> dict[str, Any]:
    """逐条对照原件摘要和实库全部年份上下文；语义结论来自负责人收据。"""
    sources, _ = inventory()
    index = {s.document.document_id: s for s in sources}
    matched = []
    for row in rows:
        source = index[row["source"]["document_id"]]
        if source.document.model_dump(mode="json") != row["source"]:
            raise ValueError("calibration_supplement_registered_source_drift")
        verified_bytes(source)
        document = env.ctx.connection.execute(
            "SELECT doc_id::text FROM documents WHERE file_hash=%s",
            (source.document.source_sha256,),
        ).fetchone()
        if document is None or source.document.source_sha256 not in env.entities:
            raise ValueError("calibration_supplement_live_source_missing")
        blocks = env.ctx.connection.execute(
            "SELECT order_index,text,source_anchor,page_no FROM blocks WHERE doc_id=%s "
            "AND text ~ '(^|[^0-9])2028([^0-9]|$)' ORDER BY order_index",
            (document["doc_id"],),
        ).fetchall()
        cells = env.ctx.connection.execute(
            "SELECT t.ordinal,c.row_idx,c.col_idx,c.raw_text FROM table_cells c "
            "JOIN tables t USING(table_id) WHERE t.doc_id=%s "
            "AND c.raw_text ~ '(^|[^0-9])2028([^0-9]|$)' ORDER BY t.ordinal,c.row_idx,c.col_idx",
            (document["doc_id"],),
        ).fetchall()
        actual = {("block", r["order_index"]): normalize_quote(r["text"]) for r in blocks}
        actual.update(
            {
                ("table_cell", r["ordinal"], r["row_idx"], r["col_idx"]): normalize_quote(
                    r["raw_text"]
                )
                for r in cells
            }
        )
        expected = {}
        for mention in row["original_contexts"]["mentions"]:
            key = (
                ("block", mention["order_index"])
                if mention["kind"] == "block"
                else ("table_cell", mention["table_ordinal"], mention["row"], mention["col"])
            )
            expected[key] = normalize_quote(mention["text"])
        if actual != expected:
            raise ValueError("calibration_supplement_original_context_replay_mismatch")
        matched.append(
            {
                "control_id": row["control"]["control_id"],
                "doc_id": document["doc_id"],
                "contexts": len(actual),
            }
        )
    return {
        "controls_verified": len(matched),
        "original_contexts_verified": sum(r["contexts"] for r in matched),
        "records": matched,
        "owner_receipt_sha256": owner_receipt_sha256,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }


def supplement_request(env: Any, row: dict[str, Any]) -> RetrieveRequest:
    control = row["control"]
    source = row["source"]
    if source["exposure"] != "seen" or source["split"] not in {"train", "dev"}:
        raise ValueError("calibration_supplement_public_scope_invalid")
    document = env.ctx.connection.execute(
        "SELECT doc_id::text FROM documents WHERE file_hash=%s", (source["source_sha256"],)
    ).fetchone()
    if document is None:
        raise ValueError("calibration_supplement_live_source_missing")
    return RetrieveRequest(
        query=control["query"],
        allowed_doc_ids=[UUID(document["doc_id"])],
        entity_id=UUID(str(env.entities[source["source_sha256"]])),
        manifest=RetrieveManifest(
            parser_version=env.recipe["parser_version"], evaluation_schema_frozen=False
        ),
    )
