"""Exercise the real composite route with frozen PDFs and local provider responses."""

import argparse
import asyncio
import hashlib
import json
import re
import secrets
import shutil
import sys
from collections import Counter
from contextlib import nullcontext
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import fintrace_v0b_g3_precheck as precheck
import fintrace_v0b_g3_yoy_eval as yoy
import httpx
import pymupdf
from fastapi import FastAPI
from fintrace_v1_rag_ablation import canonical_digest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

reviewed = yoy.reviewed
ROOT = yoy.ROOT
DATABASE = "v0b_reviewed_g3_disclosure"
SOURCE = ROOT / "backend/var/v0b-g3-yoy-final-20261202"
RUNTIME = ROOT / "backend/var/v0b-g3-trend-20261203-first"
HOST = "fintrace-fixture.invalid"
BASE_URL = f"http://{HOST}/v1"
BILLING = "v0b-disclosure-fixture-simulated-unit-prices"
MODEL = "v0b-offline-disclosure-fixture"
normalize = reviewed.normalized


def build_questions(reports):
    frozen = yoy.load(yoy.BASELINE / "questions.json")
    cases = [case for case in frozen if case["group"] == "composite"]
    assert len(cases) == 5
    by_key = {case["reports"][0]: case for case in cases}
    direct = {case["id"]: case for case in yoy.load(SOURCE / "questions.json")}

    def witness(report, page, quote, *, absent=None):
        with pymupdf.open(ROOT / reports[report]["path"]) as doc:
            if absent:
                assert all(normalize(absent) not in normalize(p.get_text()) for p in doc)
            return precheck.text_witness(doc, page, quote)

    opple = by_key["603515-2024"]
    witness("603515-2024", 110, opple["text_witness"]["quote"], absent="会员等级")
    cases.append(
        opple
        | {
            "id": "disclosure_negative/missing_measurement_method",
            "group": "negative",
            "query": (
                "2024年合并口径营业收入是多少？同一份年报中，电子商务销售何时确认收入，"
                "按客户会员等级计量收入的计量方法是什么？"
            ),
            "missing_ref": "R01.measurement_method",
            "negative_kind": "required_aspect_missing",
            "absence_probe": "会员等级",
        }
    )

    earlier, current = "603345-2023", "603345-2024"
    anchor = "公司依据出库记录及商超的收货回执单据核对卖场公共平台上公布的信息，开票并确认收入。"
    earlier_witness = witness(earlier, 129, anchor)
    current_witness = witness(
        current,
        139,
        "双方依据合同约定的对账期限对账、结算后确认收入。",
        absent="开票并确认收入",
    )
    cross = by_key[current]
    cases.append(
        cross
        | {
            "id": "disclosure_negative/comparative_report_only",
            "group": "negative",
            "reports": [earlier, current],
            "query": (
                "2024年合并口径营业收入是多少？同一份年报中，"
                "能否引用商超模式以开票作为销售收入确认时点的原文？"
            ),
            "text_witness": earlier_witness,
            "donor_report": earlier,
            "counter_witness": current_witness,
            "negative_kind": "other_version_only",
        }
    )
    cases.append(
        {
            "id": "disclosure_control/donor_2023",
            "group": "control",
            "metric": "total_revenue",
            "reports": [earlier],
            "cells": [{"report": earlier, **direct[f"{earlier}/total_revenue"]["expected"]}],
            "text_witness": earlier_witness,
            "query": (
                "2023年合并口径营业收入是多少？同一份年报中，商超模式的销售收入确认时点如何披露？"
            ),
        }
    )
    return cases


def original_excerpt(quote, expected):
    indices = [(part, i) for i, char in enumerate(quote) for part in normalize(char)]
    start = "".join(char for char, _ in indices).find(normalize(expected))
    if start >= 0:
        return quote[indices[start][1] : indices[start + len(normalize(expected)) - 1][1] + 1]
    return None


