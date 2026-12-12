"""Collect first-pass G2 /answers HTTP receipts on a frozen isolated PostgreSQL clone."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from math import ceil
from pathlib import Path
from secrets import token_hex
from time import perf_counter
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.answer.a_share import admit_reports, check_expression, constrain_query
from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessEntry, AccessRegistry, ProductAccessMiddleware
from app.api.routers import upload_product
from app.config.manager import ConfigManager
from app.config.models import AShareReport, ConfigFile
from app.config.settings import EnvSettings
from app.conversations.materials import current_sources, load_selected
from app.conversations.resolver import ResolvedQuestion, resolve_question
from app.conversations.schemas import ConversationContext
from app.db.models.index_jobs import ProductModelCall
from app.errors import ValidationError
from app.facts.metric_dict import A_SHARE_BASE_METRICS
from app.rag.calibration import corpus_digest
from app.rag.models import Intent
from app.rag.numeric_requests import numeric_request_gap
from scripts.fintrace_v0b_reviewed_eval import FACT_SQL, save, sha
from scripts.fintrace_v1_g2_intake import verify_intake

FEATURE = "native_statement_fallback_enabled"
GROUPS = {"natural_gap", "direct_control", "negative"}
CASE_ID = re.compile(
    r"(?!(?:con|prn|aux|nul|com[1-9]|lpt[1-9])$)[a-z0-9_-]{1,128}",
    re.ASCII | re.IGNORECASE,
)


@dataclass(frozen=True)
class PlannedCase:
    key: str
    group: str
    grant: UUID
    body: bytes
    order: tuple[str, str]


def canonical_digest(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode()
    return sha256(raw).hexdigest()


def candidate_files(candidate: dict) -> dict[str, str]:
    files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "backend/app").rglob("*.py")}
    files.update({"backend/config.yaml", "backend/uv.lock"})
    expected = candidate["source_code_and_evaluator"]
    if files != {
        path
        for path in expected
        if path.startswith("backend/app/") or path in {"backend/config.yaml", "backend/uv.lock"}
    } or any(sha(ROOT / path) != expected[path] for path in files):
        raise ValueError("application, configuration or lockfile differs from the frozen candidate")
    return {path: expected[path] for path in sorted(files)}


def read_cases(
    manifest, grants, reports, directory: Path, *, provisional=False
) -> list[PlannedCase]:
    seen: set[str] = set()
    groups: Counter[str] = Counter()
    cases = []
    for row in manifest["cases"]:
        key, group = row["id"], row["group"]
        if not CASE_ID.fullmatch(key) or key.casefold() in seen or group not in GROUPS:
            raise ValueError(f"invalid or duplicate case identifier or group: {key}")
        raw = (directory / key / "request.json").read_bytes()
        if sha256(raw).hexdigest() != row["request_sha256"]:
            raise ValueError(f"request bytes differ from the frozen manifest: {key}")
        grant = UUID(grants[key])
        request = upload_product.ProductAnswerRequest.model_validate_json(raw)
        if grant not in reports or not set(request.allowed_doc_ids) <= reports.keys():
            raise ValueError(f"request refers to a document outside the frozen corpus: {key}")
        if group != "negative" and (
            request.allowed_doc_ids != [grant] or reports[grant].ticker != row["issuer"]
        ):
            raise ValueError(f"report grant does not match the frozen positive case: {key}")
        order = ("off", "on") if groups[group] % 2 == 0 else ("on", "off")
        groups[group] += 1
        seen.add(key.casefold())
        cases.append(PlannedCase(key, group, grant, raw, order))
    if provisional and not (groups["natural_gap"] or groups["direct_control"]):
        raise ValueError("G2 qualification needs at least one Fact check")
    if not provisional and (groups["natural_gap"] < 12 or not groups["direct_control"]):
        raise ValueError("G2 needs at least 12 frozen natural gaps and direct controls")
    if {case.key for case in cases} != grants.keys():
        raise ValueError("authorization must cover exactly the frozen roster")
    return cases


def validate_admission(args, candidate, manifest, manifest_sha, reports):
    if args.engineering:
        fixed = candidate["fixed_configuration"]["answer_synthesis"]["a_share_profile"]
        frozen_reports = fixed["reports"]
        if set(reports.values()) != {AShareReport.model_validate(row) for row in frozen_reports}:
            raise ValueError("engineering run must use the reviewed candidate reports")
        if (
            manifest["identity"]["corpus_sha256"] != candidate["corpus_sha256"]
            or manifest["identity"]["gold_sha256"] != candidate["questions_sha256"]
        ):
            raise ValueError("engineering run must use the reviewed candidate corpus and roster")
        return {"mode": "engineering"}

    verified = verify_intake(args.handoff, args.signoff)
    signed_manifest_sha = verified["run_manifest_sha256"]
    provisional = args.qualify_only and signed_manifest_sha is None
    report_hashes = {
        f"{report.ticker}-{report.fiscal_year}": report.sha256 for report in reports.values()
    }
    identity = manifest["identity"]
    if (
        verified["candidate_engineering_manifest_sha256"] != identity["candidate_sha256"]
        or verified["gold_sha256"] != identity["gold_sha256"]
        or (not provisional and signed_manifest_sha != manifest_sha)
        or len(report_hashes) != len(reports)
        or report_hashes != verified["signed_report_sha256"]
    ):
        raise ValueError("independent signoff must bind the candidate, roster, Gold and report set")
    if provisional:
        return verified | {"mode": "independent_qualification"}
    if not any(
        case["group"] == "negative"
        and case.get("negative_kind") == "same_value_distinct_cells"
        and case["expected_complete"] is False
        for case in manifest["cases"]
    ):
        raise ValueError("signed roster is missing the same-value distinct-cell negative")
    return verified | {"mode": "independent"}


def resolved_value(case, document, profile):
    body = upload_product.ProductAnswerRequest.model_validate_json(case.body)
    if body.disclosure_query is not None or body.as_of is not None:
        return None
    try:
        check_expression(body.query)
        result = resolve_question(
            body.query,
            turn_id=UUID(int=0),
            context=ConversationContext(),
            documents=(document,),
            scope_revision=0,
        )
        if not isinstance(result, ResolvedQuestion):
            return None
        parsed = constrain_query(profile, result.parsed)
    except ValidationError:
        return None
    constraints = parsed.constraints
    period = constraints.period
    if (
        parsed.intent is not Intent.FACT_QUERY
        or parsed.comparison is not None
        or numeric_request_gap(parsed) is not None
        or constraints.metric_code not in A_SHARE_BASE_METRICS
        or period is None
        or constraints.entity_id != document.entity_id
        or body.entity_id not in {None, document.entity_id}
        or (
            body.entity_name is not None
            and body.entity_name.casefold() not in {alias.casefold() for alias in document.aliases}
        )
        or body.metric_code not in {None, constraints.metric_code}
        or body.period_end not in {None, period.period_end}
        or body.period_start not in {None, period.period_start}
        or body.period_type not in {None, period.period_type}
        or body.scope not in {None, constraints.scope}
        or (body.currency is not None and body.currency.upper() != constraints.currency)
        or (
            body.manifest is not None
            and body.manifest.parser_version not in {None, document.source.parser_version}
        )
    ):
        return None
    return constraints


async def qualify_roster(db, sources, facts, cases, profile, reports):
    selected = {document.source.doc_id: document for document in await load_selected(db, sources)}
    used = {case.grant for case in cases if case.group != "negative"}
    admitted = {}
    for doc in used:
        try:
            (admitted[doc],) = await admit_reports(db, profile, (selected[doc],))
        except ValidationError:
            continue

    active = defaultdict(list)
    for fact in facts:
        if fact["superseded_by"] is None and fact["scope"] == "consolidated":
            active[fact["entity_id"], fact["metric_code"], fact["period_end"]].append(fact)

    rows = []
    gaps: set[tuple[UUID, str, date]] = set()
    for case in cases:
        if case.group == "negative":
            continue
        row = {"id": case.key, "group": case.group}
        document = admitted.get(case.grant)
        query = resolved_value(case, document, profile) if document is not None else None
        if query is None or query.period.period_end.year not in {
            reports[case.grant].fiscal_year,
            reports[case.grant].fiscal_year - 1,
        }:
            rows.append(row | {"status": "not_a_supported_value_query"})
            continue
        end = query.period.period_end
        identity = (query.entity_id, query.metric_code, end)
        relevant = active[identity]
        if case.group == "natural_gap":
            if relevant:
                status = "active_fact_exists"
            elif identity in gaps:
                status = "duplicate_natural_gap"
            else:
                gaps.add(identity)
                status = "qualified"
        else:
            status = (
                "qualified"
                if any(
                    f["doc_id"] == case.grant
                    and f["currency"] == "CNY"
                    and f["period_type"] == query.period.period_type
                    and f["period_start"] == query.period.period_start
                    and f["period_precision"] == "exact"
                    and f["xbrl_agreement"] != "mismatch"
                    for f in relevant
                )
                else "same_report_fact_missing"
            )
        rows.append(
            row
            | {
                "status": status,
                "metric_code": query.metric_code,
                "period_end": end,
                "active_facts": len(relevant),
            }
        )
    return {
        "qualified_natural_gaps": len(gaps),
        "qualified_direct_controls": sum(
            row["group"] == "direct_control" and row["status"] == "qualified" for row in rows
        ),
        "blockers": [row["id"] for row in rows if row["status"] != "qualified"],
        "cases": rows,
    }


async def snapshot(factory, reports, *, cases=None, profile=None):
    async with factory() as db:
        await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        sources = {source.doc_id: source for source in await current_sources(db, set(reports))}
        for doc, report in reports.items():
            source = sources.get(doc)
            if source is None or (
                source.document_hash,
                source.source_version,
                source.parser_version,
                source.locator_version,
            ) != (
                report.sha256,
                report.source_version,
                report.parser_version,
                report.locator_version,
            ):
                raise ValueError(f"report version in the database differs from the plan: {doc}")
        facts = [dict(row) for row in (await db.execute(FACT_SQL)).mappings()]
        state = {
            "migration": await db.scalar(text("SELECT version_num FROM alembic_version")),
            "corpus_sha256": await corpus_digest(db),
            "facts_sha256": canonical_digest(facts),
            "facts_count": len(facts),
            "model_calls": await db.scalar(select(func.count()).select_from(ProductModelCall)),
        }
        qualification = (
            await qualify_roster(db, frozenset(sources.values()), facts, cases, profile, reports)
            if cases is not None
            else None
        )
        return state, qualification


def answer_client(config, env, engine, factory, registry) -> httpx.AsyncClient:
    prefix = config.app.api_prefix
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(upload_product.router, prefix=prefix)
    app.add_middleware(ProductAccessMiddleware, registry=registry, prefix=prefix)
    app.state.config = ConfigManager(env, file_config=config)
    app.state.ingest = SimpleNamespace(factory=factory)
    app.state.resources = SimpleNamespace(engine=engine, embedding=None, rerank=None, llm=None)
    app.state.official_references = app.state.calibrations = None
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://isolated",
    )


async def collect(http, path, case, token, output, budget_s):
    output.mkdir()
    (output / "request.json").write_bytes(case.body)
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-FinTrace-Answer-View": "1",
    }
    start = perf_counter()
    status, error, body = None, None, b""
    try:
        async with asyncio.timeout(budget_s):
            response = await http.post(path, content=case.body, headers=headers)
        status, body = response.status_code, response.content
    except (TimeoutError, httpx.HTTPError) as exc:
        error = type(exc).__name__
    elapsed_ms = ceil((perf_counter() - start) * 1000)
    (output / "response.json").write_bytes(body)
    save(
        output / "http.json",
        {
            "id": case.key,
            "attempt": 1,
            "status": status,
            "transport_error": error,
            "elapsed_ms": elapsed_ms,
            "request_sha256": sha256(case.body).hexdigest(),
            "response_sha256": sha256(body).hexdigest(),
        },
    )
    return status


async def run(args) -> None:
    plan_raw = args.plan.read_bytes()
    manifest_raw = args.manifest.read_bytes()
    candidate_raw = args.candidate.read_bytes()
    plan, manifest, candidate = map(json.loads, (plan_raw, manifest_raw, candidate_raw))
    identity = manifest["identity"]
    manifest_sha = sha256(manifest_raw).hexdigest()
    authorization = plan["authorization"]
    resources = {key: plan[key] for key in ("database", "migration", "facts_sha256")}
    resource_digest = canonical_digest(resources | {"limits": manifest["limits"]})
    if (
        plan["schema"] != "fintrace-v1-g2-http-plan-v1"
        or manifest["schema"] != "fintrace-v1-ablation-manifest-v1"
        or manifest["feature"] != FEATURE
        or plan["manifest_sha256"] != manifest_sha
        or identity["candidate_sha256"] != sha256(candidate_raw).hexdigest()
        or identity["authorization_sha256"] != canonical_digest(authorization)
        or identity["resource_plan_sha256"] != resource_digest
    ):
        raise ValueError("plan, ablation manifest and candidate must share frozen digests")
    files = candidate_files(candidate)
    tools = [
        Path(__file__),
        ROOT / "scripts/fintrace_v1_g2_intake.py",
        ROOT / "scripts/fintrace_v0b_reviewed_eval.py",
    ]
    tool_hashes = {file.relative_to(ROOT).as_posix(): sha(file) for file in tools}
    profiles = [AShareReport.model_validate(row) for row in authorization["reports"]]
    reports = {report.doc_id: report for report in profiles}
    admission = validate_admission(args, candidate, manifest, manifest_sha, reports)
    provisional = admission["mode"] == "independent_qualification"
    cases = read_cases(
        manifest, authorization["grants"], reports, args.requests, provisional=provisional
    )

    config = ConfigFile.model_validate(candidate["fixed_configuration"])
    profile = config.answer_synthesis.a_share_profile
    if (
        not profile
        or len(reports) != len(profiles)
        or profile.native_statement_fallback_enabled
        or config.ingest.product_models_enabled
        or not config.answer_presentation.v2_enabled
        or manifest["limits"]["max_model_calls"] != 0
        or any(
            type(flag) is not bool or getattr(profile, name, None) is not flag
            for name, flag in manifest["flags"].items()
        )
    ):
        raise ValueError("config does not match the frozen G2 flags or zero-model contract")
    fixed_profile = profile.model_copy(update={"reports": tuple(profiles)})
    config.answer_synthesis.a_share_profile = fixed_profile
    enabled = config.model_copy(deep=True)
    enabled.answer_synthesis.a_share_profile = fixed_profile.model_copy(update={FEATURE: True})

    dsn = os.environ["FINTRACE_G2_PAIR_DATABASE_URL"]
    url = make_url(dsn)
    if (
        url.drivername != "postgresql+asyncpg"
        or url.host not in {"127.0.0.1", "::1"}
        or url.database != plan["database"]
        or url.query
    ):
        raise ValueError("collector requires the planned loopback PostgreSQL clone")
    env = EnvSettings.model_construct(env="test", database_url=dsn, redis_enabled=False)
    engine = create_async_engine(url, hide_parameters=True, connect_args={"timeout": 5})
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        before, qualification = await snapshot(factory, reports, cases=cases, profile=fixed_profile)
        if (
            before["corpus_sha256"] != identity["corpus_sha256"]
            or before["facts_sha256"] != plan["facts_sha256"]
            or before["migration"] != plan["migration"]
        ):
            raise ValueError("PostgreSQL migration, corpus or Facts differ from the frozen plan")
        output = args.output
        output.mkdir()
        save(
            output / "qualification.json",
            {
                "admission": admission,
                "manifest_sha256": manifest_sha,
                "plan_sha256": sha256(plan_raw).hexdigest(),
                "collector_code_sha256": tool_hashes,
                "snapshot": before,
                **qualification,
            },
        )
        if qualification["blockers"] and not provisional:
            raise ValueError("G2 roster failed read-only Fact qualification")
        if args.qualify_only:
            return
        for side in ("off", "on"):
            (output / side).mkdir()
        run_id = uuid4().hex
        tokens = {doc: token_hex(32) for doc in sorted({case.grant for case in cases})}
        registry = AccessRegistry(
            entries=[
                AccessEntry(
                    principal=f"g2-{run_id}-{doc}",
                    doc_ids=[doc],
                    token_sha256=sha256(token.encode()).hexdigest(),
                )
                for doc, token in tokens.items()
            ]
        )
        save(
            output / "collection.json",
            {
                "admission": admission,
                "run_id": run_id,
                "manifest_sha256": manifest_sha,
                "plan_sha256": sha256(plan_raw).hexdigest(),
                "collector_code_sha256": tool_hashes,
                "python": sys.version,
                "before": before,
                "switch": f"answer_synthesis.a_share_profile.{FEATURE}",
                "case_order": {case.key: case.order for case in cases},
            },
        )
        (output / "manifest.json").write_bytes(manifest_raw)
        (output / "plan.json").write_bytes(plan_raw)
        path = f"{config.app.api_prefix}/answers"
        statuses: Counter[str] = Counter()
        async with (
            answer_client(config, env, engine, factory, registry) as off,
            answer_client(enabled, env, engine, factory, registry) as on,
        ):
            clients = {"off": off, "on": on}
            for case in cases:
                for side in case.order:
                    status = await collect(
                        clients[side],
                        path,
                        case,
                        tokens[case.grant],
                        output / side / case.key,
                        config.http.request_timeout_s + 5,
                    )
                    statuses[str(status) if status is not None else "transport_error"] += 1
        after, _ = await snapshot(factory, reports)
        intact = (
            before == after
            and all(sha(ROOT / name) == digest for name, digest in tool_hashes.items())
            and files == candidate_files(candidate)
        )
        save(
            output / "integrity.json",
            {
                "intact": intact,
                "after": after,
                "http_attempts": sum(statuses.values()),
                "http_statuses": statuses,
                "model_calls_added": after["model_calls"] - before["model_calls"],
            },
        )
        if not intact:
            raise ValueError("application, runner or database changed during collection")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "manifest", "candidate", "requests", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--engineering", action="store_true")
    mode.add_argument("--signoff", type=Path)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument(
        "--qualify-only", action="store_true", help="Check the frozen roster without HTTP"
    )
    args = parser.parse_args()
    if bool(args.signoff) != bool(args.handoff):
        parser.error("--signoff and --handoff must be provided together")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
