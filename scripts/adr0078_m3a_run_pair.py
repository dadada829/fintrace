"""Collect one arm of the frozen M3a first round through the authenticated HTTP route."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
import time
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> dict:
    return json.loads(path.read_bytes())


def save(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted((root / "app").rglob("*.py")):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(bytes.fromhex(sha(path)))
    return digest.hexdigest()


def readback(
    citation: dict,
    originals: dict,
    read_regions,
    normalize,
    quote_hash,
    layout_cell=None,
) -> dict:
    fields = (
        "doc_id",
        "document_hash",
        "source_version",
        "parser_version",
        "locator_version",
        "quote_hash",
        "locators",
    )
    record = {key: citation[key] for key in fields}
    raw = originals.get(citation["doc_id"])
    if raw is None or hashlib.sha256(raw).hexdigest() != citation["document_hash"]:
        return {**record, "verified": False}
    if raw.startswith(b"%PDF-"):
        from app.answer.grounding import check_pdf_citations

        return {
            **record,
            "verified": check_pdf_citations(raw, citation["document_hash"], [citation]),
            "audit_method": "native_pdf_cited_boxes",
        }
    locations = {}
    for region in read_regions(raw, source_sha256=citation["document_hash"]):
        key = region.source_anchor or (
            region.table_ordinal,
            region.row_idx,
            region.col_idx,
        )
        locations[key] = region.quote
    pieces = []
    for loc in citation["locators"]:
        key = (
            (loc["table_ordinal"], loc["row_idx"], loc["col_idx"])
            if loc["row_idx"] is not None
            else loc["source_anchor"]
        )
        if key not in locations:
            return {**record, "verified": False}
        pieces.append(locations[key])
    observed = normalize(citation["quote"])
    joined = {normalize(separator.join(pieces)) for separator in ("", " ", "\n", " | ")}
    if not pieces or (
        quote_hash(observed) != citation["quote_hash"] or observed != citation["quote_normalized"]
    ):
        return {**record, "verified": False}
    if observed in joined:
        return {**record, "verified": True}
    if layout_cell is not None and len(pieces) == 1:
        loc = citation["locators"][0]
        if loc["row_idx"] is not None:
            visible = layout_cell(citation["doc_id"], loc, observed)
            native_without_space = "".join(normalize(pieces[0]).split())
            if (
                visible
                and normalize(visible) == observed
                and native_without_space == "".join(observed.split())
            ):
                return {
                    **record,
                    "verified": True,
                    "audit_method": "layout_whitespace_at_identical_original_cell",
                }
    return {**record, "verified": False}


async def run(args: argparse.Namespace) -> None:
    application = (
        ROOT / "backend" if args.arm == "candidate" else args.work / "baseline-source/backend"
    )
    sys.path[:0] = [str(application), str(application.parent), str(ROOT)]

    from app.answer.generation import synthesis_identity
    from app.api.product_budget import BudgetSender, spent
    from app.config.manager import ConfigManager
    from app.config.models import (
        AnswerSynthesisSection,
        IngestSection,
        RetrievalSection,
    )
    from app.config.settings import EnvSettings
    from app.ingest.normalize import parse_number
    from app.ingest.parser import parse_html_filing
    from app.main import create_app
    from app.rag.calibration import (
        COMPOSITE_COVERAGE_POLICY,
        CalibrationArtifact,
        corpus_digest,
        runtime_config,
    )
    from app.rag.hydration import normalize_quote, quote_hash
    from app.rag.original_html import read_html_regions
    from scripts.answer_m3_calibration import isolated_engine, provider_capture

    work = args.work
    plan = load(work / "isolation-and-budget-plan.json")
    auth = load(work / "authorization.json")
    if (
        auth["execution_plan_sha256"] != sha(work / "isolation-and-budget-plan.json")
        or auth["shared_cap_cny"] != plan["shared_cap_cny"]
        or Decimal(plan["shared_cap_cny"]) - Decimal(plan["baseline_cny"])
        != Decimal(auth["approved_incremental_cny"])
    ):
        raise ValueError("unmatched batch spending authorization")
    cap = Decimal(plan["shared_cap_cny"])
    admission = load(work / "admission.json")
    plans = load(work / "requests.json")
    binding = load(work / "gold-binding.json")
    expected_corpus = plans["corpus_sha256_by_arm"][args.arm]
    if (
        plans["binding_sha256"] != sha(work / "gold-binding.json")
        or plans["gold_sha256"] != binding["gold_sha256"]
        or plans["corpus_sha256_by_arm"]["candidate"] != binding["corpus_sha256"]
        or plans["requests"].keys() != binding["cases"].keys()
        or len(plans["requests"]) != 18
    ):
        raise ValueError("the registered request/Gold binding changed")
    calibration = work / plans["calibration_directory_by_arm"][args.arm] / "calibration.json"
    if load(calibration.parent / "summary.json")["qualified"] is not True:
        raise ValueError("the arm has no qualified disclosure calibration")
    artifact = CalibrationArtifact.model_validate_json(calibration.read_bytes())
    if not any(
        entry.config_ref.corpus_sha256 == expected_corpus
        and entry.config_ref.coverage_policy == COMPOSITE_COVERAGE_POLICY
        for entry in artifact.entries
    ):
        raise ValueError("the arm calibration diverges from the frozen corpus")
    docs = {row["doc_id"]: row for row in admission["documents"]}
    roots = args.originals or sorted(
        (ROOT / "backend/var").glob("adr0078-m3a-20261129-source-intake-v[23]/originals")
    )
    originals = {}
    for key, row in docs.items():
        name = row["filename"]
        candidates = [
            root / name for root in roots if Path(name).name == name and (root / name).is_file()
        ]
        if not candidates or any(sha(path) != row["sha256"] for path in candidates):
            raise ValueError(f"registered original missing or changed: {row['source_key']}")
        originals[key] = candidates[0].read_bytes()
    for key, raw in originals.items():
        if hashlib.sha256(raw).hexdigest() != docs[key]["sha256"]:
            raise ValueError(f"registered original changed: {docs[key]['source_key']}")

    @lru_cache(maxsize=len(originals))
    def layout_grids(doc_id):
        parsed = parse_html_filing(originals[doc_id], filename=docs[doc_id]["filename"])
        return {table.ordinal: table.grid for table in parsed.tables}

    def layout_cell(doc_id, loc, observed):
        if parse_number(observed) is not None:
            return None
        return layout_grids(doc_id)[loc["table_ordinal"]][loc["row_idx"]][loc["col_idx"]]

    out = work / f"first-round-{args.arm}"
    out.mkdir()
    token = secrets.token_urlsafe(40)
    access = out / "access.json"
    principal = f"adr0078-m3a-formal-{args.arm}"
    save(
        access,
        {
            "version": "upload-access-v1",
            "entries": [
                {
                    "principal": principal,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "doc_ids": sorted(docs),
                }
            ],
        },
    )
    async with isolated_engine(work / "resources.json") as engine:
        factory = async_sessionmaker(engine)
        async with factory() as session:
            database = await session.scalar(text("SELECT current_database()"))
            before = await spent(session)
            actual_corpus = await corpus_digest(session)
        if (
            database != plan["target"]
            or actual_corpus != expected_corpus
            or not Decimal(plan["baseline_cny"]) <= before <= cap
        ):
            raise ValueError("formal target identity or expense bound failed")
        env = EnvSettings(_env_file=ROOT / "backend/.env").model_copy(
            update={
                "database_url": engine.url.render_as_string(hide_password=False),
                "redis_enabled": False,
                "env": "test",
                "log_level": "CRITICAL",
            }
        )
        manager = ConfigManager(env)
        config = load(work / "ingest-config.json")
        config.update(
            product_access_file=str(access.resolve()),
            product_access_sha256=sha(access),
            product_models_enabled=True,
            product_max_questions=100000,
            indexing_total_budget=str(cap),
            auto_embed_enabled=False,
            auto_facts_enabled=False,
        )
        manager.file.ingest = IngestSection.model_validate(config)
        manager.file.retrieval = RetrievalSection(
            calibration_file=str(calibration.resolve()),
            calibration_sha256=sha(calibration),
        )
        manager.file.answer_presentation.enabled = True
        synthesis = {
            "enabled": True,
            "composite_enabled": True,
            "request_budget_cny": Decimal(".25"),
            "model": manager.llm_model,
            "provider": manager.llm_base_url,
            "billing_reference": manager.file.ingest.product_billing_reference,
        }
        if args.arm == "candidate":
            policy = ROOT / "docs/evaluation/answer/adr0078-m3a/r06-acceptance-policy-v1.json"
            if plans["r06_policy_sha256"] != sha(policy):
                raise ValueError("R06 business policy changed")
            synthesis.update(
                m3a_plan_receipt_enabled=True,
                r06_policy=load(policy)["answer_synthesis"]["r06_policy"],
            )
        manager.file.answer_synthesis = AnswerSynthesisSection.model_validate(synthesis)
        manager.file.http.request_timeout_s = 120
        manager.file.storage.data_dir = str(out / "storage")
        manager.file.storage.min_free_mb = 0
        identity = source_digest(application)
        synthesis_sha = synthesis_identity(manager)
        save(
            out / "run.json",
            {
                "arm": args.arm,
                "source_sha256": identity,
                "synthesis_sha256": synthesis_sha,
                "candidate_runtime": runtime_config(manager),
                "database": database,
                "corpus_sha256": actual_corpus,
                "calibration_sha256": sha(calibration),
                "request_plan_sha256": sha(work / "requests.json"),
                "binding_sha256": sha(work / "gold-binding.json"),
                "runner_sha256": sha(Path(__file__)),
                "scorer_sha256": sha(ROOT / "scripts/adr0078_m3a_evaluate.py"),
                "ingest_config_sha256": sha(work / "ingest-config.json"),
                "before_cny": str(before),
                "shared_cap_cny": str(cap),
            },
        )
        app = create_app(env, config=manager, configure_logging=False, load_db_overrides=False)
        receipts = out / "receipts"
        receipts.mkdir()
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://adr0078-isolated",
                headers={"Authorization": f"Bearer {token}"},
            ) as client,
        ):
            for case_id, body in plans["requests"].items():
                allowed = body["allowed_doc_ids"]
                if set(allowed) != binding["cases"][case_id]["documents"].keys():
                    raise ValueError(f"scope differs from Gold: {case_id}")
                directory = receipts / case_id
                directory.mkdir()
                save(directory / "request.json", body)
                start = time.monotonic()
                with patch.object(BudgetSender, "bind", provider_capture(directory, [], True)):
                    response = await client.post("/api/v1/answers", json=body)
                duration = round((time.monotonic() - start) * 1000, 2)
                try:
                    payload = response.json()
                except ValueError:
                    payload = {"raw_text": response.text}
                raw = {
                    "status": response.status_code,
                    "elapsed_ms": duration,
                    "body": payload,
                }
                save(directory / "raw-response.json", raw)
                data = payload.get("data") if isinstance(payload, dict) else None
                verified = []
                for citation in data.get("citations", []) if isinstance(data, dict) else []:
                    try:
                        proof = readback(
                            citation,
                            originals,
                            read_html_regions,
                            normalize_quote,
                            quote_hash,
                            layout_cell,
                        )
                    except (IndexError, KeyError, TypeError, ValueError) as exc:
                        proof = {"verified": False, "readback_error": str(exc)}
                    verified.append(proof)
                save(directory / "response.json", {**raw, "readbacks": verified})
                print(
                    case_id,
                    response.status_code,
                    duration,
                    sum(x["verified"] for x in verified),
                    len(verified),
                    flush=True,
                )
            response = await client.post(
                "/api/v1/answers",
                json={"query": "revenue", "allowed_doc_ids": [str(uuid4())]},
            )
            save(
                out / "unauthorized-control.json",
                {"status": response.status_code, "body": response.json()},
            )
        async with factory() as session:
            after = await spent(session)
            current_corpus = await corpus_digest(session)
        if (
            current_corpus != actual_corpus
            or source_digest(application) != identity
            or synthesis_identity(manager) != synthesis_sha
            or after > cap
        ):
            raise ValueError("arm identity or expense bound changed during the first round")
        save(
            out / "summary.json",
            {"requests": len(plans["requests"]), "after_cny": str(after)},
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--originals", type=Path, action="append")
    parser.add_argument("--arm", choices=("candidate", "baseline"), required=True)
    args = parser.parse_args()
    args.work = args.work.resolve()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