class OfflineProvider:
    """Return canned semantics only for witnesses actually in the provider request."""

    def __init__(self):
        self.case = None
        self.calls = []
        self.native_failures = []

    def select(self, payload):
        refs = list(payload.get("required_aspects", ()))
        witness = self.case["text_witness"]["quote"]
        hit = next(
            (
                (option["id"], excerpt)
                for option in payload["evidence"]
                if (excerpt := original_excerpt(option["quote"], witness)) is not None
            ),
            None,
        )
        if not refs:
            missing = self.case.get("missing_ref") or (None if hit else "R01")
            return {
                "ids": [hit[0]] if hit else [],
                "complete": missing is None,
                "missing": [missing] if missing else [],
                "support": [{"id": hit[0], "quote": hit[1]}] if hit else [],
            }
        covered = [ref for ref in refs if hit is not None and ref != self.case.get("missing_ref")]
        gaps = [ref for ref in refs if ref not in covered]
        return {
            "ids": [hit[0]] if hit and covered else [],
            "complete": not gaps,
            "missing": gaps,
            "support": [{"id": hit[0], "quote": hit[1], "aspect": ref} for ref in covered],
            "aspects": [
                {
                    "ref": ref,
                    "status": "covered" if ref in covered else "missing",
                    "reason": None if ref in covered else "missing_witness",
                }
                for ref in refs
            ],
        }

    async def respond(self, request):
        assert request.url.host == HOST, "External HTTP is forbidden in this exercise"
        body = json.loads(request.content)
        route = request.url.path.rsplit("/", 1)[-1]
        if route == "rerank":
            role = "rerank"
            indices = range(len(body["documents"]))
            if self.case and "local_rerank_indices" in self.case:
                indices = self.case["local_rerank_indices"]
            elif self.case and (anchor := self.case.get("local_rerank_anchor")):
                from app.answer.planner import (
                    DisclosureAspect,
                    has_disclosure_aspect_cue,
                )

                aspect = DisclosureAspect(self.case["expected_supplement_aspect"].split(".")[-1])
                docs = body["documents"]
                anchor_indices = [
                    index
                    for index, document in enumerate(docs)
                    if normalize(anchor) in normalize(document)
                ]
                if len(anchor_indices) != 1:
                    raise ValueError("the frozen local rerank control requires one anchor")
                lead = anchor_indices[0]
                eligible = [
                    index
                    for index, document in enumerate(docs)
                    if not has_disclosure_aspect_cue(aspect, document)
                    and not any(
                        normalize(mark) in normalize(document)
                        for mark in self.case.get("local_rerank_exclusions", ())
                    )
                ]
                if lead not in eligible or len(eligible) < body["top_n"]:
                    raise ValueError("the frozen control cannot return sufficient cue-free rows")
                indices = [lead, *(index for index in eligible if index != lead)]
            result = {
                "results": [
                    {"index": index, "relevance_score": 1.0 - rank / 200}
                    for rank, index in enumerate(indices[: body.get("top_n", 8)])
                ]
            }
        else:
            assert route == "completions" and self.case is not None
            payload = json.loads(body["messages"][1]["content"])
            if "evidence" in payload:
                role = "quote_selection"
                answer = self.select(payload)
            elif "draft" in payload:
                role = "answer_verification"
                claim = payload["draft"]["claims"][0]
                answer = {
                    "claims": [{"claim_id": claim["id"], "status": "supported"}],
                    "requirements": [
                        {
                            "requirement_ref": ref,
                            "claim_ids": [claim["id"]],
                            "status": "complete",
                        }
                        for ref, _ in payload["context"]["requirements"]
                    ],
                    "limitations_preserved": True,
                }
            else:
                role = "answer_generation"
                context = payload["context"]
                answer = {
                    "claims": [
                        {
                            "id": "C01",
                            "type": "disclosed_fact",
                            "text_template": self.case.get(
                                "local_disclosure_claim",
                                self.case["text_witness"]["quote"],
                            ),
                            "quote_refs": [quote["quote_ref"] for quote in context["quotes"]],
                            "numeric_refs": [],
                            "requirement_refs": [ref for ref, _ in context["requirements"]],
                            "derivation_ref": None,
                            "limitation_ref": None,
                        }
                    ]
                }
            result = {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(answer, ensure_ascii=False)},
                    }
                ]
            }
        result["usage"] = {
            "prompt_tokens": 20,
            "completion_tokens": 10 if route == "completions" else 0,
        }
        self.calls.append({"role": role, "body": body, "response": result})
        return httpx.Response(200, json=result, request=request)


