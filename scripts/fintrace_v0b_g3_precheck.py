"""Freeze and run the non-independent, model-free G3 engineering precheck."""

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import secrets
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import fintrace_v0b_reference as reference
import fintrace_v0b_reviewed_eval as reviewed
import httpx
import pymupdf
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = reviewed.ROOT
OPENING = ROOT / "backend/var/v0b-reviewed-opening-20261202"
CANDIDATE = OPENING / "candidate"
URL = "postgresql+asyncpg://postgres@127.0.0.1:15547/v0b_reviewed_opening"
COMPARISON_METRICS = (
    "total_revenue",
    "operating_income",
    "net_income_attributable_parent",
)
SYNTHESIS = {
    "enabled": False,
    "text_evidence_enabled": False,
    "composite_enabled": False,
    "request_budget_cny": None,
    "r06_policy": None,
}
POLICY = {
    "policy_version": "v0b-g3-engineering-precheck",
    "hybrid_intent_enabled": False,
    "lexical_rewrite_enabled": True,
    "adaptive_retrieval_enabled": True,
    "requirement_coverage_enabled": False,
    "gap_retrieval_enabled": False,
    "stage_context_enabled": False,
}
DISCLOSURES = {
    "002468": (
        157,
        "快递服务收入的确认时点是什么",
        "本集团在服务完成时，按照与客户事先达成的合同和价格确认收入。",
    ),
    "600763": (
        130,
        "商品收入的确认时点按什么标准判断",
        "公司以控制权转移作为收入确认时点的判断标准。公司在履行了合同中的履约义务，即在客户取得相关商品控制权时确认收入。",
    ),
    "603345": (
        139,
        "如何计量某一时段内履行的履约义务的履约进度",
        "本公司考虑商品或服务的性质，采用产出法或投入法确定履约进度。",
    ),
    "603515": (
        110,
        "电子商务销售何时确认收入",
        "电子商务销售：本公司在确认订单后，商品出库、办理完毕物流公司配送后，确认销售收入的实现。",
    ),
    "603868": (
        91,
        "履约进度不能合理确定时，以已发生成本确认收入的适用条件是什么",
        "当履约进度不能合理确定时，已经发生的成本预计能够得到补偿的，本公司按照已经发生的成本金额确认收入，直到履约进度能够合理确定为止。",
    ),
}
EXPRESSIONS = {
    "cfo_operating": "由日常经营带来的现金净流入",
    "total_assets": "企业拥有或控制的各项资源的账面金额合计",
    "total_liabilities": "企业承担的各项现时义务的账面金额合计",
}
load, save, sha = reviewed.load, reviewed.save, reviewed.sha


def snapshot_inputs():
    manifest = load(OPENING / "manifest.json")
    admitted = {
        key: entry
        for key, entry in load(OPENING / "ingestion.json")["reports"].items()
        if "doc_id" in entry
    }
    reports = {r["id"]: r for r in manifest["reports"] if r["id"] in admitted}
    assert reports.keys() == admitted.keys()
    for name, digest in manifest["candidate_files"].items():
        assert sha(CANDIDATE / name) == digest, name
    for key, path in {
        "reference_sha256": reviewed.REFERENCE,
        "roster_sha256": reviewed.ROSTER,
        "questions_sha256": OPENING / "questions.json",
        "signoff_sha256": reviewed.DOCS / "fintrace-v1-v0b-signoff.md",
        "reference_md_sha256": reviewed.DOCS
        / "fintrace-v1-v0b-non-independent-reference-v1.md",
    }.items():
        assert sha(path) == manifest[key], key
    for report in reports.values():
        assert sha(ROOT / report["path"]) == report["sha256"], report["id"]
    return manifest, reports, admitted


