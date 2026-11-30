"""Measure ADR-0073 disclosure coverage on frozen, exposed train/dev inputs."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.answer.execution import _require_authorized_sources
from app.api.product_budget import BudgetSender, spent
from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.config.models import IngestSection
from app.config.settings import EnvSettings
from app.db.models.index_jobs import ProductModelCall
from app.embed.client import EmbeddingClient
from app.errors import AppError
from app.rag.calibration import (
    COMPOSITE_COVERAGE_POLICY,
    CalibrationBinding,
    corpus_digest,
    load_calibrations,
    runtime_config,
)
from app.rag.evaluation import CalibrationRegistry, ScoreCalibration
from app.rag.models import Intent
from app.rerank.client import RerankClient
from scripts.export_score_calibration import fit, load, save, sha, validate
from scripts.p3_public_calibration_probe import calibration_score

PRINCIPAL = "adr0073-m3-calibration"
STAGES = ("train", "dev", "regression")


class MissingReceiptError(RuntimeError):
    """The exact provider request could not be replayed."""


def provider_capture(output, prior_roots, live):
    bind = BudgetSender.bind

    def capture(sender, endpoint, body):
        role = sender.role
        request = {"role": role, "endpoint": endpoint, "body": dict(body)}
        save(output / f"{role}-request.json", request)

        async def send(client, *, headers):
            failed = []
            for prior, prefix in prior_roots:
                request_path = prior / f"{prefix}{role}-request.json"
                if not request_path.is_file():
                    continue
                previous = load(request_path)
                if any(previous.get(key) != value for key, value in request.items()):
                    continue
                response_path = prior / f"{prefix}{role}-response.json"
                if response_path.is_file():
                    receipt = load(response_path)
                    if receipt["status"] == 200:
                        save(
                            output / f"{role}-replayed.json",
                            {"receipt": str(response_path)},
                        )
                        return httpx.Response(
                            200,
                            request=httpx.Request("POST", endpoint),
                            json=receipt["body"],
                        )
                if (
                    (prior / f"{prefix}{role}-send.json").exists()
                    or (prior / f"{prefix}{role}-attempt.json").exists()
                    or (prior / f"{prefix}{role}-send-outcome.json").exists()
                    or response_path.exists()
                ):
                    failed.append(str(request_path))
            if not live or failed:
                raise MissingReceiptError(f"{role}: no matching success, prior failures={failed}")
            reserved = sender.bound(body)[0]
            save(output / f"{role}-attempt.json", {"reserved": str(reserved)})
            try:
                response = await bind(sender, endpoint, body)(client, headers=headers)
                save(
                    output / f"{role}-response.json",
                    {"status": response.status_code, "body": response.json()},
                )
                return response
            finally:
                if sender.call_ids:
                    save(
                        output / f"{role}-send.json",
                        {"call_ids": sender.call_ids, "reserved": str(reserved)},
                    )

        return send

    return capture


async def measure(request, body, factory, registry):
    manager = request.app.state.config
    if len(body.allowed_doc_ids) != 1 or retrieve._parse(body).intent is not Intent.TEXT_EVIDENCE:
        raise ValueError("disclosure calibration requires one report and a text question")
    config = manager.file.ingest
    deps = replace(
        retrieve._deps(request),
        calibrations=registry,
        calibration_config={
            **runtime_config(manager),
            "coverage_policy": COMPOSITE_COVERAGE_POLICY,
        },
        embedding=EmbeddingClient(
            base_url=manager.embedding_base_url,
            api_key=manager.embedding_api_key,
            model=manager.embedding_model,
            dim=manager.file.embedding.dim,
            max_retries=0,
            request_sender=BudgetSender(factory, config, PRINCIPAL, "embedding"),
        ),
        rerank=RerankClient(
            base_url=manager.rerank_base_url,
            api_key=manager.rerank_api_key,
            model=manager.rerank_model,
            max_retries=0,
            request_sender=BudgetSender(factory, config, PRINCIPAL, "rerank"),
        ),
    )
    deadline = time.monotonic() + manager.file.http.request_timeout_s
    bundle = retrieve.bundle_to_model(
        await retrieve.run_evidence_retrieval(deps, body=body, deadline=deadline)
    )
    _require_authorized_sources(bundle, set(body.allowed_doc_ids))
    ranking = bundle.ranking
    if ranking is None or ranking.scoring_path != "rerank":
        raise ValueError("calibration requires an actual rerank exit")
    config_ref = dict(ranking.config_ref)
    model = config_ref.pop("model")
    binding = {
        "model": model,
        "config_ref": CalibrationBinding.model_validate(config_ref).model_dump(),
    }
    score = calibration_score(bundle.model_dump(mode="json"), "rerank")
    return bundle, binding, deadline, score


@asynccontextmanager
async def isolated_engine(resources, *, read_only=False):
    resource = load(resources)
    url = make_url(resource["admin_url"]).set(drivername="postgresql+asyncpg")
    if url.database != resource["database"] or not url.database.startswith("fintrace_answer_m3_"):
        raise ValueError("requires the isolated M3 database")
    connect_args = {"server_settings": {"default_transaction_read_only": "on"}} if read_only else {}
    engine = create_async_engine(url, hide_parameters=True, connect_args=connect_args)
    try:
        yield engine
    finally:
        await engine.dispose()


async def run(args):
    async with isolated_engine(args.resources, read_only=not args.live) as engine:
        return await measure_corpus(args, engine)


async def measure_corpus(args, engine):
    inputs = load(args.cases)
    if args.live:
        if args.authorization is None or args.execution_plan is None:
            raise ValueError("live calibration requires the approved execution plan")
        approval = load(args.authorization)
        if approval["execution_plan_sha256"] != sha(args.execution_plan) or Decimal(
            args.shared_cap
        ) > Decimal(approval["shared_cap_cny"]):
            raise ValueError("live calibration exceeds the approved plan")
    env = EnvSettings()
    manager = ConfigManager(env)
    config = load(args.ingest_config)
    config.update(product_models_enabled=True, indexing_total_budget=args.shared_cap)
    manager.file.ingest = IngestSection.model_validate(config)
    manager.file.http.request_timeout_s = 120
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                config=manager,
                ingest=SimpleNamespace(factory=factory),
                resources=SimpleNamespace(engine=engine),
            )
        )
    )
    # A nonmatching entry requests the runtime binding without granting sufficiency.
    registry = CalibrationRegistry()
    registry.register(
        ScoreCalibration("rerank", model="calibration-observation", min_relevant_score=0)
    )
    cases = inputs["cases"]
    keys = [case["query_id"] for case in cases]
    if len(set(keys)) != len(keys) or any(Path(key).name != key for key in keys):
        raise ValueError("duplicate or invalid case identifier")
    if {case["split"] for case in cases} != set(STAGES):
        raise ValueError("frozen cases must include train, dev and regression")
    args.output.mkdir()
    async with factory() as session:
        if args.live:
            await session.execute(select(ProductModelCall).limit(0))
        corpus = await corpus_digest(session)
        before = await spent(session)
    if corpus != inputs["corpus_sha256"]:
        raise ValueError("frozen corpus does not match")
    if args.live and before > Decimal(args.shared_cap):
        raise ValueError("ledger already exceeds the run cap")
    return await measure_splits(args, factory, request, registry, inputs, corpus, before)


def completed_training(args, corpus, pipeline):
    if args.resume_train_from is None:
        return {}
    previous = load(args.resume_train_from / "run.json")
    if (
        previous["cases_sha256"] != sha(args.cases)
        or previous["corpus_sha256"] != corpus
        or previous["pipeline_sha256"] != pipeline
        or not previous["live"]
    ):
        raise ValueError("prior training rows do not match the frozen candidate and corpus")
    return {
        row["query_id"]: row
        for row in load(args.resume_train_from / "train-scores.json")
        if row["status"] == "executed"
    }


async def measure_splits(args, factory, request, registry, inputs, corpus, before):
    manager = request.app.state.config
    cases = inputs["cases"]
    qualify = args.live or args.qualify_replay
    pipeline = runtime_config(manager)["pipeline_sha256"]
    resumed_train = completed_training(args, corpus, pipeline)
    save(
        args.output / "run.json",
        {
            "cases_sha256": sha(args.cases),
            "runner_sha256": sha(Path(__file__)),
            "corpus_sha256": corpus,
            "pipeline_sha256": pipeline,
            "live": args.live,
            "qualify_replay": args.qualify_replay,
            "before_cny": str(before),
            "shared_cap_cny": args.shared_cap,
            "resumed_train_scores_sha256": (
                sha(args.resume_train_from / "train-scores.json") if resumed_train else None
            ),
        },
    )
    binding = None
    failed = 0
    for stage in STAGES:
        if qualify and stage == "regression" and not (args.output / "calibration.json").exists():
            break
        rows = []
        for case in (case for case in cases if case["split"] == stage):
            key = case["query_id"]
            directory = args.output / key
            directory.mkdir()
            prior = [(root / key, "") for root in args.receipts]
            prior.extend((root, f"{key}-") for root in args.receipts)
            row = {name: case[name] for name in ("query_id", "issuer_group", "support_label")}
            row.update(path="rerank", split=stage, score=None, actual_path=None)
            if stage == "train" and key in resumed_train:
                resumed = resumed_train[key]
                observed = {name: resumed[name] for name in ("model", "config_ref")}
                if binding is None:
                    binding = observed
                if observed != binding or any(
                    resumed[name] != case[name] for name in ("issuer_group", "support_label")
                ):
                    raise ValueError("resumed training row changed identity or runtime binding")
                rows.append(resumed)
                save(directory / "row.json", resumed)
                print(stage, key, "reused", flush=True)
                continue
            try:
                with patch.object(
                    BudgetSender, "bind", provider_capture(directory, prior, args.live)
                ):
                    bundle, observed, deadline, score = await measure(
                        request,
                        RetrieveRequest.model_validate(case["request"]),
                        factory,
                        registry,
                    )
                    save(directory / "evidence.json", bundle.model_dump(mode="json"))
                    coverage = await upload_product.select_quotes(
                        request,
                        bundle,
                        PRINCIPAL,
                        deadline=deadline,
                        disclosure_only=True,
                    )
                if observed["config_ref"]["corpus_sha256"] != corpus:
                    raise ValueError("corpus changed during measurement")
                if binding is None:
                    binding = observed
                if observed != binding:
                    raise ValueError("runtime binding changed during measurement")
                if qualify and (stage == "regression") != bool(bundle.ranking.calibration_ref):
                    raise ValueError("unexpected threshold registration")
                row.update(
                    **binding,
                    status="executed",
                    score=score,
                    actual_path="rerank",
                    text_coverage=coverage.coverage,
                )
                save(
                    directory / "coverage.json",
                    {
                        "ids": coverage.ids,
                        "status": coverage.coverage,
                        "witnesses": coverage.witnesses,
                    },
                )
                if stage == "regression":
                    row["passed"] = (
                        bundle.sufficiency == "sufficient" and coverage.coverage == "complete"
                    ) == bool(case["support_label"])
            except (
                MissingReceiptError,
                httpx.HTTPError,
                ValueError,
                KeyError,
                TypeError,
                AppError,
                TimeoutError,
            ) as exc:
                row.update(status="failed", error=f"{type(exc).__name__}: {exc}")
                failed += 1
            rows.append(row)
            save(directory / "row.json", row)
            print(stage, key, row["status"], flush=True)
        scores = args.output / f"{stage}-scores.json"
        save(scores, rows)
        if not qualify:
            continue
        if failed:
            break
        if stage == "train":
            train = fit(
                rows,
                binding,
                path="rerank",
                dataset_id=inputs["dataset_id"],
                source_sha=sha(scores),
            )
            train_path = args.output / "train-fitted.json"
            save(train_path, train)
        elif stage == "dev":
            report, artifact = validate(rows, train, train_sha=sha(train_path), dev_sha=sha(scores))
            save(args.output / "validation.json", report)
            if artifact is None:
                break
            path = args.output / "calibration.json"
            save(path, artifact)
            registry = load_calibrations(str(path.resolve()), sha(path))
        else:
            if not all(row["passed"] for row in rows):
                failed += 1
    async with factory() as session:
        after = await spent(session)
        if await corpus_digest(session) != corpus:
            raise ValueError("corpus changed during measurement")
    if not args.live and after != before:
        raise ValueError("the provider ledger changed during offline calibration")
    qualified = (
        not failed
        and (args.output / "calibration.json").exists()
        and (args.output / "regression-scores.json").exists()
    )
    save(
        args.output / "summary.json",
        {"qualified": qualified, "failed": failed, "after_cny": str(after)},
    )
    return 0 if qualified else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("resources", "ingest-config", "cases", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, action="append", default=[])
    parser.add_argument("--shared-cap", required=True)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--execution-plan", type=Path)
    parser.add_argument("--resume-train-from", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--live", action="store_true", help="Send exact cache misses via BudgetSender"
    )
    mode.add_argument(
        "--qualify-replay",
        action="store_true",
        help="Fit and validate from exact provider receipts without sending cache misses",
    )
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