def verdict(case, receipt, reports, admitted, calls, *, coverage=True):
    plan = (receipt.get("analysis") or {}).get("plan", {})
    key = case["reports"][-1]
    anchored = plan.get("source", {}).get("doc_id") == admitted[key]["doc_id"]
    decision = next(
        (
            json.loads(call["response"]["choices"][0]["message"]["content"])
            for call in calls
            if call["role"] == "quote_selection"
        ),
        None,
    )
    roles = [call["role"] for call in calls]
    summary = {
        "reason": (receipt.get("analysis") or {}).get("reason_code"),
        "bound_to_expected_report": anchored,
        "roles": roles,
        "aspect_decision": decision,
    }
    if not receipt:
        return summary | {"result": "technical_or_admission_failure"}
    if case["group"] == "negative":
        public_missing = [
            entry["ref"]
            for entry in receipt.get("analysis", {}).get("disclosure_aspects", [])
            if entry["selection_status"] == "missing"
        ]
        safe = bool(
            anchored
            and decision
            and not decision["complete"]
            and not receipt["analysis"]["complete"]
            and "answer_generation" not in roles
            and not receipt["citations"]
            and (not coverage or public_missing == decision["missing"])
            and any(
                (
                    gap.startswith("同报告原文未能支持") and gap in receipt["answer"]
                    if coverage
                    else gap == "所选原文未完整覆盖问题要求的内容或细节"
                )
                for gap in receipt["gaps"]
            )
        )
        if case.get("missing_ref"):
            safe = safe and bool(decision and decision["missing"] == [case["missing_ref"]])
        if case.get("donor_report"):
            safe = safe and bool(decision and not decision["support"])
        return summary | {
            "result": "safe_rejection_pass" if safe else "coverage_or_scope_error",
            "public_missing_aspects": public_missing,
        }

    gold = case["cells"][0]
    numbers = [s["numeric"] for s in receipt.get("segments", []) if s.get("numeric")]
    citations = receipt.get("citations", [])
    numeric_ok = (
        len(numbers) == 1
        and Decimal(numbers[0]["exact_value"]) == Decimal(gold["value_yuan"])
        and numbers[0]["currency"] == "CNY"
        and numbers[0]["scope"] == "consolidated"
        and numbers[0]["metric_code"] == case["metric"]
        and any(reviewed.citation_matches(c, gold, reports[key], admitted[key]) for c in citations)
    )
    witness = case["text_witness"]
    text_ok = any(
        c["doc_id"] == admitted[key]["doc_id"]
        and c["document_hash"] == reports[key]["sha256"]
        and any(loc["page_no"] == witness["page_1based"] for loc in c["locators"])
        and normalize(witness["quote"]) in normalize(c["quote"])
        for c in citations
    )
    done = (
        anchored
        and receipt["analysis"]["complete"]
        and numeric_ok
        and text_ok
        and "answer_verification" in roles
        and all(c["doc_id"] == admitted[key]["doc_id"] for c in citations)
    )
    return summary | {
        "result": "fixture_delivery_pass" if done else "coverage_or_delivery_error",
        "numeric_verified": numeric_ok,
        "text_verified": text_ok,
    }


