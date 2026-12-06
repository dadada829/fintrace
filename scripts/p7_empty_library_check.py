"""Cold browser acceptance using a new loopback PostgreSQL database and local model substitute."""

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import yaml
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
OWNER = "cold-owner"
PEER = "cold-peer"


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, default=str)
        stream.write("\n")


def initialize(admin_url, out):
    admin = make_url(admin_url)
    if (
        admin.host not in {"127.0.0.1", "localhost", "::1"}
        or admin.database != "postgres"
    ):
        raise ValueError(
            "Choose a loopback PostgreSQL maintenance database named postgres"
        )
    database = f"fintrace_cold_{uuid4().hex[:12]}"
    with psycopg.connect(
        admin.set(drivername="postgresql").render_as_string(hide_password=False),
        autocommit=True,
    ) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(database)
            )
        )
    target = admin.set(database=database)
    engine = create_engine(
        target.set(drivername="postgresql+psycopg"), hide_parameters=True
    )
    try:
        with engine.begin() as conn:
            config = Config(str(BACKEND / "alembic.ini"))
            config.set_main_option("script_location", str(BACKEND / "migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
            counts = {
                table: conn.scalar(text(f"SELECT count(*) FROM {table}"))
                for table in (
                    "documents",
                    "facts",
                    "chunks",
                    "chunk_embeddings",
                    "runs",
                )
            }
            if any(counts.values()):
                raise ValueError(f"Database is not empty: {counts}")
            save(
                out / "empty-db.json",
                {
                    "database": database,
                    "template": "template0",
                    "head": conn.execute(
                        text("SELECT version_num FROM alembic_version")
                    )
                    .scalars()
                    .all(),
                    "counts": counts,
                },
            )
    finally:
        engine.dispose()
    return target.set(drivername="postgresql+asyncpg").render_as_string(
        hide_password=False
    )


async def principals(url, tokens):
    from app.gating.identity import upsert_principal
    from app.gating.repository import ensure_chain

    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine).begin() as db:
            await ensure_chain(db, "cold-browser")
            for name, token in tokens.items():
                permissions = ["view", "view_run", "create_run"]
                if name == OWNER:
                    permissions += ["operate_run", "view_report_content", "read_source"]
                await upsert_principal(
                    db,
                    principal_id=name,
                    display_name=name,
                    token=token,
                    permissions=permissions,
                )
    finally:
        await engine.dispose()


def write_base_config(private):
    from app.config.models import ConfigFile

    policy = json.loads(
        (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
    )
    policy.update(
        revenue_metric="total_revenue",
        max_period_day_difference=1,
        divergence_threshold="0.05",
        r06_input_basis="same_report_annual_statement_columns",
        threshold_basis="沿用既有同版年报隔离验收政策，R06 阈值为五个百分点。",
    )
    resources = json.loads(
        (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
    )
    resources.update(
        profile="cold-reviewed-annual-pdf",
        basis=["单份已审核的年报原件"],
        max_original_bytes=64 * 1024 * 1024,
        max_facts=1024,
        max_text_bytes=1024 * 1024,
    )
    path = private / "upload-input-policy.json"
    save(
        path,
        {
            "policy": policy,
            "resources": resources,
            "budget_limits": {"tokens": "30000", "tool_calls": "1", "replans": "2"},
        },
    )
    access = private / "access.json"
    config = ConfigFile(
        storage={"data_dir": str(private / "app-data"), "min_free_mb": 0},
        ingest={
            "auto_facts_enabled": True,
            "auto_embed_enabled": False,
            "ocr_enabled": False,
            "product_models_enabled": False,
            "product_access_file": str(access),
            "product_access_sha256": hashlib.sha256(access.read_bytes()).hexdigest(),
        },
        governance={
            "enabled": True,
            "mcp_enabled": False,
            "audit_chain_id": "cold-browser",
            "audit_anchor_dir": str(private / "anchor"),
        },
        p7={
            "enabled": True,
            "upload_input_policy_file": str(path),
            "upload_input_policy_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        },
        runs={
            "inline_worker": True,
            "workflow_enabled": True,
            "diligence_enabled": True,
            "fake_provider_dir": str(private / "provider"),
            "sse_poll_s": 0.15,
        },
        answer_presentation={"enabled": True, "v2_enabled": True},
    )
    with (private / "base-config.yaml").open("x", encoding="utf-8") as stream:
        yaml.safe_dump(config.model_dump(mode="json"), stream, allow_unicode=True)


def add_local_writer(app, out, fiscal_year, *, prepare_response=None):
    @app.post("/v1/chat/completions", include_in_schema=False)
    async def write(body: dict):
        assert body["model"] == "local-cold-writer" and body["stream"] is False
        pack = json.loads(body["messages"][1]["content"])
        revenue = next(
            claim
            for claim in pack["claims"]
            if claim["kind"] != "calculation"
            and claim["label"] == "营业收入"
            and claim["period"]["end"] == f"{fiscal_year}-12-31"
        )
        rule = next(
            row
            for row in pack["rules"]
            if row["code"] == "R06" and row["period"]["end"] == f"{fiscal_year}-12-31"
        )
        outcome = {
            "triggered": "在本次证据范围内触发",
            "clear": "在本次证据及标准范围内未触发",
            "unassessed": "尚未取得完整评估条件",
        }[rule["outcome"]]
        paragraphs = {
            "scope": (
                "本次分析以已登记的合并财务报表和冻结原件为范围。研究对象、期间、币种和版本以报告的材料清单为准。"
                "各项核对均以本次取得的材料作为依据，不能据此推及其他主体或期间。"
            ),
            "executive_summary": (
                "报告列出当前材料能够支持的财务观察和检查结果。已经完成的检查适用当前口径、规则和证据，"
                "仍有检查因缺乏合格输入无法完成。证据不足的事项在待补材料和限制中单独记录。"
            ),
            "financial_analysis": (
                f"登记的本期营业收入为 {revenue['value']} {revenue['unit']}。"
                "金额沿用冻结财报的合并口径及登记单位，"
                "所引用的财务事实可以返回同一份年报原件核对，相关比较期间以本报告的分析范围为准。"
            ),
            "checks_and_findings": (
                f"{rule['code']} 检查{outcome}。每项检查均保留对应范围、规则结果和可用证据。"
                "财务观察背后的成因需另行核实，尚未完成的检查应结合缺口说明阅读。"
            ),
            "unresolved": (
                "缺少合格事实、证据或判断条件的事项暂待核实。读者可从覆盖统计查看未评估事项和材料限制，"
                "逐项核对所需的文档和口径，再判断是否具备继续核查的条件。"
            ),
            "methodology": (
                "正文根据本次分析已登记的事实、确定性计算和规则结果组织。数字可从对应引用返回材料原件，"
                "定位能力以实际记录为准。报告覆盖程度取决于本次冻结输入及规则具备的条件。"
            ),
        }
        references = {
            "executive_summary": {"rule_codes": [rule["code"]]},
            "financial_analysis": {"claim_refs": [revenue["ref"]]},
            "checks_and_findings": {"rule_codes": [rule["code"]]},
        }
        sections = [
            {
                "key": key,
                "paragraphs": [
                    {
                        "text": value,
                        **references.get(key, {}),
                    }
                ],
            }
            for key, value in paragraphs.items()
        ]
        prepared = (
            out if prepare_response is None else prepare_response(body, pack, sections)
        )
        receipt_dir, raw = prepared if isinstance(prepared, tuple) else (prepared, None)
        save(
            receipt_dir / "local-writer-call.json",
            {
                "provider": "loopback deterministic substitute",
                "claim": revenue,
                "request_sha256": hashlib.sha256(
                    json.dumps(body, ensure_ascii=False).encode()
                ).hexdigest(),
            },
        )
        await asyncio.sleep(2)
        return {
            "model": body["model"],
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": raw
                        if raw is not None
                        else json.dumps({"sections": sections}, ensure_ascii=False)
                    },
                }
            ],
            "usage": {
                "prompt_tokens": 5500,
                "completion_tokens": 750,
                "total_tokens": 6250,
            },
        }


def local_certificate(private):
    from datetime import UTC, datetime, timedelta
    from ipaddress import ip_address

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "FinTrace cold loopback")]
    )
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]),
            critical=True,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    cert_path, key_path = private / "loopback.pem", private / "loopback-key.pem"
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return cert_path, key_path


