"""Freeze the actual gate denominator, failures and acquired identities without changing data."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import EnvSettings
from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import DATABASE, OUT, PRIVATE, save
from scripts.adr0072_handoff_probe import CASE


def read(path):
    return json.loads(path.read_bytes())


async def main() -> None:
    roster = read(OUT / "candidate-roster-v1.json")
    if roster["candidate"] != candidate():
        raise ValueError("Candidate changed; cannot close measurements under another version")
    samples = [*roster["samples"], {"code": "600438", "role": "additional independent"}]
    results = []
    for sample in samples:
        attempts = []
        for path in sorted((PRIVATE / sample["code"]).glob("result-*.json")):
            value = read(path)
            attempts.append(
                {
                    "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                    **{
                        key: value.get(key)
                        for key in (
                            "acquisition_id",
                            "run_id",
                            "stage",
                            "reason",
                            "run_status",
                            "access_granted",
                            "page_count",
                            "counts",
                            "model_requests",
                            "new_http_requests",
                            "source_usage_after",
                            "directory_usage",
                            "create_replay_same_acquisition",
                        )
                    },
                    "binding": value.get("binding"),
                    "steps": value.get("steps"),
                    "creator_doc_ids": value.get("creator_doc_ids"),
                    "other_doc_ids": value.get("other_doc_ids"),
                }
            )
        results.append({"registration": sample, "attempts": attempts})
    engineering = []
    for name in (
        "gate-label-final-v1.xml",
        "gate-acquisition-matrix-v2.xml",
        "gate-worker-startup-v1.xml",
    ):
        path = ROOT / "backend/var/acquisition-20261108" / name
        suite = ElementTree.parse(path).getroot().find("testsuite")  # noqa: S314 - local pytest output
        engineering.append({"path": str(path.relative_to(ROOT)).replace("\\", "/"), **suite.attrib})
    p5 = read(OUT / CASE / "p5-result-v1.json")
    handoff = read(OUT / CASE / "handoff-result-v1.json")
    citations = read(OUT / CASE / "citation-permission-audit-v1.json")
    missing = read(PRIVATE / "002648/not-ready-consumer-v1.json")
    insufficient = read(PRIVATE / CASE / "insufficient-consumer-v1.json")
    gap_results = []
    for name, value in (
        ("facts_not_requested", missing),
        ("retrieval_insufficient", insufficient),
    ):
        data = value["answer"]["body"]["data"]
        if data["sufficiency"] == "sufficient" or data["citations"] or not data["gaps"]:
            raise ValueError("Incomplete case unexpectedly produced a sufficient answer")
        gap_results.append(
            {
                "case": name,
                "processing": value["processing"],
                "answer": value["answer"],
                "model_requests": value["model_requests"],
            }
        )
    boundaries = []
    for code in ("603598-original", "603598-revision"):
        values = [read(p) for p in (PRIVATE / code).glob("result-*.json")]
        parsed = [v for v in values if v.get("binding")]
        if len(parsed) != 1:
            raise ValueError("Boundary measurement is still incomplete")
        value = parsed[0]
        boundaries.append(
            {
                "case": code,
                "stage": value["stage"],
                "reason": value["reason"],
                "binding": value["binding"],
                "counts": value["counts"],
                "access_granted": value["access_granted"],
            }
        )
    engine = create_async_engine(make_url(EnvSettings().database_url).set(database=DATABASE))
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            diagnostics = []
            for value in boundaries:
                rows = (
                    (
                        await conn.execute(
                            text(
                                "SELECT page_no,block_type,text FROM blocks WHERE doc_id=:doc "
                                "AND page_no<=12 ORDER BY order_index"
                            ),
                            {"doc": value["binding"]["doc_id"]},
                        )
                    )
                    .mappings()
                    .all()
                )
                diagnostics.append({"case": value["case"], "blocks": [dict(r) for r in rows]})
        save(OUT / "revision-identity-diagnostic-v1.json", diagnostics)
    finally:
        await engine.dispose()
    result = {
        "candidate": roster["candidate"],
        "samples": results,
        "engineering": engineering,
        "g1_closed": False,
        "g1_open": [
            (
                "603993 official directory rejected by legacy orgId pref"
                "ix constraint; original failure retained"
            ),
            "603598 original and revision content identity rejected; positive boundary failed",
            "real same-byte different-announcement boundary not yet obtained",
            "A01-A14 full applicable real boundary matrix not yet complete",
        ],
        "revision_boundaries": boundaries,
        "g2_closed": True,
        "g2_scope": (
            "isolated deterministic consumption, degraded report; no"
            "t six-rule quality or production"
        ),
        "qa_comparison": read(PRIVATE / "000725/consumer-v1.json")["comparison"],
        "p5": p5,
        "g2_gap_cases": gap_results,
        "readonly_handoff_closed_for_batch": True,
        "readonly_batch": "adr0072-readonly-20261117",
        "handoff": handoff,
        "citation_audit": citations,
        "adr0074_m1_m2_acceptance_claimed": False,
        "production_enabled": False,
    }
    save(OUT / "gate-result-v1.json", result)
    print(
        json.dumps(
            {
                "g1_closed": False,
                "g2_closed": True,
                "readonly_handoff_closed_for_batch": True,
            }
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
