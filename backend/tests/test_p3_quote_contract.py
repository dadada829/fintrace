"""Task 3：原文引用与 Unicode/财务边界逐字冻结，规则漂移及旁路必须被拒绝。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_match_evidence as matcher  # noqa: E402
from scripts import p3_quote_contract as cli  # noqa: E402
from scripts.p3_build_quote_golden import build  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256, content_sha256  # noqa: E402
from scripts.p3_quote_contract import (  # noqa: E402
    DEFAULT_CATALOG,
    DEFAULT_CONTRACT,
    DEFAULT_GOLDEN,
    QuoteContract,
    QuoteGolden,
    load_frozen_contract,
    verify_contract,
)

from app.ingest import normalize  # noqa: E402
from app.rag import hydration  # noqa: E402

GOLDEN_BYTES = DEFAULT_GOLDEN.read_bytes()
GOLDEN = QuoteGolden.model_validate(json.loads(GOLDEN_BYTES))


@pytest.fixture
def data():
    contract = QuoteContract.model_validate(json.loads(DEFAULT_CONTRACT.read_bytes()))
    catalog = SourceCatalog.model_validate(json.loads(DEFAULT_CATALOG.read_bytes()))
    return contract, catalog


@pytest.mark.parametrize("case", GOLDEN.cases, ids=lambda case: case.case_id)
def test_quote_golden_is_exact_idempotent_and_hashes_utf8(case):
    raw = case.raw_quote
    assert hydration.normalize_quote(raw) == case.normalized_quote
    assert normalize.normalize_text(raw) == case.normalized_quote
    assert hydration.normalize_quote(case.normalized_quote) == case.normalized_quote
    assert hydration.quote_hash(case.normalized_quote) == case.quote_sha256
    assert content_sha256(case.normalized_quote.encode("utf-8")) == case.quote_sha256
    assert case.raw_quote == raw


def test_complete_frozen_contract_and_real_source_binding(data):
    contract, catalog = data
    result = verify_contract(contract, GOLDEN_BYTES, catalog)
    assert result["cases"] == 101 and result["real_source_cases"] == 39
    assert result["boundary_variants"] == 62
    assert result["character_map_entries"] == 12
    assert result["unicode_whitespace_codepoints"] == 29
    assert not result["formal_acceptance"]
    assert load_frozen_contract()["contract_sha256"] == (
        "81d95d67c4e2b591b541b83bcd63eafd7cf21a66bda9940b4e8e034a3027c7f3"
    )
    actual = {c.source_unit_key for c in GOLDEN.cases if c.origin == "real_source"}
    assert actual == {u.key for u in catalog.units}


@pytest.mark.parametrize(
    "model,name",
    (
        (QuoteContract, "quote-contract-v1.schema.json"),
        (QuoteGolden, "quote-golden-v1.schema.json"),
    ),
)
def test_quote_schemas_are_frozen(model, name):
    assert (
        json.loads((ROOT / "docs/evaluation/p3" / name).read_bytes()) == model.model_json_schema()
    )


@pytest.mark.parametrize(
    "change",
    (
        "character_map",
        "punctuation_pattern",
        "whitespace_pattern",
        "function",
        "version",
        "alias",
        "whitespace_set",
    ),
)
def test_same_version_runtime_drift_is_rejected(data, monkeypatch, change):
    contract, catalog = data
    if change == "character_map":
        monkeypatch.setitem(normalize._PUNCTUATION_MAP, "\u2019", "")
    elif change == "punctuation_pattern":
        monkeypatch.setattr(normalize, "_PUNCTUATION_RE", re.compile("'"))
    elif change == "whitespace_pattern":
        monkeypatch.setattr(normalize, "_WHITESPACE_RE", re.compile(" +"))
    elif change == "version":
        monkeypatch.setattr(hydration, "QUOTE_NORMALIZATION_VERSION", "quote-norm-v2")
    elif change == "whitespace_set":
        monkeypatch.setattr(cli.sys, "maxunicode", 127)
    else:

        def lowercase(text):
            return normalize.normalize_text(text).lower()

        monkeypatch.setattr(
            hydration, "normalize_text" if change == "alias" else "normalize_quote", lowercase
        )
    with pytest.raises(ValueError):
        verify_contract(contract, GOLDEN_BYTES, catalog)


def test_rehashing_wrong_rules_does_not_make_them_runtime_valid(data):
    contract, catalog = data
    raw = contract.model_dump(mode="json")
    raw["rules"]["character_map"]["\u2019"] = ""
    raw["rules_sha256"] = canonical_sha256(raw["rules"])
    forged = QuoteContract.model_validate(raw)
    with pytest.raises(ValueError, match="漂移"):
        verify_contract(forged, GOLDEN_BYTES, catalog)


def test_golden_bytes_and_catalog_cannot_drift(data):
    contract, catalog = data
    with pytest.raises(ValueError, match="golden 字节"):
        verify_contract(contract, GOLDEN_BYTES + b" ", catalog)
    with pytest.raises(ValueError, match="冻结原文"):
        verify_contract(
            contract, GOLDEN_BYTES, catalog.model_copy(update={"parser_version": "other"})
        )


@pytest.mark.parametrize("mutation", ("raw_source", "expected_normalization"))
def test_resigned_golden_still_requires_real_raw_quote_and_behavior(data, mutation):
    contract, catalog = data
    raw = GOLDEN.model_dump(mode="json")
    if mutation == "raw_source":
        raw["cases"][0]["raw_quote"] += " "
    else:
        item = next(c for c in raw["cases"] if c["case_id"] == "case-preserved")
        item["normalized_quote"] = item["normalized_quote"].lower()
        item["quote_sha256"] = content_sha256(item["normalized_quote"].encode())
    encoded = (json.dumps(raw, ensure_ascii=False, indent=2) + "\n").encode()
    resigned = contract.model_copy(update={"golden_sha256": content_sha256(encoded)})
    with pytest.raises(ValueError):
        verify_contract(resigned, encoded, catalog)


@pytest.mark.parametrize("model,missing", ((QuoteContract, "rules_sha256"), (QuoteGolden, "cases")))
def test_required_freeze_fields_cannot_be_omitted(data, model, missing):
    contract, _ = data
    raw = (contract if model is QuoteContract else GOLDEN).model_dump(mode="json")
    raw.pop(missing)
    with pytest.raises(ValidationError):
        model.model_validate(raw)


def test_quote_normalization_keeps_semantic_differences():
    for left, right in (
        ("Café", "Cafe\u0301"),
        ("１３３，０５０", "133,050"),
        ("USD", "usd"),
        ("133\u200b,050", "133,050"),
        ("September 27,2025", "September 27, 2025"),
        ("133,050", "-133,050"),
        ("12.5", "12.5%"),
        ("133,050", "(133,050)"),
    ):
        assert hydration.quote_hash(hydration.normalize_quote(left)) != hydration.quote_hash(
            hydration.normalize_quote(right)
        )
    assert normalize.parse_number("１３３，０５０") == normalize.parse_number("133,050")


def test_initial_builder_cannot_overwrite_and_is_reproducible(tmp_path):
    result = build(tmp_path)
    assert result["cases"] == 101
    assert (tmp_path / "quote-contract.json").read_bytes() == DEFAULT_CONTRACT.read_bytes()
    assert (tmp_path / "quote-golden.json").read_bytes() == GOLDEN_BYTES
    before = (tmp_path / "quote-contract.json").read_bytes()
    with pytest.raises(ValueError, match="拒绝覆盖"):
        build(tmp_path)
    assert (tmp_path / "quote-contract.json").read_bytes() == before


def test_cli_invalid_contract_has_controlled_failure(tmp_path, monkeypatch, capsys):
    missing = tmp_path / "missing.json"
    monkeypatch.setattr(sys, "argv", ["p3_quote_contract.py", "--contract", str(missing)])
    assert cli.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "invalid_quote_contract" and not result["formal_acceptance"]


def test_match_entrypoint_refuses_quote_drift_before_candidate_reads(monkeypatch, capsys):
    def reject():
        raise ValueError("quote drift")

    monkeypatch.setattr(matcher, "load_frozen_contract", reject)
    fixtures = ROOT / "backend/tests/fixtures/p3"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "p3_match_evidence.py",
            str(fixtures / "public-gold-v2.json"),
            "--access-manifest",
            str(fixtures / "public-gold-v2.access.json"),
            "--catalog",
            str(fixtures / "not-read.json"),
            "--candidates",
            str(fixtures / "not-read.json"),
        ],
    )
    assert matcher.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["error_type"] == "ValueError" and not result["formal_acceptance"]