def serve(private, phase, config_path):
    import uvicorn
    from app.config.settings import EnvSettings
    from app.main import create_app
    from fastapi import FastAPI

    setup = json.loads((private / "server.json").read_bytes())
    port = setup["port"]
    model_port = port + 2
    model_url = f"https://127.0.0.1:{model_port}/v1"
    env = EnvSettings(
        _env_file=None,
        env="test",
        database_url=setup["database_url"],
        config_file=config_path,
        redis_enabled=False,
        llm_base_url=model_url,
        llm_model="local-cold-writer",
        llm_api_key="local-test-only",
        embedding_api_key=None,
        rerank_api_key=None,
        embedding_base_url=f"http://127.0.0.1:{port}/local-model/v1",
        rerank_base_url=f"http://127.0.0.1:{port}/local-model/v1",
    )
    app = create_app(env, load_db_overrides=False)
    if phase == "finish":
        cert, key = local_certificate(private)
        os.environ["SSL_CERT_FILE"] = str(cert)
        mock = FastAPI()
        add_local_writer(mock, Path(setup["out"]), setup["fiscal_year"])

        async def serve_both():
            backend = uvicorn.Server(
                uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False)
            )
            model = uvicorn.Server(
                uvicorn.Config(
                    mock,
                    host="127.0.0.1",
                    port=model_port,
                    access_log=False,
                    ssl_certfile=str(cert),
                    ssl_keyfile=str(key),
                )
            )
            await asyncio.gather(backend.serve(), model.serve())

        asyncio.run(serve_both())
    else:
        uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)


