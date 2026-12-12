"""Test the frozen roster and first-attempt evidence collected for G2."""

import json
import sys
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest

from app.conversations.resolver import SelectedDocument
from app.conversations.schemas import SourceIdentity

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_g2_run_pair import (
    PlannedCase,
    collect,
    qualify_roster,
    read_cases,
    validate_admission,
)

DOC = UUID("70000000-0000-0000-0000-000000000001")
REQUEST = json.dumps({"allowed_doc_ids": [str(DOC)], "query": "营业收入是多少？"}).encode()


def test_order_alternates_per_group_and_tampering_blocks_collection(tmp_path):
    manifest = {"cases": []}
    grants = {}
    for i, group in enumerate(["natural_gap", "direct_control"] * 12):
        key = f"case-{i}"
        manifest["cases"].append(
            {
                "id": key,
                "group": group,
                "issuer": "600001",
                "request_sha256": sha256(REQUEST).hexdigest(),
            }
        )
        grants[key] = str(DOC)
        (tmp_path / key).mkdir()
        (tmp_path / key / "request.json").write_bytes(REQUEST)
    reports = {DOC: SimpleNamespace(ticker="600001")}
    cases = read_cases(manifest, grants, reports, tmp_path)
    assert [case.order for case in cases[:4]] == [
        ("off", "on"),
        ("off", "on"),
        ("on", "off"),
        ("on", "off"),
    ]
    assert all(case.body == REQUEST and case.grant == DOC for case in cases)

    (tmp_path / "case-23" / "request.json").write_bytes(REQUEST + b"\n")
    with pytest.raises(ValueError, match="request bytes differ"):
        read_cases(manifest, grants, reports, tmp_path)


def test_provisional_roster_can_check_fewer_than_twelve_gaps(tmp_path):
    key = "case-1"
    (tmp_path / key).mkdir()
    (tmp_path / key / "request.json").write_bytes(REQUEST)
    manifest = {
        "cases": [
            {
                "id": key,
                "group": "natural_gap",
                "issuer": "600001",
                "request_sha256": sha256(REQUEST).hexdigest(),
            }
        ]
    }
    grants = {key: str(DOC)}
    reports = {DOC: SimpleNamespace(ticker="600001")}
    cases = read_cases(manifest, grants, reports, tmp_path, provisional=True)
    assert [case.key for case in cases] == [key]
    with pytest.raises(ValueError, match="at least 12 frozen natural gaps"):
        read_cases(manifest, grants, reports, tmp_path)


@pytest.mark.parametrize("fails", [False, True])
async def test_collect_writes_the_first_exact_attempt_and_never_overwrites(tmp_path, fails):
    sent = []
    response = b'{ "data": null }\n'

    def handle(request):
        sent.append(request.content)
        assert request.headers["X-FinTrace-Answer-View"] == "1"
        if fails:
            raise httpx.ReadError("offline")
        return httpx.Response(503, content=response)

    target = tmp_path / "receipt"
    case = PlannedCase("case-1", "natural_gap", DOC, REQUEST, ("off", "on"))
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle),
        base_url="http://isolated",
    ) as client:
        status = await collect(client, "/answers", case, "test-token", target, 1)
        with pytest.raises(FileExistsError):
            await collect(client, "/answers", case, "test-token", target, 1)
    receipt = json.loads((target / "http.json").read_bytes())
    body = (target / "response.json").read_bytes()
    assert sent == [REQUEST] and (target / "request.json").read_bytes() == REQUEST
    assert receipt["attempt"] == 1 and receipt["response_sha256"] == sha256(body).hexdigest()
    assert (status, receipt["transport_error"], body) == (
        (None, "ReadError", b"") if fails else (503, None, response)
    )
    assert "test-token" not in (target / "http.json").read_text(encoding="utf-8")