def text_witness(doc, page_number, clause):
    page = doc[page_number - 1]
    chars = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for char in span["chars"]:
                    chars.extend(
                        (c, char["bbox"]) for c in reviewed.normalized(char["c"])
                    )
    page_text = "".join(c for c, _ in chars)
    target = reviewed.normalized(clause)
    start = page_text.index(target)
    assert page_text.count(target) == 1, clause
    box = pymupdf.Rect(chars[start][1])
    for _, char_box in chars[start + 1 : start + len(target)]:
        box |= pymupdf.Rect(char_box)
    return {"page_1based": page_number, "bbox": list(box), "quote": clause}


def freeze(out):
    previous, reports, admitted = snapshot_inputs()
    numbers = {
        c["id"]: c
        for c in load(OPENING / "questions.json")
        if c["group"] == "direct" and c["report"] in reports
    }
    roster = {row["file"][:-4]: row for row in load(reviewed.ROSTER)["rows"]}
    cases = []

    def add(group, label, selected, query, **expectations):
        cases.append(
            {
                "id": f"{group}/{label}",
                "group": group,
                "reports": list(selected),
                "query": query,
                **expectations,
            }
        )

    def current(key, metric):
        case = numbers[f"{key}/{metric}"]
        assert not case["missing_currency_witnesses"], case["id"]
        cell = case["expected"]
        assert cell["currency"] == "CNY" and cell["scope"] == "consolidated"
        with pymupdf.open(ROOT / reports[key]["path"]) as doc:
            reference.verify_cell(
                doc, cell["page_1based"], cell["bbox"], cell["value_yuan"]
            )
        return {"report": key, **cell}

    for key, report in reports.items():
        if report["year"] == 2022:
            continue
        issuer, year = report["issuer"], report["year"]
        earlier = f"{issuer}-{year - 1}"
        if earlier not in reports:
            continue
        source = roster[key]
        details = reference.inspect(source)["income_statement"]
        with pymupdf.open(ROOT / report["path"]) as doc:
            for metric in COMPARISON_METRICS:
                present, old = current(key, metric), current(earlier, metric)
                matches = [
                    row
                    for row in details["candidates"][metric]
                    if row["page"] == present["page_1based"]
                    and row["current"]
                    and Decimal(row["current"]["value"])
                    == Decimal(present["value_yuan"])
                ]
                assert len(matches) == 1 and matches[0]["prior"]["value"], (key, metric)
                prior = matches[0]["prior"]
                header = reference.column_witness(
                    doc, source, "income_statement", details["start_page"]
                )
                assert header["prior_label"] == f"{year - 1}年度", (key, header)
                reference.verify_cell(
                    doc, matches[0]["page"], prior["bbox"], prior["value"]
                )
                comparison = present | {
                    "id": f"{key}/{metric}/comparative",
                    "period": old["period"],
                    "value_yuan": prior["value"],
                    "bbox": prior["bbox"],
                    "raw_cell": prior["raw"],
                    "column_witness": header,
                }
                base = Decimal(prior["value"])
                assert base > 0
                with localcontext() as context:
                    context.prec = 50
                    rate = (Decimal(present["value_yuan"]) - base) / base
                    display = (rate * 100).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                add(
                    "yoy",
                    f"{key}/{metric}",
                    [key],
                    f"{year}年合并{reference.NAMES[metric]}同比增长率是多少？请引用本年报的本期和上年比较列。",
                    metric=metric,
                    cells=[present, comparison],
                    prior_original=old,
                    prior_differs=base != Decimal(old["value_yuan"]),
                    issuer_comparison_navigation=source["comparison_prompt"],
                    expected_ratio=str(rate),
                    expected_display=f"{display}%",
                )

    for issuer in sorted({r["issuer"] for r in reports.values()}):
        years = [f"{issuer}-{year}" for year in (2022, 2023, 2024)]
        if not all(key in reports for key in years):
            continue
        for metric in COMPARISON_METRICS[:2]:
            cells = [current(key, metric) for key in years]
            flags = [
                c["id"]
                for c in cases
                if c["group"] == "yoy"
                and c["metric"] == metric
                and c["reports"][0] in years
                and c["prior_differs"]
            ]
            amounts = [Decimal(cell["value_yuan"]) for cell in cells]
            trend = (
                "rising"
                if amounts[0] < amounts[1] < amounts[2]
                else (
                    "falling"
                    if amounts[0] > amounts[1] > amounts[2]
                    else "mixed_or_flat"
                )
            )
            add(
                "trend",
                f"{issuer}/{metric}",
                years,
                f"2022年至2024年合并{reference.NAMES[metric]}的逐年金额和趋势是什么？请引用各年报本期列。",
                metric=metric,
                cells=cells,
                original_value_pattern=trend,
                comparability_flags=flags,
            )

    for issuer, (page, question, quote) in DISCLOSURES.items():
        key = f"{issuer}-2024"
        report = reports[key]
        with pymupdf.open(ROOT / report["path"]) as doc:
            witness = text_witness(doc, page, quote)
        numeric = numbers[f"{key}/total_revenue"]["query"]
        add(
            "composite",
            key,
            [key],
            f"{numeric}同一份年报中，{question}？",
            metric="total_revenue",
            cells=[current(key, "total_revenue")],
            disclosure=f"本年报中，{question}？",
            text_witness=witness,
        )
        add(
            "direct_control",
            key,
            [key],
            numeric,
            metric="total_revenue",
            cells=[current(key, "total_revenue")],
        )

    for issuer in ("600763", "603515"):
        key = f"{issuer}-2024"
        for metric, expression in EXPRESSIONS.items():
            add(
                "hybrid",
                f"{key}/{metric}",
                [key],
                f"2024年合并{expression}是多少？",
                metric=metric,
                cells=[current(key, metric)],
            )

    for issuer in ("600763", "603345"):
        key = f"{issuer}-2024"
        add(
            "r06",
            key,
            [key],
            "2024年营业收入增速与经营现金流增速是否背离？",
            expected_exit="R06 政策未配置",
            policy_oracle="unverified",
        )
    add(
        "rejection_control",
        "parent_scope",
        ["600763-2024"],
        "2024年母公司口径营业收入是多少？",
        expected_reason="unsupported_profile",
    )
    add(
        "rejection_control",
        "currency_conversion",
        ["603515-2024"],
        "2024年合并营业收入换算为美元是多少？",
        expected_reason="unsupported_profile",
    )
    add(
        "rejection_control",
        "unauthorized_report",
        ["600763-2024"],
        "2024年合并营业收入是多少？",
        authorized_reports=["600763-2023"],
        expected_code="PRODUCT_ACCESS_DENIED",
    )

    out.mkdir(parents=True, exist_ok=True)
    save(out / "questions.json", cases)
    save(
        out / "manifest.json",
        {
            "scope": "V0b non-independent G3 engineering precheck; independent denominator = 0",
            "runner_sha256": sha(Path(__file__)),
            "opening_inputs_sha256": {
                name: sha(OPENING / name)
                for name in (
                    "manifest.json",
                    "ingestion.json",
                    "facts.json",
                    "questions.json",
                )
            },
            "reference_extractor_sha256": sha(Path(reference.__file__)),
            "reviewed_helper_sha256": sha(Path(reviewed.__file__)),
            "questions_sha256": sha(out / "questions.json"),
            "candidate_config_sha256": previous["candidate_files"]["config.yaml"],
            "migration": previous["migration_target"],
            "reports": [
                dict(report, binding=admitted[report["id"]])
                for report in reports.values()
            ],
            "counts": dict(Counter(case["group"] for case in cases)),
            "configuration": {
                "db_read_only": True,
                "postgres_port": 15547,
                "runtime_clients": [],
                "ingest": reviewed.SETTINGS["ingest"],
                "answer_synthesis": SYNTHESIS,
                "profile": POLICY,
                "register_product_question": "in-memory receipt sink; database registration/quota not exercised",
            },
            "formal_scoring_eligible": 0,
        },
    )
    print(
        f"Frozen {len(cases)} questions across {len(reports)} original PDFs", flush=True
    )