def start(stack, command_line, log, *, cwd=ROOT, env=None):
    stream = stack.enter_context(log.open("xb"))
    process = subprocess.Popen(
        command_line, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT
    )
    stack.callback(stop, process)
    return process


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


def wait_http(url, process):
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(
                f"Server exited with code {process.returncode} before {url}"
            )
        try:
            if httpx.get(url, timeout=1, trust_env=False).status_code == 200:
                return
        except httpx.RequestError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Server did not become ready at {url}")


def verify_publication(database_url, out):
    report = json.loads((out / "new-report.json").read_bytes())
    run_id = report["source_run_id"]
    engine = create_engine(make_url(database_url).set(drivername="postgresql+psycopg"))
    try:
        with engine.connect() as conn:
            row = (
                conn.execute(
                    text("""
                SELECT p.sha256, p.event_id, a.payload->>'artifact_sha256' AS verified_sha256,
                    (SELECT count(*) FROM runs WHERE kind = 'due_diligence') AS diligence_runs,
                    (SELECT count(*) FROM diligence_publications) AS publications
                FROM diligence_publications p
                JOIN diligence_artifacts a ON p.run_id = a.run_id
                    AND a.business_key = 'verified-report'
                WHERE p.run_id = :run_id
            """),
                    {"run_id": run_id},
                )
                .mappings()
                .one()
            )
            assert row["publications"] == row["diligence_runs"] == 1
            assert row["verified_sha256"] == row["sha256"] == report["published_sha256"]
            save(out / "publication-verification.json", {"run_id": run_id, **row})
    finally:
        engine.dispose()


def prepare_upload(args, out, private):
    import pymupdf

    references = json.loads(
        (ROOT / "scripts/fixtures/p7_annual_cold_reference.json").read_bytes()
    )
    reference = references[args.case]
    review = reference["review"]
    default_pdf = (
        BACKEND
        / "var/fintrace-v1-v0b-preflight"
        / f"{review['ticker']}-{review['fiscal_year']}.pdf"
    )
    pdf = Path(args.pdf or default_pdf).resolve()
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != review["sha256"]:
        raise ValueError("The selected PDF differs from the frozen original")
    with pymupdf.open(pdf) as original:
        cover = "".join(original[0].get_text().split())
        assert all(
            value in cover
            for value in (
                review["issuer_name"],
                review["ticker"],
                f"{review['fiscal_year']}年年度报告",
            )
        )
        page = original[reference["page"] - 1]
        assert "合并利润表" in page.get_text()
        targets = {}
        for amount in (reference["revenue"], reference["prior_revenue"]):
            targets[amount] = [tuple(rect) for rect in page.search_for(amount)]
            assert targets[amount]
    save(out / "review-request.json", review)
    save(out / "reference.json", {"case": args.case, **reference, "targets": targets})

    database_url = initialize(args.admin, out)
    tokens = {name: secrets.token_urlsafe(40) for name in (OWNER, PEER)}
    asyncio.run(principals(database_url, tokens))
    product = {name: secrets.token_urlsafe(40) for name in tokens}
    save(
        private / "access.json",
        {
            "entries": [
                {
                    "principal": name,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "upload": name == OWNER,
                    "governance_principal_id": name,
                }
                for name, token in product.items()
            ]
        },
    )
    write_base_config(private)
    save(
        private / "server.json",
        {
            "database_url": database_url,
            "port": args.port + 1,
            "out": str(out),
            "fiscal_year": review["fiscal_year"],
        },
    )
    save(
        private / "browser.json",
        {
            "base": f"http://127.0.0.1:{args.port}",
            "pdf": str(pdf),
            "sha": review["sha256"],
            "out": str(out),
            "owner": product[OWNER],
            "owner_p7": tokens[OWNER],
            "peer": tokens[PEER],
            "peer_product": product[PEER],
            "reference": reference,
            "targets": targets,
            "unreviewed_pdf": str(Path(args.unreviewed_pdf).resolve())
            if args.unreviewed_pdf
            else None,
        },
    )


