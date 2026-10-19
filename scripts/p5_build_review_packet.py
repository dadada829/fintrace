"""为已消费的公开开发材料建立可定位、未签署的 gold/同业复核包。"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.diligence.contracts import SnapshotArtifact
from app.diligence.datasets import DatasetManifest
from app.rules.catalog import rule_catalog
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes, write_new

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
TARGETS = ("aapl-2025", "msft-2025", "amzn-2025")
PEERS = {"aapl-2025": (), "msft-2025": ("adbe-2024", "orcl-2024"), "amzn-2025": ("wmt-2025",)}
SOURCES = (*TARGETS, "adbe-2024", "orcl-2024", "wmt-2025")
PATTERNS = {
    "R11": r"in our opinion|present fairly|adverse opinion|substantial doubt|disclaimer of opinion",
    "R12": (
        r"change.{0,30}accounting|recently adopted|accounting pronouncement|adoption of|useful li"
    ),
}


def source_blocks(copy_dir: Path, code: str) -> list[dict]:
    copied = json.loads((copy_dir / "copy.json").read_bytes())
    binding = json.loads((copy_dir / "reader-binding.json").read_bytes())
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("Credential file outside registered public reader copies")
    dsn = dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"]
    url = make_url(dsn).set(drivername="postgresql")
    with psycopg.connect(
        url.render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=10000",
    ) as conn:
        identity = conn.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"db": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("Public reader identity differs")
        rows = conn.execute(
            "SELECT block_id,order_index,text,source_anchor FROM blocks "
            "WHERE doc_id=%s AND text ~* %s ORDER BY order_index LIMIT 200",
            (copied["doc_id"], PATTERNS[code]),
        ).fetchall()
    if code == "R12":
        strong = re.compile(
            r"(changed|increased|extended|change in accounting estimate).{0,160}"
            r"(useful li|estimated li)|(useful li|estimated li).{0,160}"
            r"(changed|increased|extended)",
            re.I,
        )
        rows.sort(key=lambda row: (not bool(strong.search(row["text"])), row["order_index"]))
    result = []
    for row in rows[:6]:
        match = re.search(PATTERNS[code], row["text"], re.I)
        if match is None:
            continue
        start = max(0, match.start() - 120)
        quote = row["text"][start : start + 600]
        result.append(
            {
                "block_id": str(row["block_id"]),
                "order_index": row["order_index"],
                "source_anchor": row["source_anchor"],
                "start": start,
                "end": start + len(quote),
                "quote": quote,
                "quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
                "block_sha256": hashlib.sha256(row["text"].encode()).hexdigest(),
                "status": "candidate_only_not_a_qualified_receipt",
            }
        )
    return result


def build(output: Path) -> dict:
    sources, _ = inventory()
    public = {s.document.document_id: s for s in sources}
    snapshots, reports, documents, narrative = {}, {}, [], {}
    for key in SOURCES:
        artifact_dir = (
            ROOT / "docs/review/2026-10-18-p5-completion/accepted/offline"
            if key == "aapl-2025"
            else BASE / "offline" / ("wmt-2025-net-sales" if key == "wmt-2025" else key)
        )
        if key == "aapl-2025":
            snapshot = SnapshotArtifact.model_validate_json(
                (ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json").read_bytes()
            )
            copy_dir = ROOT / "docs/review/2026-10-17-p4-reader-wiring/copy"
        else:
            snapshot = SnapshotArtifact.model_validate_json(
                (artifact_dir / "snapshot.json").read_bytes()
            )
            copy_dir = BASE / "sources" / key
        snapshots[key] = snapshot
        reports[key] = json.loads((artifact_dir / "report.json").read_bytes())
        doc = snapshot.snapshot.analysis.documents[0]
        source = public[key].document
        if doc.file_sha256 != source.source_sha256:
            raise ValueError("Public source and snapshot differ")
        documents.append(
            {
                "doc_id": str(doc.doc_id),
                "file_sha256": doc.file_sha256,
                "family": source.family_id,
                "split": "dev",
                "content_exposed": True,
                "roles": ["target", "annotation"] if key in TARGETS else ["peer", "annotation"],
                "public_source_url": source.source_url,
                "license_basis": "SEC public filing retained locally for research/review; "
                "separate redistribution permission is not asserted.",
                "dependency_keys": [
                    source.family_id,
                    f"entity:{source.entity_key}:development-consumed",
                ],
            }
        )
        narrative[key] = {code: source_blocks(copy_dir, code) for code in PATTERNS}
    dataset = DatasetManifest.model_validate({"documents": documents})
    definitions = {r.code: r for r in rule_catalog()}
    cases, blind = [], []
    for key in SOURCES:
        snapshot = snapshots[key].snapshot
        doc = snapshot.analysis.documents[0]
        for evaluation in reports[key]["rules"]:
            code, period = evaluation["code"], evaluation["period"]
            accepted_metrics = {m for r in definitions[code].inputs for m in r.metric_codes}
            facts = [
                f.model_dump(mode="json")
                for f in snapshot.facts
                if f.metric_code in accepted_metrics
            ]
            if code == "R04":
                facts += [
                    f.model_dump(mode="json")
                    for f in snapshot.facts
                    if f.metric_code in {"net_sales", "total_revenue", "total_operating_revenue"}
                    and f.metric_code not in accepted_metrics
                ]
            case_id = f"dev:{key}:{code}:{period['kind']}:{period['end']}"
            proposed = {"clear": False, "triggered": True}.get(evaluation["outcome"])
            proposal_basis = (
                "Existing deterministic calculation only; independent source review pending."
            )
            text_candidates = narrative[key].get(code, [])
            if code == "R12" and (key, period["end"]) in {
                ("amzn-2025", "2025-12-31"),
                ("orcl-2024", "2023-05-31"),
            }:
                required = (
                    "5ab6ab97-d5ba-4848-9cd1-6765a8c33f3d"
                    if key == "amzn-2025"
                    else "f474a390-fd65-476b-bdcd-08254c01e0c9"
                )
                if not any(c["block_id"] == required for c in text_candidates):
                    raise ValueError("Specific estimate-change source was not retained")
                proposed = True
                proposal_basis = (
                    "Disclosed server useful-life change with quantified expense impact; "
                    "period applicability and materiality require independent review."
                )
            if code == "R11" and period["end"] == max(
                p.end.isoformat() for p in snapshot.analysis.periods if p.kind == "duration"
            ):
                for candidate in text_candidates:
                    quote = candidate["quote"].lower()
                    if (
                        "in our opinion" in quote
                        and "present fairly" in quote
                        and "financial" in quote
                        and "except for" not in quote
                        and "internal control" not in quote
                    ):
                        proposed = False
                        proposal_basis = (
                            "Financial-statement opinion wording located; "
                            "full audit scope and period remain subject to independent review."
                        )
                        break
            item = {
                "case_id": case_id,
                "source_id": key,
                "rule_code": code,
                "split": "dev",
                "doc_id": str(doc.doc_id),
                "source_sha256": doc.file_sha256,
                "source_url": public[key].document.source_url,
                "period": period,
                "question": definitions[code].title,
                "facts": facts,
                "narrative_candidates": text_candidates,
                "peer_candidates": list(PEERS.get(key, ())) if code == "R10" else [],
                "annotation_actor": "codex-candidate-preparation",
                "proposed_triggered": proposed,
                "proposal_basis": proposal_basis,
                "proposal_is_gold": False,
                "review_actor": None,
                "review_label": None,
                "review_reason": None,
                "reviewed_at": None,
                "review_receipt_sha256": None,
                "status": "unreviewed_development_candidate",
            }
            cases.append(item)
            blind.append(
                {
                    k: v
                    for k, v in item.items()
                    if k not in {"proposed_triggered", "annotation_actor", "proposal_basis"}
                }
            )
    gaps = []
    for code in definitions:
        rows = [c for c in cases if c["rule_code"] == code]
        gaps.append(
            {
                "rule_code": code,
                "candidate_cases": len(rows),
                "positive_proposals": sum(c["proposed_triggered"] is True for c in rows),
                "negative_proposals": sum(c["proposed_triggered"] is False for c in rows),
                "unlabeled": sum(c["proposed_triggered"] is None for c in rows),
                "reviewed_positive_gold": 0,
                "reviewed_negative_gold": 0,
                "required_positive_gold": 5,
                "required_negative_gold": 5,
                "status": "blocked_pending_independent_review_and_real_positive_sources",
            }
        )
    comparability = []
    for target, candidates in PEERS.items():
        target_periods = {
            p.sha256 for p in snapshots[target].snapshot.analysis.periods if p.kind == "duration"
        }
        for key in candidates:
            peer_periods = {
                p.sha256 for p in snapshots[key].snapshot.analysis.periods if p.kind == "duration"
            }
            comparability.append(
                {
                    "target": target,
                    "peer_candidate": key,
                    "public_source_bytes_verified": True,
                    "same_exact_annual_periods": len(target_periods & peer_periods),
                    "business_admitted": False,
                    "blockers": [
                        "independent_profile_review_missing",
                        "comparison_policy_unconfigured",
                    ]
                    + (
                        ["exact_fiscal_periods_do_not_match"]
                        if not target_periods & peer_periods
                        else []
                    ),
                }
            )
    csv_buffer = io.StringIO(newline="")
    columns = [
        "case_id",
        "source_id",
        "rule_code",
        "review_label",
        "review_reason",
        "review_actor",
        "reviewed_at",
        "source_url",
    ]
    writer = csv.DictWriter(csv_buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(cases)
    payloads = {
        "dataset.json": json_bytes(dataset.model_dump(mode="json")),
        "candidates.jsonl": b"".join(
            json.dumps(c, ensure_ascii=False).encode() + b"\n" for c in cases
        ),
        "reviewer-blind.jsonl": b"".join(
            json.dumps(c, ensure_ascii=False).encode() + b"\n" for c in blind
        ),
        "review.csv": csv_buffer.getvalue().encode("utf-8-sig"),
        "label-gaps.json": json_bytes(gaps),
        "peer-comparability.json": json_bytes(comparability),
        "narrative-candidates.json": json_bytes(narrative),
    }
    summary = {
        "schema_version": "p5-development-review-packet-v1",
        "target_documents": len(TARGETS),
        "peer_source_candidates": len(SOURCES) - len(TARGETS),
        "candidate_cases": len(cases),
        "independently_reviewed_gold": 0,
        "admitted_business_peers": 0,
        "thresholds_calibrated": False,
        "private_holdout_read": False,
        "model_send_attempts": 0,
        "formal_holdout_documents": 0,
        "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in payloads.items()},
    }
    for name, raw in payloads.items():
        write_new(output / name, raw)
    write_new(output / "manifest.json", json_bytes(summary))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.output)
    print(json.dumps({k: v for k, v in result.items() if k != "files"}))


if __name__ == "__main__":
    main()
