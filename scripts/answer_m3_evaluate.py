"""Run frozen ADR-0073 M3 cases through the authenticated product HTTP route."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import math
import secrets
import sys
import time
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.answer.generation import synthesis_identity
from app.api.product_budget import BudgetSender, spent
from app.api.routers import retrieve
from app.config.manager import ConfigManager
from app.config.models import AnswerSynthesisSection, IngestSection, RetrievalSection
from app.config.settings import EnvSettings
from app.main import create_app
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY, CalibrationArtifact, corpus_digest
from scripts.answer_m3_calibration import isolated_engine, provider_capture
from scripts.export_score_calibration import load, save, sha

PRINCIPAL = "adr0073-m3-independent"


def check_result(case, data, sources):
    analysis = data["analysis"]
    if not analysis["complete"]:
        return (
            not case["expected_complete"]
            and not data["sources"]
            and not data["citations"]
            and not data["evidence"]["answer_slots"]
            and not any(segment.get("claim_id") for segment in data["segments"])
            and not analysis["derivations"]
        )
    if not case["expected_complete"] or not data["synthesis"]["validated"]:
        return False
    segment, *disclosure = data["segments"]
    expected = case["expected_numeric"]
    numeric = segment["numeric"]
    current = sources[case["source_keys"][0]]
    expected_sources = {
        sources[key]["doc_id"]: sources[key]["sha256"] for key in case["source_keys"]
    }
    by_ref = {item["source_ref"]: item for item in data["sources"]}
    if (
        data["answer"] != "\n".join(item["text"] for item in data["segments"])
        or segment["claim_id"] != "C00"
        or segment["numeric_refs"] != ["N01"]
        or len(by_ref) != len(data["sources"])
        or {by_ref[ref]["doc_id"] for ref in segment["source_refs"]} != expected_sources.keys()
        or any(expected_sources.get(c["doc_id"]) != c["document_hash"] for c in data["citations"])
        or any(expected_sources.get(c["doc_id"]) != c["document_hash"] for c in by_ref.values())
        or any(
            not item["text"].startswith("公司披露：")
            or not item["source_refs"]
            or any(by_ref[ref]["doc_id"] != current["doc_id"] for ref in item["source_refs"])
            for item in disclosure
            if item.get("quote_refs")
        )
    ):
        return False
    if Decimal(numeric["exact_value"]) != Decimal(expected["exact_value"]):
        return False
    for key in (
        "metric_code",
        "scope",
        "period_start",
        "period_end",
        "period_type",
        "unit",
        "currency",
    ):
        if numeric[key] != expected[key]:
            return False
    required = {row["requirement_ref"]: row for row in analysis["requirements"]}
    if not all(row["satisfied"] and row["claim_ids"] for row in required.values()):
        return False
    disclosure_ids = {item["claim_id"] for item in disclosure if item.get("quote_refs")}
    if not disclosure_ids or not set(required["R01"]["claim_ids"]) <= disclosure_ids:
        return False
    if any(required[ref]["claim_ids"] != ["C00"] for ref in required if ref != "R01"):
        return False
    derivations = analysis["derivations"]
    if expected["formula"] is None:
        return (
            not derivations
            and segment["derivation_ref"] is None
            and set(required) == {"V01", "R01"}
            and any(
                item.get("fact_id") == case["reference_cells"][0]["fact_id"]
                for item in data["evidence"]["items"]
            )
        )
    if len(derivations) != 1 or set(required) != {"V01", "V02", "R01"}:
        return False
    derivation = derivations[0]
    items = {item["fact_id"]: item for item in data["evidence"]["items"] if item.get("fact_id")}
    return (
        segment["derivation_ref"] == derivation["derivation_ref"] == "D01"
        and derivation["numeric_ref"] == "N01"
        and derivation["formula"] == numeric["calc_formula"] == expected["formula"]
        and derivation["rule_version"] == expected["rule_version"]
        and derivation["source_refs"] == segment["source_refs"]
        and len(derivation["input_fact_ids"]) == 2
        and derivation["input_fact_ids"] == [ref["fact_id"] for ref in case["reference_cells"]]
        and all(
            (fact := items[fact_id])["source_fragments"][0]["doc_id"] == sources[key]["doc_id"]
            and Decimal(fact["value"]) * fact["scale"] == Decimal(value)
            for fact_id, key, value in zip(
                derivation["input_fact_ids"], case["source_keys"], expected["inputs"], strict=True
            )
        )
    )


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


async def evaluate(args, engine):
    approval = load(args.authorization)
    if approval["execution_plan_sha256"] != sha(args.execution_plan):
        raise ValueError("execution plan digest mismatch")
    cap = Decimal(approval["shared_cap_cny"])
    frozen = load(args.cases)
    cases = frozen["cases"]
    positive = sum(case["expected_complete"] for case in cases)
    if len(cases) != 40 or positive != 20 or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("expected 20 positive and 20 negative frozen cases")
    if load(args.calibration.parent / "summary.json")["qualified"] is not True:
        raise ValueError("M3 calibration run is not qualified")
    artifact = CalibrationArtifact.model_validate_json(args.calibration.read_bytes())
    if not any(
        entry.config_ref.coverage_policy == COMPOSITE_COVERAGE_POLICY
        and entry.config_ref.corpus_sha256 == frozen["corpus_sha256"]
        for entry in artifact.entries
    ):
        raise ValueError("calibration does not bind this M3 corpus")
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with factory() as session:
        if await corpus_digest(session) != frozen["corpus_sha256"]:
            raise ValueError("independent corpus changed")
        before = await spent(session)
    if before > cap:
        raise ValueError("ledger exceeds the approved cap")
    token = secrets.token_urlsafe(40)
    args.output.mkdir()
    access = args.output / "access.json"
    sources = frozen["sources"]
    save(
        access,
        {
            "version": "upload-access-v1",
            "entries": [
                {
                    "principal": PRINCIPAL,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "doc_ids": [source["doc_id"] for source in sources.values()],
                }
            ],
        },
    )
    env = EnvSettings().model_copy(
        update={
            "database_url": engine.url.render_as_string(hide_password=False),
            "redis_enabled": False,
            "env": "test",
            "log_level": "CRITICAL",
        }
    )
    manager = ConfigManager(env)
    config = load(args.ingest_config)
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
        calibration_file=str(args.calibration.resolve()), calibration_sha256=sha(args.calibration)
    )
    manager.file.answer_presentation.enabled = True
    manager.file.answer_synthesis = AnswerSynthesisSection(
        enabled=True,
        composite_enabled=True,
        request_budget_cny=Decimal(".25"),
        model=manager.llm_model,
        provider=manager.llm_base_url,
        billing_reference=manager.file.ingest.product_billing_reference,
    )
    manager.file.http.request_timeout_s = 120
    manager.file.storage.data_dir = str(args.output.resolve() / "storage")
    manager.file.storage.min_free_mb = 0
    candidate = synthesis_identity(manager)
    if candidate != frozen["candidate_sha256"]:
        raise ValueError("independent candidate changed")
    save(
        args.output / "run.json",
        {
            "runner_sha256": sha(Path(__file__)),
            "candidate_sha256": candidate,
            "corpus_sha256": frozen["corpus_sha256"],
            "cases_sha256": sha(args.cases),
            "calibration_sha256": sha(args.calibration),
            "before_cny": str(before),
            "shared_cap_cny": str(cap),
        },
    )
    app = create_app(env, config=manager, configure_logging=False, load_db_overrides=False)
    results = []
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://isolated-m3",
            headers={"Authorization": f"Bearer {token}"},
        ) as client,
    ):
        for case in cases:
            key = case["id"]
            directory = args.output / key
            directory.mkdir()
            body = {
                **case["request"],
                "allowed_doc_ids": [sources[source]["doc_id"] for source in case["source_keys"]],
            }
            save(directory / "request.json", body)
            start = time.monotonic()
            retrievals = []
            retrieve_live = retrieve.run_evidence_retrieval

            async def capture_retrieval(
                deps,
                *,
                body,
                deadline,
                structured_only=False,
                retrieve_live=retrieve_live,
                retrievals=retrievals,
                directory=directory,
            ):
                bundle = await retrieve_live(
                    deps, body=body, deadline=deadline, structured_only=structured_only
                )
                retrievals.append((body, structured_only, bundle))
                save(
                    directory / f"evidence-{len(retrievals)}.json",
                    retrieve.bundle_to_model(bundle).model_dump(mode="json"),
                )
                return bundle

            with (
                patch.object(BudgetSender, "bind", provider_capture(directory, [], True)),
                patch.object(retrieve, "run_evidence_retrieval", capture_retrieval),
            ):
                response = await client.post("/api/v1/answers", json=body)
            duration = round((time.monotonic() - start) * 1000, 2)
            payload = response.json()
            save(directory / "response.json", {"status": response.status_code, "body": payload})
            data = payload.get("data") or {}
            analysis = data.get("analysis") or {}
            synthesis = data.get("synthesis") or {}
            try:
                contract_passed = response.is_success and check_result(case, data, sources)
            except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
                contract_passed = False
            row = {
                "id": key,
                "expected_complete": case["expected_complete"],
                "complete": analysis.get("complete"),
                "http_status": response.status_code,
                "contract_passed": contract_passed,
                "reason": analysis.get("reason_code"),
                "elapsed_ms": duration,
                "synthesis_ms": sum(call["elapsed_ms"] for call in synthesis.get("calls", [])),
                "calls": synthesis.get("calls", []),
            }
            save(directory / "result.json", row)
            results.append(row)
            print(key, row["complete"], row["reason"], flush=True)
            fixed = iter(retrievals)
            replayed = []

            async def fixed_retrieval(
                deps,
                *,
                body,
                deadline,
                structured_only=False,
                fixed=fixed,
                replayed=replayed,
            ):
                expected_request, expected_mode, bundle = next(fixed)
                if body != expected_request or structured_only != expected_mode:
                    raise ValueError("fixed evidence request changed")
                replayed.append(bundle)
                return bundle

            replay_dir = directory / "replay"
            replay_dir.mkdir()
            with (
                patch.object(
                    BudgetSender, "bind", provider_capture(replay_dir, [(directory, "")], False)
                ),
                patch.object(retrieve, "run_evidence_retrieval", fixed_retrieval),
            ):
                replay = await client.post("/api/v1/answers", json=body)
            replay_data = replay.json().get("data") or {}
            compared = ("answer", "answer_mode", "sources", "citations", "segments")
            equivalent = (
                response.is_success
                and replay.is_success
                and len(replayed) == len(retrievals)
                and all(data.get(field) == replay_data.get(field) for field in compared)
                and analysis.get("complete") == (replay_data.get("analysis") or {}).get("complete")
                and analysis.get("derivations")
                == (replay_data.get("analysis") or {}).get("derivations")
            )
            save(replay_dir / "result.json", {"equivalent": equivalent, "external_sends": 0})
    async with factory() as session:
        after = await spent(session)
        if await corpus_digest(session) != frozen["corpus_sha256"]:
            raise ValueError("independent corpus changed during execution")
    if synthesis_identity(manager) != candidate:
        raise ValueError("independent candidate changed during execution")
    save(args.output / "results.json", results)
    valid_positive = sum(r["expected_complete"] and r["contract_passed"] for r in results)
    invalid_delivery = sum(r["complete"] is True and not r["contract_passed"] for r in results)
    negative_passed = sum(not r["expected_complete"] and r["contract_passed"] for r in results)
    request_p95 = percentile([row["elapsed_ms"] for row in results], 0.95)
    synth_p95 = percentile([row["synthesis_ms"] for row in results], 0.95)
    replay_equivalent = sum(
        load(args.output / row["id"] / "replay/result.json")["equivalent"] for row in results
    )
    machine_passed = (
        valid_positive >= 16
        and invalid_delivery == 0
        and negative_passed == 20
        and all(row["http_status"] == 200 for row in results)
        and request_p95 <= 120000
        and synth_p95 <= 60000
        and replay_equivalent == len(cases)
        and after <= cap
    )
    save(
        args.output / "summary.json",
        {
            "machine_passed": machine_passed,
            "valid_positive": valid_positive,
            "negative_passed": negative_passed,
            "invalid_delivery": invalid_delivery,
            "request_p50_ms": percentile([row["elapsed_ms"] for row in results], 0.5),
            "request_p95_ms": request_p95,
            "synthesis_p95_ms": synth_p95,
            "fixed_evidence_equivalent": replay_equivalent,
            "after_cny": str(after),
            "new_conservative_cny": str(after - before),
            "human_review_complete": False,
        },
    )
    return 0 if machine_passed else 1


async def run(args):
    async with isolated_engine(args.resources) as engine:
        return await evaluate(args, engine)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in (
        "resources",
        "ingest-config",
        "execution-plan",
        "authorization",
        "cases",
        "calibration",
        "output",
    ):
        parser.add_argument(f"--{option}", type=Path, required=True)
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