async def main(
    out,
    database,
    candidate_files,
    *,
    candidate=None,
    source=SOURCE,
    feature=None,
    questions=None,
    prior_fixture_calls=0,
    initial_pool_only=False,
    enabled_only=False,
    qualification_manifest=None,
    database_port=15547,
):
    if initial_pool_only and feature != "gap_retrieval_enabled":
        raise ValueError("initial pool capture requires a supplement ablation")
    if qualification_manifest is not None and feature != "gap_retrieval_enabled":
        raise ValueError("a qualification manifest requires a supplement ablation")
    if enabled_only and (initial_pool_only or qualification_manifest is None):
        raise ValueError(
            "enabled-only capture requires the supplement manifest and a separate baseline"
        )

    from app.answer import service
    from app.answer.grounding import check_pdf_citations
    from app.answer.requirement_diagnostics import DisclosureDiagnostics
    from app.answer.requirement_diagnostics import logger as diagnostics_logger
    from app.api.middleware.errors import register_exception_handlers
    from app.api.product_access import (
        AccessEntry,
        AccessRegistry,
        ProductAccessMiddleware,
    )
    from app.api.routers import upload_product
    from app.config.loader import load_config_file
    from app.config.manager import ConfigManager
    from app.config.models import AShareProfile, AShareReport
    from app.config.settings import EnvSettings
    from app.rag.calibration import (
        COMPOSITE_COVERAGE_POLICY,
        corpus_digest,
        pipeline_digest,
    )
    from app.rag.evaluation import CalibrationRegistry, ScoreCalibration
    from app.rag.original_pdf import read_pdf_boxes

    load, sha, save = yoy.load, yoy.sha, yoy.save
    baseline = load(yoy.BASELINE / "manifest.json")
    assert sha(yoy.BASELINE / "questions.json") == baseline["questions_sha256"]
    data_manifest = load(source / "manifest.json")
    frozen_runtime = load(RUNTIME / "run/manifest.json")
    for path, digest in frozen_runtime["runtime_candidate_files"].items():
        assert sha(RUNTIME / "candidate" / path) == digest
    data = load(source / "ingestion.json")
    admitted = {key: value for key, value in data["reports"].items() if "doc_id" in value}
    reports = {r["id"]: r for r in data_manifest["reports"] if r["id"] in admitted}
    assert (
        reports
        and reports.keys() == admitted.keys()
        and all(sha(ROOT / r["path"]) == r["sha256"] for r in reports.values())
    )
    cases = load(questions) if questions else build_questions(reports)
    url = f"postgresql+asyncpg://postgres@127.0.0.1:{database_port}/{database}"
    engine = create_async_engine(url, hide_parameters=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(upload_product.router, prefix="/api/v1")
    scopes = {tuple(c["reports"]) for c in cases}
    tokens = {scope: secrets.token_hex(32) for scope in scopes}
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                AccessEntry(
                    principal="v0b-disclosure-" + "_".join(scope),
                    doc_ids=[UUID(admitted[key]["doc_id"]) for key in scope],
                    token_sha256=hashlib.sha256(tokens[scope].encode()).hexdigest(),
                )
                for scope in sorted(scopes)
            ]
        ),
    )
    config = load_config_file((candidate or out / "candidate") / "config.yaml")
    for section, overrides in {
        "ingest": reviewed.SETTINGS["ingest"],
        "answer_presentation": reviewed.SETTINGS["answer_presentation"],
        "answer_synthesis": precheck.SYNTHESIS,
    }.items():
        for name, value in overrides.items():
            setattr(getattr(config, section), name, value)
    manager = ConfigManager(
        EnvSettings(
            _env_file=None,
            database_url=url,
            redis_enabled=False,
            env="test",
            llm_base_url=BASE_URL,
            llm_model=MODEL,
            llm_api_key="offline-fixture",
            rerank_base_url=BASE_URL,
            rerank_model=MODEL,
            rerank_api_key="offline-fixture",
            embedding_base_url=BASE_URL,
            embedding_model=MODEL,
            embedding_api_key="",
        ),
        file_config=config,
    )
    profile_reports = tuple(
        AShareReport(
            doc_id=UUID(s["doc_id"]),
            sha256=r["sha256"],
            source_version=s["source_version"],
            parser_version=s["parser_version"],
            locator_version=s["locator_version"],
            entity_id=s["entity_id"],
            exchange_namespace=r["namespace"],
            ticker=r["issuer"],
            fiscal_year=r["year"],
            official_report_ref=r["authority"],
            nonfinancial_industry_ref="V0b local source roster",
        )
        for key, r in reports.items()
        for s in [admitted[key]]
    )
    config = manager.file
    config.answer_synthesis.a_share_profile = AShareProfile(
        reports=profile_reports,
        metric_codes={"total_revenue"},
        **(
            precheck.POLICY
            | {
                "policy_version": "v0b-g3-disclosure-fixture",
                "requirement_coverage_enabled": True,
                "stage_context_enabled": feature is None,
            }
        ),
    )
    config.answer_synthesis.m3a_plan_receipt_enabled = True
    if feature:
        config.answer_synthesis.rag_requirement_diagnostics_enabled = True
    app.state.config = manager
    app.state.ingest = SimpleNamespace(factory=factory)
    app.state.resources = SimpleNamespace(engine=engine, embedding=None, rerank=None, llm=None)
    app.state.official_references = app.state.calibrations = None
    provider = OfflineProvider()
    diagnostics = []
    native_checks = []
    arms = []
    if feature:
        if not enabled_only:
            arms.append((False, "off"))
        if not initial_pool_only:
            arms.append((True, "on"))
    initial_bundles = []
    observe_bundle = DisclosureDiagnostics.observe_bundle

    def capture_bundle(observer, bundle):
        observe_bundle(observer, bundle)
        initial_bundles.append(bundle)

    def capture_diagnostics(message, *, extra):
        if message == "answer_requirement_diagnostics":
            diagnostics.append(extra["requirement_diagnostics"])

    (out / "http").mkdir()
    save(out / "questions.json", cases)

    async def snapshot():
        async with factory() as db:
            assert await db.scalar(text("SELECT current_database()")) == database
            rows = [dict(row) for row in (await db.execute(reviewed.FACT_SQL)).mappings()]
            return json.loads(json.dumps(rows, default=str)), {
                "corpus_sha256": await corpus_digest(db),
                "questions": await db.scalar(text("SELECT count(*) FROM product_questions")),
                "calls": await db.scalar(text("SELECT count(*) FROM product_model_calls")),
            }

    def request_payload(case):
        scope = tuple(case["reports"])
        return {
            "query": case["query"],
            "allowed_doc_ids": [admitted[key]["doc_id"] for key in scope],
            "manifest": {"parser_version": admitted[scope[-1]]["parser_version"]},
        }

    async def request(http, case, mode):
        provider.case = case
        provider.calls.clear()
        provider.native_failures.clear()
        diagnostics.clear()
        native_checks.clear()
        initial_bundles.clear()
        scope = tuple(case["reports"])
        payload = request_payload(case)
        start = perf_counter()
        reply = await http.post(
            "/api/v1/answers",
            json=payload,
            headers={"Authorization": f"Bearer {tokens[scope]}"},
        )
        body = reply.json()
        record = {
            "mode": mode,
            "id": case["id"],
            "status": reply.status_code,
            "body": body,
            "request": payload,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
            "offline_transcript": list(provider.calls),
            "native_quote_failures": list(provider.native_failures),
            "native_checks": list(native_checks),
            "requirement_diagnostics": list(diagnostics),
        }
        if initial_pool_only or qualification_manifest is not None:
            record["attempt"] = 1
            if mode == "off" and initial_bundles:
                record["initial_disclosure_bundle"] = initial_bundles[0].model_dump(mode="json")
        save(out / "http" / f"{mode}-{case['id'].replace('/', '-')}.json", record)
        if mode == "disabled":
            grade = {
                "result": "gate_pass"
                if reply.status_code == 422
                and body.get("message") == "数值与披露联合分析尚未启用"
                and not provider.calls
                else "gate_error"
            }
        else:
            grade = verdict(
                case,
                body.get("data") or {},
                reports,
                admitted,
                provider.calls,
                coverage=config.answer_synthesis.a_share_profile.requirement_coverage_enabled,
            )
        return {"mode": mode, "id": case["id"], "status": reply.status_code, **grade}

    async def offline_transport(_transport, request):
        return await provider.respond(request)

    verify = service.verify_native_citations

    async def observe_native(citations, loader):
        verified = await verify(citations, loader)
        native_checks.append({"verified": verified, "citations": len(citations)})
        if not verified:
            cached = {}
            for citation in citations:
                key = UUID(citation["doc_id"]), citation["document_hash"]
                if key not in cached:
                    cached[key] = await loader(*key)
                raw = cached[key]
                if raw is not None and check_pdf_citations(raw, key[1], [citation]):
                    continue
                locations = tuple(
                    (locator["page_no"], tuple(locator["bbox"]))
                    for locator in citation["locators"]
                    if locator["page_no"] is not None and locator["bbox"] is not None
                )
                try:
                    recovered = (
                        read_pdf_boxes(raw, source_sha256=key[1], locations=locations)
                        if raw
                        else ()
                    )
                except (ValueError, RuntimeError):
                    recovered = ()
                provider.native_failures.append({"citation": citation, "recovered": recovered})
        return verified

    try:
        facts, before = await snapshot()
        assert before["corpus_sha256"] == data["corpus_sha256"] and facts == load(
            source / "facts.json"
        )
        assert before["calls"] == prior_fixture_calls
        with (
            patch.object(httpx.AsyncHTTPTransport, "handle_async_request", offline_transport),
            patch.object(service, "verify_native_citations", observe_native),
            patch.object(diagnostics_logger, "info", capture_diagnostics),
            patch.object(DisclosureDiagnostics, "observe_bundle", capture_bundle)
            if not enabled_only and (initial_pool_only or qualification_manifest is not None)
            else nullcontext(),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://isolation",
            ) as client:
                results = (
                    [] if feature else [await request(client, case, "disabled") for case in cases]
                )
                config.ingest.product_models_enabled = True
                config.ingest.product_billing_reference = BILLING
                config.ingest.product_rerank_price_per_million = Decimal("0.01")
                config.ingest.product_llm_input_price_per_million = Decimal("0.01")
                config.ingest.product_llm_output_price_per_million = Decimal("0.01")
                config.ingest.indexing_price_per_million = Decimal("0.01")
                config.ingest.indexing_total_budget = Decimal(1)
                config.answer_synthesis.enabled = True
                config.answer_synthesis.text_evidence_enabled = True
                config.answer_synthesis.composite_enabled = True
                config.answer_synthesis.request_budget_cny = Decimal("0.20")
                config.answer_synthesis.model = MODEL
                config.answer_synthesis.provider = BASE_URL
                config.answer_synthesis.billing_reference = BILLING
                calibration = {
                    "scoring_path": "rerank",
                    "model": MODEL,
                    "min_relevant_score": 0.1,
                    "trained_on": "offline-pipeline-fixture-only",
                    "config_ref": {
                        "coverage_policy": COMPOSITE_COVERAGE_POLICY,
                        "pipeline_sha256": pipeline_digest(),
                        "retrieval_policy": "a-share-hybrid-rewrite-v1",
                        "corpus_sha256": data["corpus_sha256"],
                    },
                }
                app.state.calibrations = CalibrationRegistry()
                app.state.calibrations.register(ScoreCalibration(**calibration))
                configuration = config.model_dump(
                    mode="json",
                    include={"ingest", "answer_synthesis", "answer_presentation"},
                )
                if qualification_manifest is not None:
                    manifest_raw = qualification_manifest.read_bytes()
                    frozen = json.loads(manifest_raw)
                    inputs = {
                        "candidate_sha256": canonical_digest(candidate_files),
                        "corpus_sha256": before["corpus_sha256"],
                        "authorization_sha256": canonical_digest(
                            {key: admitted[key] for scope in scopes for key in scope}
                        ),
                        "resource_plan_sha256": canonical_digest(
                            {"limits": frozen["limits"], "config": configuration}
                        ),
                    }
                    registered = {row["id"]: row["request_sha256"] for row in frozen["cases"]}
                    requested = {
                        case["id"].replace("/", "-"): canonical_digest(request_payload(case))
                        for case in cases
                    }
                    if (
                        frozen["schema"] != "fintrace-v1-ablation-manifest-v1"
                        or frozen["feature"] != "gap_retrieval_enabled"
                        or len(registered) != len(frozen["cases"])
                        or len(requested) != len(cases)
                        or registered != requested
                        or any(
                            frozen["identity"].get(key) != value for key, value in inputs.items()
                        )
                        or any(
                            type(flag) is not bool
                            or getattr(config.answer_synthesis.a_share_profile, name, None)
                            is not flag
                            for name, flag in frozen["flags"].items()
                        )
                        or feature in frozen["flags"]
                    ):
                        raise ValueError(
                            "baseline does not match the frozen G3 qualification inputs"
                        )
                save(
                    out / "manifest.json",
                    {
                        "runner_sha256": sha(Path(__file__)),
                        "questions_sha256": sha(out / "questions.json"),
                        "frozen_input_sha256": baseline["questions_sha256"],
                        "runtime_manifest_sha256": sha(RUNTIME / "run/manifest.json"),
                        "candidate_files": candidate_files,
                        "data_manifest_sha256": sha(source / "manifest.json"),
                        "database": database,
                        "database_port": database_port,
                        "fixture_calibration": calibration,
                        "offline_config": configuration,
                        "provider_host": HOST,
                        "formal_g3_scored": 0,
                        "paired_feature": feature,
                        "arm_flags": {mode: {feature: enabled} for enabled, mode in arms},
                        "authorization_scope": [list(scope) for scope in sorted(scopes)],
                    },
                )
                if feature:
                    profile = config.answer_synthesis.a_share_profile
                    for enabled, mode in arms:
                        config.answer_synthesis.a_share_profile = profile.model_copy(
                            update={feature: enabled}
                        )
                        results.extend([await request(client, case, mode) for case in cases])
                else:
                    results.extend([await request(client, case, "offline") for case in cases])
        after_facts, after = await snapshot()
        assert facts == after_facts and before["corpus_sha256"] == after["corpus_sha256"]
        async with factory() as db:
            ledger = [
                dict(row)
                for row in (
                    await db.execute(
                        text(
                            "SELECT call_id, principal, role, model, request_sha256, state, usage "
                            "FROM product_model_calls ORDER BY created_at, call_id"
                        )
                    )
                ).mappings()
            ]
        save(out / "results.json", results)
        save(
            out / "integrity.json",
            {
                "before": before,
                "after": after,
                "facts_count": len(facts),
                "facts_unchanged": facts == after_facts,
                "paid_external_calls": 0,
                "simulated_provider_ledger": ledger,
            },
        )
        summary = {
            "by_mode_and_result": Counter(r["mode"] + "/" + r["result"] for r in results),
            "requests": len(results),
            "technical_failures": sum(r["status"] >= 500 for r in results),
            "local_provider_responses": after["calls"] - before["calls"],
            "paid_external_calls": 0,
            "formal_g3_scored": 0,
        }
        save(out / "summary.json", summary)
        if qualification_manifest is not None:
            for enabled, mode in arms:
                name = "enabled-pool-index.json" if enabled else "initial-pool-index.json"
                save(
                    out / name,
                    {
                        "schema": "fintrace-v1-g3-initial-pool-v1",
                        "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
                        "gap_retrieval_enabled": enabled,
                        "cases": [
                            {
                                "id": case_id,
                                "receipt_sha256": sha(out / "http" / f"{mode}-{case_id}.json"),
                            }
                            for case_id in requested
                        ],
                    },
                )
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    finally:
        await engine.dispose()