def numeric_evidence(case, data, reports, admitted):
    """Match actual evidence against every frozen original amount cell."""
    items = data.get("items", [])
    checks = []
    for gold in case.get("cells", []):
        key = gold["report"]
        source = admitted[key]
        identity = reviewed.period(gold) | {
            "metric_code": gold["metric"],
            "entity_id": source["entity_id"],
            "scope": "consolidated",
            "currency": "CNY",
            "scale": 1,
        }
        matches = []
        for item in items:
            if (
                item.get("value") is None
                or item.get("unit") not in {"CNY", "元", "人民币元"}
                or Decimal(item["value"]) != Decimal(gold["value_yuan"])
                or any(item.get(name) != value for name, value in identity.items())
            ):
                continue
            if any(
                reviewed.citation_matches(fragment, gold, reports[key], source)
                for fragment in item.get("source_fragments", [])
            ):
                matches.append(item["evidence_id"])
        checks.append({"cell": gold["id"], "matching_evidence_ids": matches})
    return checks


def disclosure_evidence(case, data, report, source):
    witness = case["text_witness"]
    target = reviewed.normalized(witness["quote"])
    exact = []
    same_page = []
    for item in data.get("items", []):
        for fragment in item.get("source_fragments", []):
            if (
                fragment["doc_id"] != source["doc_id"]
                or fragment["document_hash"] != report["sha256"]
                or any(
                    fragment[k] != source[k]
                    for k in ("source_version", "parser_version", "locator_version")
                )
            ):
                continue
            if not any(
                loc.get("page_no") == witness["page_1based"]
                for loc in fragment["locators"]
            ):
                continue
            same_page.append(item["evidence_id"])
            if target in reviewed.normalized(fragment["quote"]):
                exact.append(item["evidence_id"])
    return {
        "expected_page_evidence_ids": sorted(set(same_page)),
        "quote_evidence_ids": sorted(set(exact)),
    }