def test_independent_admission_requires_signoff_for_this_manifest(monkeypatch):
    signed = {
        "candidate_engineering_manifest_sha256": "a" * 64,
        "gold_sha256": "b" * 64,
        "run_manifest_sha256": "c" * 64,
        "signed_report_sha256": {"600001-2025": "d" * 64},
    }
    monkeypatch.setattr(
        "scripts.fintrace_v1_g2_run_pair.verify_intake",
        lambda *_: signed,
    )
    args = SimpleNamespace(
        engineering=False, qualify_only=False, handoff=Path("sources"), signoff=Path("signed")
    )
    manifest = {
        "identity": {"candidate_sha256": "a" * 64, "gold_sha256": "b" * 64},
        "cases": [
            {
                "group": "negative",
                "negative_kind": "same_value_distinct_cells",
                "expected_complete": False,
            }
        ],
    }
    reports = {DOC: SimpleNamespace(ticker="600001", fiscal_year=2025, sha256="d" * 64)}
    assert validate_admission(args, {}, manifest, "c" * 64, reports)["mode"] == "independent"
    with pytest.raises(ValueError, match="independent signoff"):
        validate_admission(args, {}, manifest, "e" * 64, reports)
    manifest["cases"][0].pop("negative_kind")
    with pytest.raises(ValueError, match="same-value distinct-cell negative"):
        validate_admission(args, {}, manifest, "c" * 64, reports)
    signed["run_manifest_sha256"] = None
    with pytest.raises(ValueError, match="independent signoff"):
        validate_admission(args, {}, manifest, "c" * 64, reports)
    args.qualify_only = True
    assert (
        validate_admission(args, {}, manifest, "c" * 64, reports)["mode"]
        == "independent_qualification"
    )
    signed["run_manifest_sha256"] = "e" * 64
    with pytest.raises(ValueError, match="independent signoff"):
        validate_admission(args, {}, manifest, "c" * 64, reports)


async def test_fact_qualification_uses_resolved_identity_across_report_versions(monkeypatch):
    entity = UUID(int=50)
    source = SourceIdentity(
        doc_id=DOC,
        document_hash="d" * 64,
        source_version=1,
        parser_version="0.1.0",
        locator_version="locator-v1",
    )
    document = SelectedDocument(source, entity, calendar_year_end=True)

    async def selected(*_):
        return (document,)

    async def admitted(_, profile, documents):
        return documents

    module = "scripts.fintrace_v1_g2_run_pair"
    monkeypatch.setattr(f"{module}.load_selected", selected)
    monkeypatch.setattr(f"{module}.admit_reports", admitted)
    cases = [
        PlannedCase(
            key,
            group,
            DOC,
            json.dumps({"allowed_doc_ids": [str(DOC)], "query": question}).encode(),
            ("off", "on"),
        )
        for key, group, question in [
            ("absent", "natural_gap", "2025年合并口径资产总计是多少？"),
            ("paraphrase", "natural_gap", "2025年合并口径总资产是多少？"),
            ("wrong-edition", "natural_gap", "2025年合并口径营业收入是多少？"),
            ("not-direct", "direct_control", "2025年合并口径营业收入是多少？"),
            ("direct", "direct_control", "2025年合并口径负债合计是多少？"),
            ("out-of-range", "natural_gap", "2021年合并口径应收账款是多少？"),
        ]
    ]
    fact = {
        "superseded_by": None,
        "scope": "consolidated",
        "entity_id": entity,
        "period_end": date(2025, 12, 31),
        "period_precision": "exact",
        "xbrl_agreement": "no_data",
    }
    facts = [
        fact | {"metric_code": "total_assets", "doc_id": DOC, "superseded_by": UUID(int=51)},
        fact
        | {
            "metric_code": "total_revenue",
            "doc_id": UUID(int=52),
            "currency": "USD",
        },
        fact
        | {
            "metric_code": "total_liabilities",
            "doc_id": DOC,
            "currency": "CNY",
            "period_type": "point_in_time",
            "period_start": None,
        },
    ]
    profile = SimpleNamespace(
        metric_codes={
            "total_assets",
            "total_revenue",
            "total_liabilities",
            "accounts_receivable_net",
        },
    )
    result = await qualify_roster(
        None,
        frozenset({source}),
        facts,
        cases,
        profile,
        {DOC: SimpleNamespace(fiscal_year=2025)},
    )
    assert result["qualified_natural_gaps"] == result["qualified_direct_controls"] == 1
    assert {row["id"]: row["status"] for row in result["cases"]} == {
        "absent": "qualified",
        "paraphrase": "duplicate_natural_gap",
        "wrong-edition": "active_fact_exists",
        "not-direct": "same_report_fact_missing",
        "direct": "qualified",
        "out-of-range": "not_a_supported_value_query",
    }