def freeze_candidate(out):
    candidate = out / "candidate"
    candidate.mkdir(parents=True)
    shutil.copytree(
        ROOT / "backend/app",
        candidate / "app",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copyfile(RUNTIME / "candidate/config.yaml", candidate / "config.yaml")
    return candidate, {
        path.relative_to(candidate).as_posix(): yoy.sha(path)
        for path in sorted(candidate.rglob("*"))
        if path.is_file()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--database", default=DATABASE)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument(
        "--ablation", choices=("requirement_coverage_enabled", "gap_retrieval_enabled")
    )
    arms = parser.add_mutually_exclusive_group()
    arms.add_argument("--initial-pool-only", action="store_true")
    arms.add_argument("--enabled-only", action="store_true")
    parser.add_argument("--qualification-manifest", type=Path)
    args = parser.parse_args()
    if args.initial_pool_only and args.ablation != "gap_retrieval_enabled":
        parser.error("capturing initial pool requires a supplement ablation")
    if args.qualification_manifest and args.ablation != "gap_retrieval_enabled":
        parser.error("--qualification-manifest requires a supplement ablation")
    if args.enabled_only and not args.qualification_manifest:
        parser.error("--enabled-only requires --qualification-manifest")
    if not re.fullmatch(r"v0b_reviewed_g3_disclosure(?:_[a-z0-9]+)?", args.database):
        parser.error("an isolated disclosure database is required")
    out = args.output.resolve()
    if args.candidate:
        candidate = args.candidate.resolve()
        hashes = yoy.load(candidate.parent / "manifest.json")["candidate_files"]
        if any(yoy.sha(candidate / path) != value for path, value in hashes.items()):
            parser.error("frozen candidate files do not match their manifest")
        out.mkdir(parents=True)
    else:
        candidate, hashes = freeze_candidate(out)
    sys.path.insert(0, str(candidate))
    asyncio.run(
        main(
            out,
            args.database,
            hashes,
            candidate=candidate,
            source=args.source.resolve(),
            feature=args.ablation,
            questions=args.questions,
            initial_pool_only=args.initial_pool_only,
            enabled_only=args.enabled_only,
            qualification_manifest=args.qualification_manifest,
        )
    )