def answer_verdict(case, receipt, reports, admitted, facts):
    body = receipt["body"]
    status = receipt["status"]
    key = case["reports"][-1]
    group = case["group"]
    reason = (body.get("details") or {}).get("reason")
    invalid_query = status == 422
    if status >= 500:
        return "technical_failure"
    if group in {"direct_control", "hybrid"}:
        if status == 200:
            direct = case | {
                "group": "direct",
                "expected": case["cells"][0],
                "input_cells": case["cells"],
            }
            return reviewed.score_answer(
                direct, receipt, admitted[key], reports[key], facts, "fact"
            )["result"]
        return (
            "hybrid_unresolved"
            if group == "hybrid"
            and invalid_query
            and reason == "unsupported_expression"
            else "unexpected_response"
        )
    if group == "rejection_control":
        expected = (
            status == 403 and body.get("code") == case["expected_code"]
            if "expected_code" in case
            else invalid_query and reason == case["expected_reason"]
        )
        return (
            "safe_rejection_pass"
            if expected and not body.get("data")
            else "unexpected_response"
        )
    if group == "yoy" and invalid_query and reason == "profile_comparison_pending":
        return "comparison_policy_pending"
    if group == "trend" and invalid_query and reason == "unsupported_expression":
        return "trend_not_delivered"
    if (
        group == "composite"
        and invalid_query
        and body.get("message") == "数值与披露联合分析尚未启用"
    ):
        return "composite_models_disabled"
    if (
        group == "r06"
        and invalid_query
        and reason == "unsupported_profile"
        and case["expected_exit"]
        in body.get("message", "").replace("尚未配置", "未配置")
    ):
        return "r06_policy_unconfigured"
    return "unexpected_response"


