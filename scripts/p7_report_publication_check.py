"""Exercise P7 publication using the reviewed Flyco fixture and new Runs only."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import certifi
import httpx
import uvicorn
import yaml
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException
from p7_empty_library_check import (
    ROOT,
    add_local_writer,
    local_certificate,
    save,
    start,
    wait_http,
)
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

SHA = "e4e1e2a96d983227c8aa58c81a604ffe7dbdfa2dc893a1d5e65159bbc4dfae54"
MODEL = "gpt-5.4-mini-2026-03-17"
TOKENFLUX_MODEL = "deepseek-flash"
TOKENFLUX_BASE = "https://tokenflux.dev/v1"
SMOKE_KEY_ENV = "FINTRACE_PUBLICATION_SMOKE_PROVIDER_KEY"
INPUT_LIMIT = 22000
OUTPUT_LIMIT = 8000
MAX_COST = Decimal("0.0525")
RECEIPT_VERSION = "p7-publication-candidate-v1"
SCRIPT = Path(__file__).resolve()
CASE_SCRIPTS = (
    "scripts/p7_empty_library_check.py",
    "scripts/p7_empty_library_browser.mjs",
)
REPLAY_SCRIPTS = (
    "scripts/p7_report_direction_replay.py",
    "scripts/p7_report_original_repair.py",
)
CASES = {
    "wrong-amount": "正文数值缺少对应引用",
    "false-risk-free": "正文把未触发或未评估写成无风险",
    "missing-section": "Tuple should have at least 6 items after validation, not 5",
    "valid": None,
}
PACK_FIELDS = {
    "task",
    "subject",
    "report_status",
    "scope",
    "currency",
    "periods",
    "documents",
    "sections",
    "claims",
    "metrics",
    "rules",
    "findings",
    "hypotheses",
    "gaps",
    "input_gaps",
    "limitations",
}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_candidate(*, tokenflux=False, local_worktree=False, repair_replay=False):
    paths = (
        "backend",
        "frontend",
        *CASE_SCRIPTS,
        "scripts/p7_same_origin_proxy.py",
        "scripts/fixtures/p7_annual_cold_reference.json",
    )
    paths += (SCRIPT.relative_to(ROOT).as_posix(),)
    if repair_replay and not local_worktree:
        paths += REPLAY_SCRIPTS
    pending = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", *paths],
        cwd=ROOT,
    )
    if pending and not local_worktree:
        raise ValueError(
            "Commit the publication candidate before producing or using its receipt"
        )
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    identity = {
        "commit": head,
        "script_sha256": digest(SCRIPT),
        **({"provider": "tokenflux"} if tokenflux else {}),
        "fixture_script_sha256": {name: digest(ROOT / name) for name in CASE_SCRIPTS},
    }
    if repair_replay:
        identity["repair_script_sha256"] = {
            name: digest(ROOT / name) for name in REPLAY_SCRIPTS
        }
    if local_worktree:
        untracked = subprocess.check_output(
            ["git", "ls-files", "--others", "--exclude-standard", "--", *paths],
            cwd=ROOT,
        )
        if untracked:
            raise ValueError(
                "Untracked application files cannot be included in this local matrix"
            )
        diff = subprocess.check_output(
            ["git", "diff", "--binary", "HEAD", "--", *paths], cwd=ROOT
        )
        identity["local_worktree_diff_sha256"] = hashlib.sha256(diff).hexdigest()
    return identity


def reviewed_fixture(path):
    receipt = read(path / "source-review.json")
    approved = receipt["approved_report"]
    original = path / "private/reviewed-config.yaml"
    connection = make_url(read(path / "private/server.json")["database_url"])
    if (
        connection.host != "127.0.0.1"
        or not re.fullmatch(r"fintrace_cold_[a-f0-9]{12}", connection.database or "")
        or connection.database != receipt["database"]
        or connection.query
        or receipt["schema_version"] != "p7-annual-source-review-v1"
        or approved["sha256"] != SHA
        or (approved["ticker"], approved["fiscal_year"], approved["source_version"])
        != ("603868", 2024, 1)
        or digest(original) != receipt["config_sha256"]
    ):
        raise ValueError(
            "Expected the reviewed Flyco source and its isolated loopback database"
        )
    config = yaml.safe_load(original.read_bytes())
    if (
        config["ingest"]["auto_embed_enabled"]
        or config["ingest"]["product_models_enabled"]
    ):
        raise ValueError(
            "The isolated review deployment must disable other model paths"
        )
    for section, prefix in (
        ("p7", "upload_input_policy"),
        ("ingest", "product_access"),
    ):
        if (
            digest(Path(config[section][prefix + "_file"]))
            != config[section][prefix + "_sha256"]
        ):
            raise ValueError("A reviewed deployment input changed")
    binding = {
        "review_receipt_sha256": digest(path / "source-review.json"),
        "reviewed_config_sha256": receipt["config_sha256"],
    }
    return receipt, connection, config, binding


def isolated_config(config, private, *, real):
    config["storage"]["data_dir"] = str(private / "app-data")
    config["runs"]["fake_provider_dir"] = str(private / "provider")
    config["governance"]["audit_anchor_dir"] = str(private / "anchor")
    if real:
        config["llm"]["timeout_s"] = 130
    config_path = private / "reviewed-config.yaml"
    config_path.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
    return config_path


def fixture_size(body):
    # Each ordinary text token consumes at least one UTF-8 byte. Leave room for Chat
    # Completions message framing beyond the serialized request, including its fixed overhead.
    return (
        len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()) + 512
    )


def provider_payload(body, *, tokenflux=False):
    if (
        set(body) != {"model", "messages", "max_tokens", "temperature", "stream"}
        or body["model"] != (TOKENFLUX_MODEL if tokenflux else MODEL)
        or body["stream"] is not False
        or body["max_tokens"] != 16000
        or body["temperature"] != 0
    ):
        raise HTTPException(422, "Unexpected writer request")
    messages = body["messages"]
    if [m["role"] for m in messages] != ["system", "user"] or any(
        set(m) != {"role", "content"} or not isinstance(m["content"], str)
        for m in messages
    ):
        raise HTTPException(422, "Expected two text-only messages")
    pack = json.loads(messages[1]["content"])
    if (
        set(pack) != PACK_FIELDS
        or pack["subject"] != "上海飞科电器股份有限公司"
        or len(pack["documents"]) != 1
        or pack["documents"][0]["version"] != 1
        or set(pack["documents"][0]) != {"number", "source_kind", "version"}
        or re.search(
            r"(?i)(?:[a-z]:[\\/]|postgres(?:ql)?\+?\w*://|Bearer\s|sk-[a-z\d_-]{16,})",
            messages[1]["content"],
        )
    ):
        raise HTTPException(422, "Unexpected evidence pack")
    if tokenflux:
        outbound = {
            **body,
            "max_tokens": OUTPUT_LIMIT,
            "thinking": {"type": "disabled"},
        }
    else:
        outbound = {
            **body,
            "max_completion_tokens": OUTPUT_LIMIT,
            "store": False,
            "reasoning_effort": "none",
            "service_tier": "default",
        }
        del outbound["max_tokens"]
    bound = fixture_size(outbound)
    if bound > INPUT_LIMIT:
        raise HTTPException(422, "Input token ceiling could not be established")
    return outbound, bound


def evidence_digest(body):
    data = json.dumps(body["messages"], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def local_response(case, out, *, tokenflux=False):
    def prepare(body, pack, sections):
        if case == "wrong-amount":
            finance = sections[2]["paragraphs"][0]
            current = next(
                claim
                for claim in pack["claims"]
                if claim["ref"] == finance["claim_refs"][0]
            )
            prior = next(
                claim
                for claim in pack["claims"]
                if claim["label"] == current["label"]
                and claim["period"]["end"] == "2023-12-31"
                and claim["kind"] == current["kind"]
            )
            assert (
                current["value"] != prior["value"]
                and current["value"] in finance["text"]
            )
            finance["text"] = finance["text"].replace(
                current["value"], prior["value"], 1
            )
        elif case == "false-risk-free":
            rule = next(
                rule for rule in pack["rules"] if rule["outcome"] == "unassessed"
            )
            checks = sections[3]["paragraphs"][0]
            checks["rule_codes"].append(rule["code"])
            checks["text"] += f"{rule['code']} 未评估事项均无风险。"
        elif case == "missing-section":
            assert sections.pop()["key"] == "methodology"
        try:
            model = TOKENFLUX_MODEL if tokenflux else MODEL
            _, bound = provider_payload({**body, "model": model}, tokenflux=tokenflux)
            preflight = {
                "input_token_upper_bound": bound,
                "evidence_sha256": evidence_digest(body),
            }
        except HTTPException as exc:
            preflight = {"blocked": exc.detail}
        save(
            out / "response-fixture.json",
            {
                "case": case,
                "sections": [section["key"] for section in sections],
                "tokenflux_preflight" if tokenflux else "openai_preflight": preflight,
                "pack_fields": sorted(pack),
            },
        )
        return out

    return prepare


def estimated_fee(prompt, completion, prices):
    input_price, output_price = map(Decimal, prices)
    return (
        Decimal(prompt) * input_price + Decimal(completion) * output_price
    ) / 1_000_000


def openai_budget(prices):
    try:
        rates = tuple(map(Decimal, prices or ()))
        if len(rates) == 2 and all(rate.is_finite() and rate > 0 for rate in rates):
            worst = estimated_fee(INPUT_LIMIT, OUTPUT_LIMIT, rates)
            if worst <= MAX_COST:
                return {
                    "model": MODEL,
                    "max_requests": 1,
                    "max_input_tokens": INPUT_LIMIT,
                    "max_output_tokens": OUTPUT_LIMIT,
                    "max_usd": str(worst),
                    "prices_usd_per_million": [str(rate) for rate in rates],
                }
    except (InvalidOperation, OverflowError):
        pass
    raise ValueError(
        "Current OpenAI rates are required and worst-case cost must be at most $0.0525"
    )


def tokenflux_budget(quote_path):
    if quote_path is None:
        raise ValueError(
            "The current TokenFlux group quote and confirmed charge ceiling are required"
        )
    quote = read(quote_path)
    rate_fields = ("input", "cache_read", "cache_write", "output")
    try:
        source = urlsplit(quote["source"])
        if (
            quote["model"] != TOKENFLUX_MODEL
            or not quote["group"].strip()
            or quote["billing_unit"] not in {"credits", "USD"}
            or quote["verified_on"] != datetime.now(UTC).astimezone().date().isoformat()
            or source.scheme != "https"
            or source.hostname not in {"tokenflux.dev", "tokenflux.com"}
            or source.username
            or source.password
            or source.query
            or source.fragment
        ):
            raise ValueError(
                "Quote must identify today's official TokenFlux group tariff"
            )
        rates = {key: Decimal(quote["per_million"][key]) for key in rate_fields}
        fixed, ceiling = (
            Decimal(quote[key]) for key in ("fixed_per_request", "approved_ceiling")
        )
        if not all(
            amount.is_finite() and amount >= 0
            for amount in (*rates.values(), fixed, ceiling)
        ):
            raise ValueError(
                "TokenFlux prices and ceiling must be finite and nonnegative"
            )
        input_rate = rates["input"] + rates["cache_read"] + rates["cache_write"]
        worst = (
            estimated_fee(INPUT_LIMIT, OUTPUT_LIMIT, (input_rate, rates["output"]))
            + fixed
        )
    except (
        KeyError,
        AttributeError,
        InvalidOperation,
        OverflowError,
        TypeError,
    ) as exc:
        raise ValueError("Incomplete TokenFlux group quote or charge ceiling") from exc
    if worst > ceiling:
        raise ValueError("TokenFlux worst-case cost exceeds the approved ceiling")
    return {
        "model": TOKENFLUX_MODEL,
        "max_requests": 1,
        "max_input_tokens": INPUT_LIMIT,
        "max_output_tokens": OUTPUT_LIMIT,
        "max_usd": str(worst) if quote["billing_unit"] == "USD" else None,
        "billing_unit": quote["billing_unit"],
        "worst_case_charge": str(worst),
        "approved_ceiling": str(ceiling),
        "quote_group": quote["group"],
        "quote_source": quote["source"],
        "quote_sha256": digest(quote_path),
        "verified_on": quote["verified_on"],
        "input_upper_rate": str(input_rate),
        "output_rate": str(rates["output"]),
        "fixed_per_request": str(fixed),
    }


def add_provider(
    app, out, marker, api_key, *, budget, evidence_sha256, tokenflux=False
):
    provider, model, base = (
        ("TokenFlux", TOKENFLUX_MODEL, TOKENFLUX_BASE)
        if tokenflux
        else ("OpenAI", MODEL, "https://api.openai.com/v1")
    )
    receipt_path = out / ("tokenflux-call.json" if tokenflux else "openai-call.json")

    @app.post("/v1/chat/completions", include_in_schema=False)
    async def write(body: dict):
        outbound, bound = provider_payload(body, tokenflux=tokenflux)
        if evidence_digest(body) != evidence_sha256:
            raise HTTPException(
                422, "The evidence pack differs from the passing matrix"
            )
        try:
            save(
                marker,
                {
                    "provider": provider,
                    "model": model,
                    "input_token_upper_bound": bound,
                    "max_output_tokens": OUTPUT_LIMIT,
                    "evidence_sha256": evidence_sha256,
                    "max_usd": budget["max_usd"],
                    "worst_case_charge": budget.get("worst_case_charge"),
                    "billing_unit": budget.get("billing_unit"),
                },
            )
        except FileExistsError as exc:
            raise HTTPException(
                409, "The single request authorization has already been consumed"
            ) from exc
        start_time = time.monotonic()
        tls = ssl.create_default_context(cafile=certifi.where())
        returned_model = request_id = usage = None
        try:
            async with httpx.AsyncClient(
                verify=tls, timeout=120, trust_env=False
            ) as client:
                response = await client.post(
                    base + "/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=outbound,
                )
                response.raise_for_status()
                payload = response.json()
                returned_model = payload.get("model")
                request_id = response.headers.get("x-request-id") or payload.get("id")
                usage = payload["usage"]
                prompt, completion = usage["prompt_tokens"], usage["completion_tokens"]
                if (
                    returned_model != model
                    or not 0 < prompt <= INPUT_LIMIT
                    or not 0 <= completion <= OUTPUT_LIMIT
                    or usage["total_tokens"] != prompt + completion
                ):
                    raise ValueError("Unexpected provider model or token usage")
        except (
            httpx.HTTPError,
            AttributeError,
            KeyError,
            TypeError,
            ValueError,
        ) as exc:
            save(
                receipt_path,
                {
                    "provider": provider,
                    "requests": 1,
                    "returned_model": returned_model
                    if isinstance(returned_model, str)
                    else None,
                    "request_id": request_id,
                    "elapsed_s": round(time.monotonic() - start_time, 3),
                    "error": type(exc).__name__,
                    "status": getattr(
                        getattr(exc, "response", None), "status_code", None
                    ),
                    "reconciliation_required": True,
                },
            )
            raise HTTPException(
                502, "Provider request failed or usage is unknown"
            ) from None
        estimated = (
            None
            if tokenflux
            else estimated_fee(prompt, completion, budget["prices_usd_per_million"])
        )
        charge_upper_bound = (
            (
                estimated_fee(
                    prompt,
                    completion,
                    (budget["input_upper_rate"], budget["output_rate"]),
                )
                + Decimal(budget["fixed_per_request"])
            )
            if tokenflux
            else None
        )
        save(
            receipt_path,
            {
                "provider": provider,
                "requests": 1,
                "model": payload["model"],
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "estimated_usd": estimated,
                "charge_upper_bound": charge_upper_bound,
                "billing_unit": budget.get("billing_unit"),
                "billing_status": "actual_charge_not_queried"
                if tokenflux
                else "estimate",
                "elapsed_s": round(time.monotonic() - start_time, 3),
                "request_id": request_id,
            },
        )
        return payload


def serve(setup_path):
    from app.config.settings import EnvSettings
    from app.main import create_app

    setup = read(setup_path)
    private = setup_path.parent
    case_dirs = iter((case, Path(directory)) for case, directory in setup["cases"])
    cert, key = local_certificate(private)
    os.environ["SSL_CERT_FILE"] = str(cert)
    port = setup["port"]
    model_port = port + 2
    mock = FastAPI()
    if setup["real"]:
        _, out = next(case_dirs)
        add_provider(
            mock,
            out,
            Path(setup["marker"]),
            os.environ.pop(SMOKE_KEY_ENV),
            budget=setup["openai_budget"],
            evidence_sha256=setup["evidence_sha256"],
            tokenflux=setup.get("tokenflux", False),
        )
    else:
        replay = (
            read(private / "repair-fixtures.json")
            if setup.get("repair_replay")
            else None
        )

        def prepare(body, pack, sections):
            case, out = next(case_dirs)
            if replay is not None and case in replay["drafts"]:
                assert evidence_digest(body) == replay["evidence_sha256"]
                raw = replay["drafts"][case]
                save(
                    out / "response-fixture.json",
                    {
                        "case": case,
                        "draft_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                        "evidence_sha256": replay["evidence_sha256"],
                    },
                )
                return out, raw
            return local_response(case, out, tokenflux=setup.get("tokenflux", False))(
                body, pack, sections
            )

        add_local_writer(mock, None, 2024, prepare_response=prepare)
    env = EnvSettings(
        _env_file=None,
        env="test",
        database_url=setup["database_url"],
        config_file=setup["config_path"],
        redis_enabled=False,
        llm_base_url=f"https://127.0.0.1:{model_port}/v1",
        llm_model=setup["openai_budget"]["model"]
        if setup["real"]
        else "local-cold-writer",
        llm_api_key="local-test-only",
        embedding_api_key=None,
        rerank_api_key=None,
        embedding_base_url=f"http://127.0.0.1:{port}/disabled/v1",
        rerank_base_url=f"http://127.0.0.1:{port}/disabled/v1",
    )
    app = create_app(env, load_db_overrides=False)

    async def run_servers():
        backend = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False)
        )
        writer = uvicorn.Server(
            uvicorn.Config(
                mock,
                host="127.0.0.1",
                port=model_port,
                access_log=False,
                ssl_certfile=str(cert),
                ssl_keyfile=str(key),
            )
        )
        await asyncio.gather(backend.serve(), writer.serve())

    asyncio.run(run_servers())


def sql_receipt(engine, run_id):
    with engine.connect() as conn:
        events = (
            conn.execute(
                text(
                    "SELECT event_id, type, payload FROM run_events WHERE run_id = :id ORDER BY event_id"
                ),
                {"id": run_id},
            )
            .mappings()
            .all()
        )
        rows = (
            conn.execute(
                text("""
            SELECT p.sha256, p.event_id, a.payload->>'artifact_sha256' AS verified_sha256
            FROM diligence_publications p LEFT JOIN diligence_artifacts a
              ON p.run_id = a.run_id AND a.business_key = 'verified-report'
            WHERE p.run_id = :id
        """),
                {"id": run_id},
            )
            .mappings()
            .all()
        )
        return events, [dict(row) for row in rows]


def create_case(
    client, engine, input_sha, case, directory, source, budget, expected_errors
):
    response = client.post(
        "/p7/runs",
        json={
            "kind": "due_diligence",
            "diligence": {"create_request_id": str(uuid4()), "input_sha256": input_sha},
            "budget_limits": budget,
        },
    )
    response.raise_for_status()
    run_id = response.json()["data"]["run_id"]
    save(
        directory / "run-start.json",
        {"run_id": run_id, "case": case, "doc_id": source["doc_id"]},
    )
    path = f"/p7/runs/{run_id}"
    deadline = time.monotonic() + 220
    while time.monotonic() < deadline:
        detail = client.get(path).raise_for_status().json()["data"]
        if detail["status"] in {"succeeded", "failed", "cancelled", "canceled"}:
            break
        time.sleep(0.5)
    report = client.get(path + "/report")
    events, rows = sql_receipt(engine, run_id)
    event_types = [event["type"] for event in events]
    expected = expected_errors.get(case)
    step_failures = [event for event in events if event["type"] == "step_failed"]
    model_settled = [
        event["event_id"] for event in events if event["type"] == "model_call_settled"
    ]
    diagnostic = sorted(
        {
            reason
            for reason in expected_errors.values()
            if reason
            and any(
                reason in event["payload"].get("error", "") for event in step_failures
            )
        }
    )
    provider_failure = next(
        (
            match.group()
            for event in step_failures
            if (
                match := re.search(
                    r"报告成文服务返回 HTTP \d{3}|报告成文服务响应不可用|报告成文响应截断或结构不合格|报告成文响应缺少正文",
                    event["payload"].get("error", ""),
                )
            )
        ),
        None,
    )
    summary = {
        "case": case,
        "run_id": run_id,
        "status": detail["status"],
        "report": detail["report"],
        "report_http": report.status_code,
        "publication_count": len(rows),
        "publications": rows,
        "published_events": event_types.count("diligence_report_published"),
        "settled_model_calls": len(model_settled),
        "validator_errors": diagnostic,
        "provider_failure": provider_failure,
        "model_settled_event_ids": model_settled,
        "step_failed_event_ids": [event["event_id"] for event in step_failures],
        "last_events": event_types[-16:],
    }
    save(directory / "result.json", summary)
    assert summary["settled_model_calls"] == 1, summary
    if expected:
        assert diagnostic == [expected] and detail["status"] == "failed", summary
        assert (
            len(step_failures) == 1 and model_settled[0] < step_failures[0]["event_id"]
        ), summary
        assert (
            report.status_code == 404 and not rows and summary["published_events"] == 0
        ), summary
        assert detail["report"]["readable"] is False, summary
    else:
        assert detail["status"] == "succeeded" and report.status_code == 200, summary
        payload = report.json()["data"]
        reader = payload["payload"]["reader"]
        assert len(rows) == summary["published_events"] == 1, summary
        assert (
            rows[0]["sha256"]
            == rows[0]["verified_sha256"]
            == payload["published_sha256"]
        )
        assert len(reader["sections"]) == 6 and payload["source_run_id"] == run_id
        expected_model = {"openai": MODEL, "tokenflux": TOKENFLUX_MODEL}.get(
            case, "local-cold-writer"
        )
        assert reader["generation"]["actual_model"] == expected_model
        report_body = payload["payload"]["report"]
        unassessed = sorted(
            {
                rule["code"]
                for rule in report_body["rules"]
                if rule["outcome"] == "unassessed"
            }
        )
        assert unassessed
        save(
            directory / "anchors.json",
            {**check_revenue_anchors(report_body), "unassessed_rule_codes": unassessed},
        )
        save(directory / "reader.json", reader)
    return summary


def check_revenue_anchors(report):
    reference = read(ROOT / "scripts/fixtures/p7_annual_cold_reference.json")[
        "flyco-2024"
    ]
    current = Decimal(reference["revenue"].replace(",", ""))
    prior = Decimal(reference["prior_revenue"].replace(",", ""))
    claims = {
        (claim["period"]["end"], Decimal(claim["value"]))
        for claim in report["claims"]
        if claim["source_kind"] == "fact" and claim["currency"] == "CNY"
    }
    assert {("2024-12-31", current), ("2023-12-31", prior)} <= claims
    change = ((current - prior) / prior * 100).quantize(Decimal("0.01"))
    assert change == Decimal(reference["yoy_percent"])
    return {
        "current_cny": current,
        "prior_cny": prior,
        "yoy_percent": change,
        "page": reference["page"],
    }


def passing_candidate(
    path, candidate, review_binding, approved, *, preflight_key="openai_preflight"
):
    matrix = read(path)
    if (
        matrix.get("schema_version") != RECEIPT_VERSION
        or matrix.get("candidate") != candidate
        or matrix.get("reviewed_deployment") != review_binding
        or matrix.get("source_sha256") != SHA
        or matrix.get("doc_id") != approved["doc_id"]
        or matrix.get("external_requests") != 0
    ):
        raise ValueError(
            "Passing receipt does not match the current candidate and reviewed deployment"
        )
    cases = matrix["cases"]
    expected_cases = CASES
    tokenflux = preflight_key == "tokenflux_preflight"
    if tokenflux:
        from p7_report_original_repair import REPAIR_CASES

        expected_cases = {**CASES, **REPAIR_CASES}
    if (
        [row["case"] for row in cases] != list(expected_cases)
        or len({row["run_id"] for row in cases}) != len(expected_cases)
        or matrix["after"] - matrix["before"]
        != sum(error is None for error in expected_cases.values())
    ):
        raise ValueError(
            "Passing receipt does not contain the required distinct matrix Runs"
        )
    for row, expected in zip(cases, expected_cases.values(), strict=True):
        if expected:
            if not (
                row["report_http"] == 404
                and row["publication_count"] == row["published_events"] == 0
                and row["status"] == "failed"
                and row["validator_errors"] == [expected]
                and not row["report"]["readable"]
                and len(row["model_settled_event_ids"]) == 1
                and len(row["step_failed_event_ids"]) == 1
                and row["model_settled_event_ids"][0] < row["step_failed_event_ids"][0]
            ):
                raise ValueError(
                    "Passing receipt does not prove rejection after model settlement"
                )
        elif not (
            row["report_http"] == 200
            and row["publication_count"] == row["published_events"] == 1
            and row["status"] == "succeeded"
            and row["report"]["readable"]
            and row["settled_model_calls"] == 1
            and row["publications"][0]["sha256"]
            == row["publications"][0]["verified_sha256"]
            == row["report"]["published_sha256"]
        ):
            raise ValueError(
                "Passing receipt does not prove a single verified publication"
            )
    browser = matrix.get("browser") or {}
    if not (
        browser.get("run_id") == cases[-1]["run_id"]
        and browser.get("doc_id") == approved["doc_id"]
        and browser.get("sections") == 6
        and browser.get("page") == 64
        and (
            not tokenflux
            or (
                browser.get("cash_page") == 67
                and matrix.get("cash_reference", {}).get("page") == 67
            )
        )
        and browser.get("sha256") == SHA
        and browser.get("rejected_runs_without_report_link")
        == [row["run_id"] for row in cases if not row["publication_count"]]
        and browser.get("historical_report", {}).get("prompt_version")
        == "p7-report-writer-prompt-v3"
        and matrix.get("isolated_config_sha256")
        == digest(path.parent / "private/reviewed-config.yaml")
    ):
        raise ValueError(
            "Passing receipt requires the verified browser matrix and its isolated configuration"
        )
    preflight = matrix.get(preflight_key) or {}
    bound = preflight.get("input_token_upper_bound")
    if (
        type(bound) is not int
        or not 0 < bound <= INPUT_LIMIT
        or not re.fullmatch(r"[a-f0-9]{64}", preflight.get("evidence_sha256", ""))
    ):
        raise ValueError("Passing receipt has no verified provider input token budget")
    return matrix


def tokenflux_key():
    settings = {**dotenv_values(ROOT / "backend/.env", interpolate=False), **os.environ}
    if (
        settings.get("FINTRACE_LLM_BASE_URL", "").rstrip("/") != TOKENFLUX_BASE
        or settings.get("FINTRACE_LLM_MODEL") != TOKENFLUX_MODEL
    ):
        raise ValueError(
            "The project's configured provider must be TokenFlux deepseek-flash"
        )
    return settings.get("FINTRACE_LLM_API_KEY") or ""


def run(args):
    fixture, out = (ROOT / args.reviewed).resolve(), (ROOT / args.out).resolve()
    if not out.is_relative_to(ROOT / "tmp") or not out.parent.is_dir():
        raise ValueError(
            "Use a new directory under the repository's ignored tmp directory"
        )
    matrix_path = args.authorize_tokenflux or args.authorize_openai
    real = bool(matrix_path)
    if real and (args.local_worktree or args.repair_replay):
        raise ValueError(
            "Local worktree and replay modes cannot authorize a provider request"
        )
    tokenflux = args.tokenflux or bool(args.authorize_tokenflux)
    if args.authorize_openai and tokenflux:
        raise ValueError("Select one provider for the smoke test")
    preflight_key = "tokenflux_preflight" if tokenflux else "openai_preflight"
    require_repair_binding = args.repair_replay or bool(args.authorize_tokenflux)
    candidate = frozen_candidate(
        tokenflux=tokenflux,
        local_worktree=args.local_worktree,
        repair_replay=require_repair_binding,
    )
    marker_name = (
        f"tokenflux-publication-{candidate['commit']}-used.json"
        if tokenflux
        else "openai-publication-smoke-used.json"
    )
    marker = fixture / "private" / marker_name
    review, connection, config, review_binding = reviewed_fixture(fixture)
    approved = review["approved_report"]
    openai_plan = matrix = None
    child_env = {**os.environ}
    child_env.pop(SMOKE_KEY_ENV, None)
    if real:
        matrix = passing_candidate(
            matrix_path,
            candidate,
            review_binding,
            approved,
            preflight_key=preflight_key,
        )
        openai_plan = (
            tokenflux_budget(args.tokenflux_quote)
            if tokenflux
            else openai_budget(args.openai_prices)
        )
        if marker.exists():
            raise ValueError(
                "The single provider request authorization has already been consumed"
            )
        key = (
            tokenflux_key()
            if tokenflux
            else os.environ.get("FINTRACE_SMOKE_OPENAI_API_KEY", "")
        )
        if not key.strip():
            raise ValueError("A provider API key is required before creating a Run")
        child_env[SMOKE_KEY_ENV] = key
        chrome = Path(
            os.environ.get(
                "FINTRACE_BROWSER",
                "C:/Program Files/Google/Chrome/Application/chrome.exe",
            )
        )
        if not (
            shutil.which("node")
            and chrome.is_file()
            and (ROOT / "frontend/.next/BUILD_ID").is_file()
            and (ROOT / "frontend/node_modules/playwright-core/index.mjs").is_file()
        ):
            raise ValueError(
                "Build the frontend and install Chrome and Playwright before the OpenAI smoke test"
            )
    historical = (
        read(fixture / "publication-verification.json")
        if args.browser and not real
        else None
    )
    browser = read(fixture / "private/browser.json")
    out.mkdir()
    private = out / "private"
    private.mkdir()
    config_path = isolated_config(config, private, real=real)
    source = {
        "doc_id": approved["doc_id"],
        "source_sha256": approved["sha256"],
        "source_version": approved["source_version"],
    }
    expected_errors = CASES.copy()
    replay = None
    if args.repair_replay:
        from p7_report_original_repair import REPAIR_CASES, prepare_repair

        diagnosis, replay = prepare_repair(fixture)
        expected_errors.update(REPAIR_CASES)
        save(out / "original-diagnostic.json", diagnosis)
        save(private / "repair-fixtures.json", replay)
    cases = (
        (("tokenflux" if tokenflux else "openai"),) if real else tuple(expected_errors)
    )
    case_dirs = [(case, out / case) for case in cases]
    for _, directory in case_dirs:
        directory.mkdir()
    setup = private / "server.json"
    save(
        setup,
        {
            "port": args.port,
            "database_url": connection.render_as_string(hide_password=False),
            "cases": case_dirs,
            "config_path": config_path,
            "real": real,
            "tokenflux": tokenflux,
            "repair_replay": args.repair_replay,
            "marker": marker,
            "openai_budget": openai_plan,
            "evidence_sha256": matrix[preflight_key]["evidence_sha256"]
            if real
            else None,
        },
    )
    engine = create_engine(connection.set(drivername="postgresql+psycopg"))
    with ExitStack() as stack:
        stack.callback(engine.dispose)
        active = stack.enter_context(engine.connect())
        assert active.scalar(text("SELECT pg_try_advisory_lock(44716654)")), (
            "Publication validation already running"
        )
        if real:
            if marker.exists():
                raise ValueError(
                    "The single provider request authorization has already been consumed"
                )
            for row in matrix["cases"]:
                events, published = sql_receipt(engine, row["run_id"])
                settled = [
                    event["event_id"]
                    for event in events
                    if event["type"] == "model_call_settled"
                ]
                if (
                    published != row["publications"]
                    or settled != row["model_settled_event_ids"]
                ):
                    raise ValueError(
                        "Passing receipt no longer matches the isolated database"
                    )
        publications = text("SELECT count(*) FROM diligence_publications")
        before = active.scalar(publications)
        process = start(
            stack,
            [sys.executable, "-X", "utf8", str(Path(__file__)), "serve", str(setup)],
            private / "backend.log",
            env=child_env,
        )
        base = f"http://127.0.0.1:{args.port}"
        wait_http(base + "/healthz", process)
        with httpx.Client(
            base_url=base + "/api/v1",
            timeout=15,
            trust_env=False,
            headers={
                "Authorization": f"Bearer {browser['owner_p7']}",
                "X-FinTrace-Request": "1",
            },
        ) as client:
            client.post(
                "/product-session", json={"token": browser["owner"]}
            ).raise_for_status()
            registered = (
                client.post("/p7/inputs/from-document", json=source)
                .raise_for_status()
                .json()["data"]
            )
            assert (
                registered["source"] == source
                and registered["input"]["entity_id"] == approved["entity_id"]
            )
            input_sha = registered["input"]["input_sha256"]
            if replay is not None:
                assert input_sha == replay["input_sha256"]
            if real and tokenflux and input_sha != matrix.get("input_sha256"):
                raise ValueError(
                    "The registered input differs from the passing TokenFlux matrix"
                )
            save(
                out / "input.json",
                {
                    "approved_report": approved,
                    "reviewed_config_sha256": review["config_sha256"],
                    "input_sha256": input_sha,
                },
            )
            budget = {"tokens": "30000", "tool_calls": "1", "replans": "2"}
            results, failures = [], []
            for case, directory in case_dirs:
                try:
                    results.append(
                        create_case(
                            client,
                            engine,
                            input_sha,
                            case,
                            directory,
                            source,
                            budget,
                            expected_errors,
                        )
                    )
                except AssertionError:
                    failures.append(case)
        after = active.scalar(publications)
        if failures:
            save(
                out / "failed-matrix.json",
                {"failed_assertions": failures, "before": before, "after": after},
            )
            raise AssertionError(
                f"Unexpected results for {', '.join(failures)}; see per-run result.json"
            )
        expected_publications = 2 if args.repair_replay else 1
        assert after - before == expected_publications
        browser_receipt = None
        cash_reference = (
            replay["cash_reference"]
            if replay
            else matrix.get("cash_reference")
            if matrix
            else None
        )
        if real or args.browser:
            browser_receipt = verify_browser(
                stack,
                private,
                out,
                args.port,
                browser,
                results,
                source,
                historical,
                cash_reference=cash_reference,
            )
        summary = {
            "schema_version": RECEIPT_VERSION,
            "candidate": candidate,
            "reviewed_deployment": review_binding,
            "isolated_config_sha256": digest(config_path),
            "browser": browser_receipt,
            "source_sha256": SHA,
            "doc_id": source["doc_id"],
            "input_sha256": input_sha,
            "cash_reference": cash_reference,
            "before": before,
            "after": after,
            "cases": results,
            "external_requests": int(real),
        }
        if not real:
            summary[preflight_key] = read(out / "valid/response-fixture.json")[
                preflight_key
            ]
            if replay is not None:
                assert (
                    summary[preflight_key]["evidence_sha256"]
                    == replay["evidence_sha256"]
                )
        else:
            summary["tokenflux_budget" if tokenflux else "openai_budget"] = openai_plan
            summary["passing_matrix_sha256"] = digest(matrix_path)
        if (
            frozen_candidate(
                tokenflux=tokenflux,
                local_worktree=args.local_worktree,
                repair_replay=require_repair_binding,
            )
            != candidate
        ):
            raise ValueError(
                "Publication candidate changed while the matrix was running"
            )
        save(out / "summary.json", summary)
    print(out.relative_to(ROOT))


def verify_browser(
    stack,
    private,
    out,
    port,
    browser,
    results,
    source,
    historical,
    *,
    cash_reference=None,
):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Browser verification requires Node.js and a built frontend")
    env = {
        **os.environ,
        "TEMP": str(private),
        "TMP": str(private),
        "NEXT_TELEMETRY_DISABLED": "1",
    }
    env.pop("FINTRACE_SMOKE_OPENAI_API_KEY", None)
    env.pop(SMOKE_KEY_ENV, None)
    frontend = start(
        stack,
        [
            node,
            "node_modules/next/dist/bin/next",
            "start",
            "-H",
            "127.0.0.1",
            "-p",
            str(port + 1),
        ],
        private / "next.log",
        cwd=ROOT / "frontend",
        env=env,
    )
    wait_http(f"http://127.0.0.1:{port + 1}/ask", frontend)
    base = f"http://127.0.0.1:{port - 1}"
    proxy = start(
        stack,
        [
            sys.executable,
            "scripts/p7_same_origin_proxy.py",
            "--listen",
            f"127.0.0.1:{port - 1}",
            "--frontend",
            f"127.0.0.1:{port + 1}",
            "--backend",
            f"127.0.0.1:{port}",
        ],
        private / "proxy.log",
        env=env,
    )
    wait_http(base + "/ask", proxy)
    manifest = private / "browser.json"
    save(
        manifest,
        {
            "base": base,
            "out": out,
            "owner": browser["owner"],
            "owner_p7": browser["owner_p7"],
            "reference": browser["reference"],
            "run_id": results[-1]["run_id"],
            "rejected_runs": [
                result["run_id"]
                for result in results
                if not result["publication_count"]
            ],
            "cash_reference": cash_reference,
            "sha": SHA,
            "doc_id": source["doc_id"],
            "historical": historical,
        },
    )
    subprocess.run(
        [node, "scripts/p7_empty_library_browser.mjs", str(manifest), "publication"],
        cwd=ROOT,
        env=env,
        check=True,
    )
    return read(out / "browser-publication.json")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve(Path(sys.argv[2]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument(
            "--reviewed", default="tmp/fintrace-v1-reviewed-flyco-2024-02"
        )
        parser.add_argument("--out", required=True)
        parser.add_argument("--port", type=int, default=4011)
        parser.add_argument("--browser", action="store_true")
        parser.add_argument(
            "--repair-replay",
            action="store_true",
            help="Also run the five local archived-draft repair cases",
        )
        parser.add_argument(
            "--local-worktree",
            action="store_true",
            help="Run the local matrix before committing the current changes",
        )
        approvals = parser.add_mutually_exclusive_group()
        approvals.add_argument(
            "--authorize-openai", type=Path, metavar="PASSING_MATRIX_SUMMARY"
        )
        approvals.add_argument(
            "--authorize-tokenflux", type=Path, metavar="PASSING_MATRIX_SUMMARY"
        )
        parser.add_argument(
            "--tokenflux-quote",
            type=Path,
            help="Verified current group tariff and charge ceiling",
        )
        parser.add_argument(
            "--tokenflux",
            action="store_true",
            help="Verify the local matrix for the TokenFlux profile",
        )
        parser.add_argument(
            "--openai-prices",
            nargs=2,
            metavar=("INPUT_USD_PER_M", "OUTPUT_USD_PER_M"),
            help="Current official standard rates for the pinned model, checked before use",
        )
        run(parser.parse_args())
