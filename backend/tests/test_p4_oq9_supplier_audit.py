"""供应商核查的价格解码、凭据边界及不发模型请求约束。"""

import hashlib
import json
from copy import deepcopy
from decimal import Decimal

import httpx
import pytest
from scripts import p4_oq9_p3_readonly_probe as p3_probe
from scripts import p4_oq9_supplier_audit as audit
from scripts.p3_public_runtime import registered

from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.config.settings import EnvSettings
from app.runs.retrieval import RetrievalManifest
from app.runs.usage import receipt_json


def catalog_rows():
    rows = {}
    for index, (model, price, context) in enumerate(
        ((audit.MODELS[0], "0", 8192), (audit.MODELS[1], "0.28", 32768))
    ):
        rows[f"m{index}"] = {
            "modelName": model,
            "price": price,
            "currency": "¥",
            "priceUnit": "/ M Tokens",
            "status": "normal",
            "contextLen": context,
            "pricing": f"$r{index}",
        }
        rows[f"r{index}"] = [f"$p{index}", f"$c{index}"]
        rows[f"p{index}"] = {
            "price": price,
            "unitOfGood": "/ M Tokens",
            "specification": "prompt",
        }
        rows[f"c{index}"] = {
            "price": "0",
            "unitOfGood": "/ M Tokens",
            "specification": "completion",
        }
    return rows


def catalog_html(rows):
    data = "not-json:Tsample\n" + "".join(
        f"{key}:{json.dumps(value, ensure_ascii=False)}\n" for key, value in rows.items()
    )
    # Flight 传输可以在任意字符处分片，不保证每个 script 都是完整的一行。
    split = len(data) // 2
    return "".join(
        f"<script>self.__next_f.push({json.dumps([1, part])})</script>"
        for part in (data[:split], data[split:])
    )


def test_prices_resolve_fragmented_official_data_and_exact_decimal():
    prices = audit.extract_prices(catalog_html(catalog_rows()))
    assert prices[audit.MODELS[0]]["input_price"] == "0"
    assert prices[audit.MODELS[1]]["input_price"] == "0.28"
    assert prices[audit.MODELS[1]]["advertised_context_tokens"] == 32768
    assert not prices[audit.MODELS[1]]["hard_total_billable_bound_verified"]
    proposal = audit.trial_proposal(prices)
    assert proposal["conditional_cost_cny"] == "0.02752512"
    assert proposal["verified_worst_case_cost_cny"] is None
    assert proposal["status"] == "blocked_not_executable"
    assert proposal["approval"] == "not_requested"
    assert len(proposal["requests"]) == proposal["max_http_attempts"] == 4
    assert sum(item["max_physical_attempts"] for item in proposal["requests"]) == 4
    assert Decimal(proposal["conditional_cost_cny"]) < Decimal(
        proposal["proposed_spend_ceiling_cny"]
    )
    for item in proposal["requests"]:
        body = item["body"]
        assert item["body_sha256"] == hashlib.sha256(receipt_json(body).encode()).hexdigest()
        texts = body.get("input", body.get("documents")) + (
            [body["query"]] if "query" in body else []
        )
        assert max(len(text.encode()) for text in texts) <= proposal["max_text_utf8_bytes"]
    with pytest.raises(ValueError):
        RetrievalManifest.model_validate(proposal)


@pytest.mark.parametrize(
    ("row", "key", "value"),
    [
        ("m1", "currency", "$"),
        ("m1", "priceUnit", "/ K Tokens"),
        ("m1", "status", "offline"),
        ("m1", "price", "0.01"),
        ("p1", "price", "NaN"),
        ("p1", "price", "-0.28"),
        ("p1", "specification", "completion"),
        ("p1", "unitOfGood", "/ request"),
        ("m1", "pricing", "$absent"),
        ("m1", "pricing", "$m1"),
    ],
)
def test_price_changes_and_invalid_references_fail_closed(row, key, value):
    rows = catalog_rows()
    rows[row][key] = value
    with pytest.raises(ValueError):
        audit.extract_prices(catalog_html(rows))


def test_missing_or_duplicate_model_is_not_fallback_price():
    rows = catalog_rows()
    del rows["m1"]
    with pytest.raises(ValueError):
        audit.extract_prices(catalog_html(rows))
    rows = catalog_rows()
    rows["duplicate"] = deepcopy(rows["m1"])
    with pytest.raises(ValueError):
        audit.extract_prices(catalog_html(rows))


def test_audit_only_gets_fixed_public_pages_without_secrets(tmp_path, monkeypatch, capsys):
    config = ConfigManager(
        EnvSettings(
            _env_file=None,
            embedding_api_key="embedding-secret-fixture",
            rerank_api_key="rerank-secret-fixture",
            embedding_base_url="https://private.invalid/key-in-path-fixture",
            embedding_model="private-model-fixture",
            runs_retrieval_database_url="postgresql+asyncpg://private-user:secret@private.invalid/db",
        ),
        file_config=ConfigFile(),
    )
    monkeypatch.setattr(audit, "ConfigManager", lambda: config)
    requested = []

    def handler(request):
        assert request.method == "GET"
        assert str(request.url) in audit.SOURCES.values()
        assert "authorization" not in request.headers
        requested.append(str(request.url))
        return httpx.Response(200, text=catalog_html(catalog_rows()))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(audit.httpx, "Client", lambda **kwargs: client)
    out = tmp_path / "audit"
    audit.audit(out)
    assert requested == list(audit.SOURCES.values())
    report = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert not report["local_config"]["embedding"]["expected_endpoint_matches"]
    assert not report["local_config"]["embedding"]["expected_model_matches"]
    assert report["local_config"]["embedding"]["credentials_present"]
    assert report["model_api_calls"] == report["database_connections"] == 0
    output = capsys.readouterr().out + "".join(
        path.read_text(encoding="utf-8") for path in out.iterdir()
    )
    assert "secret" not in output
    assert "private.invalid" not in output
    assert "private-model-fixture" not in output
    for source in report["sources"].values():
        assert hashlib.sha256((out / source["file"]).read_bytes()).hexdigest() == source["sha256"]
    before = (out / "audit.json").read_bytes()
    with pytest.raises(FileExistsError):
        audit.audit(out)
    assert requested == list(audit.SOURCES.values())
    assert (out / "audit.json").read_bytes() == before


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql+asyncpg://fintrace_eval_ingest:secret@192.168.100.128:15432/fintrace_eval",
        "postgresql+asyncpg://fintrace_eval_readonly:secret@192.168.100.128:5432/fintrace_eval",
    ],
)
def test_p3_probe_rejects_writer_or_unregistered_target_before_connect(tmp_path, monkeypatch, dsn):
    monkeypatch.setattr(p3_probe, "ROOT", tmp_path)
    registration = registered("legacy-v1")
    directory = tmp_path / registration.private_directory
    directory.mkdir(parents=True)
    (directory / "runtime.env").write_text(f"FINTRACE_P3_READ_DATABASE_URL={dsn}", encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("未登记的目标或写角色不应发起连接")

    monkeypatch.setattr(p3_probe.psycopg, "connect", forbidden)
    result = p3_probe.probe(registration)
    assert result["status"] == "failed"
    assert result["reason"] == "registered_target_or_reader_mismatch"
    assert "secret" not in json.dumps(result)