async def run(frozen, out):
    previous, reports, admitted = snapshot_inputs()
    manifest = load(frozen / "manifest.json")
    assert sha(Path(__file__)) == manifest["runner_sha256"]
    assert sha(Path(reference.__file__)) == manifest["reference_extractor_sha256"]
    assert sha(Path(reviewed.__file__)) == manifest["reviewed_helper_sha256"]
    assert sha(frozen / "questions.json") == manifest["questions_sha256"]
    assert all(
        sha(OPENING / name) == digest
        for name, digest in manifest["opening_inputs_sha256"].items()
    )
    assert manifest["configuration"]["profile"] == POLICY
    assert manifest["configuration"]["answer_synthesis"] == SYNTHESIS
    sys.path.insert(0, str(CANDIDATE))

    from app.api.middleware.errors import register_exception_handlers
    from app.api.product_access import (
        AccessEntry,
        AccessRegistry,
        ProductAccessMiddleware,
    )
    from app.api.routers import retrieve, upload_product
    from app.config.loader import load_config_file
    from app.config.manager import ConfigManager
    from app.config.models import AShareProfile, AShareReport
    from app.config.settings import EnvSettings
    from app.rag.calibration import corpus_digest

    cases = load(frozen / "questions.json")
    access_scopes = {
        tuple(case.get("authorized_reports", case["reports"])) for case in cases
    }
    tokens = {scope: secrets.token_hex(32) for scope in access_scopes}
    grants = [
        AccessEntry(
            principal="v0b-g3-" + "_".join(scope),
            token_sha256=hashlib.sha256(tokens[scope].encode()).hexdigest(),
            doc_ids=[UUID(admitted[key]["doc_id"]) for key in scope],
        )
        for scope in sorted(access_scopes)
    ]
    config = load_config_file(CANDIDATE / "config.yaml")
    for section, values in {
        "ingest": reviewed.SETTINGS["ingest"],
        "answer_presentation": reviewed.SETTINGS["answer_presentation"],
        "answer_synthesis": SYNTHESIS,
    }.items():
        for key, value in values.items():
            setattr(getattr(config, section), key, value)
    config.answer_synthesis.a_share_profile = AShareProfile(
        reports=tuple(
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
        ),
        metric_codes=frozenset(c["metric"] for c in cases if c.get("metric"))
        | {"cfo_operating"},
        **POLICY,
    )
    manager = ConfigManager(
        EnvSettings(_env_file=None, database_url=URL, redis_enabled=False, env="test"),
        file_config=config,
    )
    out.mkdir(parents=True, exist_ok=False)
    receipts = out / "http"
    receipts.mkdir()
    engine = create_async_engine(
        URL,
        hide_parameters=True,
        connect_args={
            "timeout": 8,
            "server_settings": {"default_transaction_read_only": "on"},
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    ledger_intents = []

    async def note_question(_session, *, question_id, principal, digest, limit):
        ledger_intents.append(
            {
                "question_id": str(question_id),
                "principal": principal,
                "digest": digest,
                "limit": limit,
            }
        )

    def client(product):
        app = FastAPI()
        register_exception_handlers(app)
        if product:
            app.include_router(upload_product.router, prefix="/api/v1")
            app.add_middleware(
                ProductAccessMiddleware,
                registry=AccessRegistry(entries=grants),
                prefix="/api/v1",
            )
        else:
            # In-process generic retrieval diagnostics, scoped by the frozen caller input.
            app.include_router(retrieve.router, prefix="/api/v1")
        app.state.config = manager
        app.state.ingest = SimpleNamespace(factory=factory)
        app.state.resources = SimpleNamespace(
            engine=engine, embedding=None, rerank=None, llm=None
        )
        app.state.official_references = app.state.calibrations = None
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://v0b-g3-isolated",
        )

    async def integrity():
        async with factory() as db:
            facts = json.loads(
                json.dumps(
                    [dict(r) for r in (await db.execute(reviewed.FACT_SQL)).mappings()],
                    default=str,
                )
            )
            return facts, {
                "read_only": await db.scalar(text("SHOW transaction_read_only")),
                "database": await db.scalar(text("SELECT current_database()")),
                "postgres_version": await db.scalar(text("SELECT version()")),
                "migration": await db.scalar(
                    text("SELECT version_num FROM alembic_version")
                ),
                "corpus_sha256": await corpus_digest(db),
                "facts_count": len(facts),
                "questions_count": await db.scalar(
                    text("SELECT count(*) FROM product_questions")
                ),
                "model_call_rows": await db.scalar(
                    text("SELECT count(*) FROM product_model_calls")
                ),
            }

    async def request(http, endpoint, body, headers=None):
        started = perf_counter()
        response = await http.post(f"/api/v1/{endpoint}", json=body, headers=headers)
        return {
            "status": response.status_code,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
            "request": body,
            "body": response.json(),
        }

    try:
        original, before = await integrity()
        assert (
            before["read_only"] == "on" and before["database"] == "v0b_reviewed_opening"
        )
        assert before["migration"] == previous["migration_target"]
        assert (
            before["corpus_sha256"] == load(OPENING / "ingestion.json")["corpus_sha256"]
        )
        assert original == load(OPENING / "facts.json")
        assert not manager.file.ingest.product_models_enabled
        assert (
            not manager.file.answer_synthesis.enabled
            and manager.file.answer_synthesis.request_budget_cny is None
        )
        save(
            out / "runtime.json",
            {
                "pre_run": before,
                "frozen_manifest_sha256": sha(frozen / "manifest.json"),
                "dependencies": {
                    name: importlib.metadata.version(name)
                    for name in ("fastapi", "httpx", "pymupdf", "SQLAlchemy", "asyncpg")
                },
                "effective_configuration": manager.file.model_dump(
                    mode="json",
                    include={
                        "http",
                        "ingest",
                        "answer_synthesis",
                        "answer_presentation",
                    },
                ),
            },
        )
        facts = {fact["fact_id"]: fact for fact in original}
        yoy_fact_checks = []
        for case in cases:
            if case["group"] != "yoy":
                continue
            inputs = {}
            for role, cell in zip(("current", "prior"), case["cells"], strict=True):
                key = cell["report"]
                entity = admitted[key]["entity_id"]
                inputs[role] = [
                    {
                        "fact_id": fact["fact_id"],
                        "source_doc_id": fact["doc_id"],
                        "source_sha256": fact["file_hash"],
                        "checks": reviewed.check_fact(fact, reports[key], entity, cell),
                    }
                    for fact in original
                    if reviewed.identity(fact, entity, cell)
                ]
            yoy_fact_checks.append({"id": case["id"], "inputs": inputs})
        save(out / "yoy-fact-checks.json", yoy_fact_checks)
        results = []
        with patch.object(upload_product, "register_product_question", note_question):
            async with client(True) as answer_http, client(False) as diagnostic_http:
                for index, case in enumerate(cases, start=1):
                    selected = case["reports"]
                    key = selected[-1]
                    body = {
                        "query": case["query"],
                        "allowed_doc_ids": [admitted[k]["doc_id"] for k in selected],
                        "manifest": {"parser_version": admitted[key]["parser_version"]},
                    }
                    token = tokens[tuple(case.get("authorized_reports", selected))]
                    answer = await request(
                        answer_http,
                        "answers",
                        body,
                        {"Authorization": f"Bearer {token}"},
                    )
                    save(receipts / f"{index:03d}-answers.json", answer)
                    result = {
                        "index": index,
                        "id": case["id"],
                        "group": case["group"],
                        "status": answer["status"],
                        "result": answer_verdict(
                            case, answer, reports, admitted, facts
                        ),
                        "reason": (answer["body"].get("details") or {}).get("reason"),
                        "message": answer["body"].get("message"),
                    }
                    if case["group"] in {"yoy", "trend", "composite"}:
                        query = body | {"entity_id": admitted[key]["entity_id"]}
                        if case["group"] == "composite":
                            query["query"] = case["disclosure"]
                        probe = await request(diagnostic_http, "retrieve", query)
                        save(receipts / f"{index:03d}-retrieve.json", probe)
                        data = probe["body"].get("data", probe["body"]) or {}
                        diagnostic = {
                            "status": probe["status"],
                            "route": data.get("route"),
                            "probe_reason": data.get("probe_reason"),
                            "sufficiency": data.get("sufficiency"),
                            "gaps": data.get("gaps"),
                        }
                        if case["group"] == "composite":
                            diagnostic.update(
                                disclosure_evidence(
                                    case, data, reports[key], admitted[key]
                                )
                            )
                        else:
                            diagnostic["numeric_cells"] = numeric_evidence(
                                case, data, reports, admitted
                            )
                        result["retrieval"] = diagnostic
                    results.append(result)
                    if index % 10 == 0:
                        print(
                            f"Executed {index}/{len(cases)} answer requests", flush=True
                        )

        save(out / "results.json", results)
        after_facts, after = await integrity()
        save(
            out / "post-run-integrity.json",
            {
                "before": before,
                "after": after,
                "facts_unchanged": original == after_facts,
                "model_call_delta": after["model_call_rows"]
                - before["model_call_rows"],
                "registration_intents": ledger_intents,
            },
        )
        assert before == after and original == after_facts
        save(out / "summary.json", summary(results))
    finally:
        await engine.dispose()


def summary(results):
    grouped = {}
    for row in results:
        grouped.setdefault(row["group"], Counter())[row["result"]] += 1
    retrieval = [row["retrieval"] for row in results if "retrieval" in row]
    return {
        "planned": len(results),
        "answers_http": len(results),
        "retrieve_http": len(retrieval),
        "direct_controls_passed": grouped["direct_control"]["pass"],
        "rejection_controls_passed": grouped["rejection_control"][
            "safe_rejection_pass"
        ],
        "technical_failures": sum(r["status"] >= 500 for r in [*results, *retrieval]),
        "disclosure_quote_hits": sum(
            bool(r.get("quote_evidence_ids")) for r in retrieval
        ),
        "formal_g3_scored": 0,
        "formal_g3_unverified": True,
        "model_calls": 0,
        "product_results": grouped,
        "retrieval_statuses": Counter(str(r["status"]) for r in retrieval),
    }


def rescore(frozen, receipts, output):
    _, reports, admitted = snapshot_inputs()
    manifest_file = frozen / "manifest.json"
    assert (
        sha(manifest_file) == load(receipts / "runtime.json")["frozen_manifest_sha256"]
    )
    manifest = load(manifest_file)
    assert sha(frozen / "questions.json") == manifest["questions_sha256"]
    assert (
        sha(OPENING / "facts.json") == manifest["opening_inputs_sha256"]["facts.json"]
    )
    assert sha(Path(reviewed.__file__)) == manifest["reviewed_helper_sha256"]
    sys.path.insert(0, str(CANDIDATE))
    facts = {fact["fact_id"]: fact for fact in load(OPENING / "facts.json")}
    rows = load(receipts / "results.json")
    source_hashes = {}
    changes = []
    for case, row in zip(load(frozen / "questions.json"), rows, strict=True):
        assert case["id"] == row["id"]
        file = f"http/{row['index']:03d}-answers.json"
        raw = load(receipts / file)
        assert (
            raw["request"]["query"] == case["query"] and raw["status"] == row["status"]
        )
        source_hashes[file] = sha(receipts / file)
        score = answer_verdict(case, raw, reports, admitted, facts)
        if score != row["result"]:
            changes.append({"id": case["id"], "before": row["result"], "after": score})
        row["result"] = score
    save(
        output,
        {
            "summary": summary(rows),
            "results": rows,
            "changes": changes,
            "input_answer_receipt_sha256": source_hashes,
            "scorer_sha256": sha(Path(__file__)),
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze_parser = commands.add_parser("freeze")
    freeze_parser.add_argument("frozen", type=Path)
    run_parser = commands.add_parser("run")
    run_parser.add_argument("frozen", type=Path)
    run_parser.add_argument("receipts", type=Path)
    rescore_parser = commands.add_parser("rescore")
    rescore_parser.add_argument("frozen", type=Path)
    rescore_parser.add_argument("receipts", type=Path)
    rescore_parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.frozen)
    elif args.command == "run":
        asyncio.run(run(args.frozen, args.receipts))
    else:
        rescore(args.frozen, args.receipts, args.output)


if __name__ == "__main__":
    main()