def run(args):
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node.js is required for browser acceptance")
    out = (ROOT / args.out).resolve()
    private = out / "private"
    if args.reviewed_config:
        phase = "finish"
        config_path = Path(args.reviewed_config).resolve()
        receipt = json.loads((out / "source-review.json").read_bytes())
        if (
            hashlib.sha256(config_path.read_bytes()).hexdigest()
            != receipt["config_sha256"]
        ):
            raise ValueError(
                "Deployment YAML does not match the operations review receipt"
            )
    else:
        phase = "upload"
        out.mkdir(parents=True)
        private.mkdir()
        prepare_upload(args, out, private)
        config_path = private / "base-config.yaml"

    manifest = private / "browser.json"
    setup = json.loads((private / "server.json").read_bytes())
    backend = setup["port"]
    frontend = backend + 1
    proxy_port = backend - 1
    base = f"http://127.0.0.1:{proxy_port}"
    node_env = {
        **os.environ,
        "TEMP": str(private),
        "TMP": str(private),
        "NEXT_TELEMETRY_DISABLED": "1",
    }
    with ExitStack() as stack:
        frontend_proc = start(
            stack,
            [
                node,
                "node_modules/next/dist/bin/next",
                "start",
                "-H",
                "127.0.0.1",
                "-p",
                str(frontend),
            ],
            out / f"next-start-{phase}.log",
            cwd=ROOT / "frontend",
            env=node_env,
        )
        wait_http(f"http://127.0.0.1:{frontend}/ask", frontend_proc)
        proxy = start(
            stack,
            [
                sys.executable,
                "-X",
                "utf8",
                "scripts/p7_same_origin_proxy.py",
                "--listen",
                f"127.0.0.1:{proxy_port}",
                "--frontend",
                f"127.0.0.1:{frontend}",
                "--backend",
                f"127.0.0.1:{backend}",
            ],
            out / f"proxy-{phase}.log",
        )
        wait_http(base + "/ask", proxy)
        process = start(
            stack,
            [
                sys.executable,
                "-X",
                "utf8",
                str(Path(__file__)),
                "serve",
                str(private),
                phase,
                str(config_path),
            ],
            out / f"backend-{phase}.log",
            cwd=BACKEND,
        )
        wait_http(f"http://127.0.0.1:{backend}/healthz", process)
        subprocess.run(
            [node, "scripts/p7_empty_library_browser.mjs", str(manifest), phase],
            cwd=ROOT,
            env=node_env,
            check=True,
        )
    if phase == "finish":
        verify_publication(setup["database_url"], out)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument(
            "--admin", default="postgresql://postgres@127.0.0.1:15547/postgres"
        )
        parser.add_argument(
            "--case", choices=("opple-2024", "flyco-2024"), default="opple-2024"
        )
        parser.add_argument("--pdf")
        parser.add_argument("--unreviewed-pdf")
        parser.add_argument("--out", required=True)
        parser.add_argument("--port", type=int, default=3920)
        operation = parser.add_mutually_exclusive_group(required=True)
        operation.add_argument("--upload-only", action="store_true")
        operation.add_argument(
            "--reviewed-config", help="Resume with the independently reviewed YAML"
        )
        run(parser.parse_args())
