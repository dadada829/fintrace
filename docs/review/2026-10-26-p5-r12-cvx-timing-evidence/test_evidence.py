"""真实 SEC 元数据、脚本变体、年报日期契约和旧意见保护检查。"""

# ruff: noqa: S101
import copy
import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import BASE, PRIVATE, ROOT, sha
from qualify import filing_metadata, variant_proof

from app.diligence.contracts import AnalysisPeriod, NarrativeSource
from app.diligence.datasets import DatasetManifest
from app.diligence.inputs import Disclosure, PolicyChangeContext, ReviewReceipt
from app.runs.canonical import canonical_args_sha256


@pytest.fixture(scope="module")
def actual():
    return (
        (PRIVATE / "filing-index.html").read_text(encoding="utf-8"),
        json.loads((PRIVATE / "submissions.json").read_bytes()),
        (ROOT / "backend/var/p5-r09-research-20261024/cvx.htm").read_bytes(),
        (PRIVATE / "current-original.htm").read_bytes(),
    )


def test_two_official_views_identify_exact_annual_filing(actual):
    metadata = filing_metadata(*actual[:2], 6061316)
    assert metadata["source_disclosed_on"] == metadata["available_on"] == "2026-02-24"
    assert metadata["acceptance_timestamp_utc"] == "2026-02-24T20:03:12.000Z"
    assert metadata["exact_issuer_adoption_date"] is None
    assert metadata["first_public_event_disclosure_date"] is None


def test_only_footer_differs_and_static_bytes_match_index(actual):
    proof = variant_proof(*actual[2:])
    assert not proof["raw_hashes_equal"]
    assert proof["static_html_bytes"] == 6061316
    assert (proof["frozen_footer_bytes"], proof["current_footer_bytes"]) == (107, 109)


def test_changed_financial_body_cannot_be_hidden_by_footer_normalization(actual):
    changed = actual[3].replace(b"Income Taxes", b"Other Taxes ", 1)
    with pytest.raises(ValueError, match="字节不同"):
        variant_proof(actual[2], changed)


@pytest.mark.parametrize("change", ["nonempty_script", "different_script_type", "missing_footer"])
def test_unsupported_footer_is_not_normalized(actual, change):
    current = actual[3]
    if change == "nonempty_script":
        current = current.replace(b"></script></body></html>", b">alert(1)</script></body></html>")
    elif change == "different_script_type":
        current = current.replace(
            b'<script type="text/javascript"', b'<script type="application/javascript"'
        )
    else:
        current = current[: current.rfind(b"<script ")]
    with pytest.raises(ValueError, match="文末空脚本"):
        variant_proof(actual[2], current)


@pytest.mark.parametrize(
    "field,value",
    [
        ("accessionNumber", "other"),
        ("form", "10-Q"),
        ("reportDate", "2024-12-31"),
        ("primaryDocument", "other.htm"),
        ("filingDate", "2026-02-23"),
    ],
)
def test_different_filing_is_rejected(actual, field, value):
    data = copy.deepcopy(actual[1])
    rows = data["filings"]["recent"]
    i = rows["accessionNumber"].index("0000093410-26-000078")
    rows[field][i] = value
    with pytest.raises(ValueError):
        filing_metadata(actual[0], data, 6061316)


def test_other_issuer_is_rejected(actual):
    data = copy.deepcopy(actual[1])
    data["cik"] = 40545
    with pytest.raises(ValueError, match="主体 CIK"):
        filing_metadata(actual[0], data, 6061316)


def test_wrong_index_size_is_not_treated_as_equal_raw_bytes(actual):
    with pytest.raises(ValueError, match="正文大小"):
        filing_metadata(actual[0], actual[1], len(actual[2]))


def test_agreed_future_date_still_fails_information_cutoff(actual):
    data = copy.deepcopy(actual[1])
    rows = data["filings"]["recent"]
    i = rows["accessionNumber"].index("0000093410-26-000078")
    rows["filingDate"][i] = "2026-10-19"
    index = actual[0].replace('class="info">2026-02-24<', 'class="info">2026-10-19<')
    with pytest.raises(ValueError, match="截止范围"):
        filing_metadata(index, data, 6061316)


def engineering_disclosure(disclosed_on):
    event = json.loads((BASE / "event-proposal.json").read_bytes())
    raw = event["source_block"]["text"]
    source = NarrativeSource(
        doc_id=uuid5(NAMESPACE_URL, "cvx-timing-engineering-doc"),
        file_sha256=event["source_sha256"],
        chunk_id=uuid5(NAMESPACE_URL, "cvx-timing-engineering-chunk"),
        block_ids=(uuid5(NAMESPACE_URL, "cvx-timing-engineering-block"),),
        start=0,
        end=len(raw),
        raw_text=raw,
        raw_sha256=sha(raw.encode()),
        source_anchor=event["source_block"]["source_anchor"],
    )
    context = PolicyChangeContext(
        event_key=event["event_key"],
        timing="effective_in_period",
        effective_period=AnalysisPeriod.model_validate(event["effective_reporting_period"]),
        impact_measurement="realized",
        disclosed_on=disclosed_on,
        source_start=0,
        source_end=len(raw),
        annotation_actor="codex-engineering-fixture",
        annotation_version="cvx-source-date-boundary-v1",
    )
    data = {
        "entity_id": str(uuid5(NAMESPACE_URL, "cvx-timing-engineering-entity")),
        "period": AnalysisPeriod.model_validate(event["reporting_period"]),
        "rule_code": "R12",
        "source": source,
        "classification": "policy_changed",
        "material": None,
        "change_context": context,
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=canonical_args_sha256(
            {
                k: v.model_dump(mode="json") if hasattr(v, "model_dump") else v
                for k, v in data.items()
            }
        ),
        actor="codex-engineering-fixture",
        version="cvx-source-date-boundary-v1",
        mode="qualified_automatic",
        reason="真实原文的工程日期校验；不作为本人意见或业务回执",
    )
    return Disclosure(**data, receipt=receipt)


def test_source_filing_date_satisfies_existing_disclosure_contract():
    value = engineering_disclosure("2026-02-24")
    assert value.change_context.disclosed_on.isoformat() == "2026-02-24"
    assert value.material is None and value.receipt.actor == "codex-engineering-fixture"


def test_earlier_event_date_cannot_replace_this_annual_source_date():
    with pytest.raises(ValueError, match="年报披露日期不能早于报告期末"):
        engineering_disclosure("2025-05-02")


def test_old_documents_and_family_count_are_preserved():
    prior = json.loads(
        (
            ROOT
            / "docs/review/2026-10-25-p5-r10-comparability-evidence/dataset-with-comparability.json"
        ).read_bytes()
    )
    successor = json.loads((BASE / "dataset-with-r12-timing.json").read_bytes())
    DatasetManifest.model_validate(successor)
    assert successor["documents"][:59] == prior["documents"]
    assert len(successor["documents"]) == 60
    assert len({d["family"] for d in successor["documents"]}) == 48


def test_incidental_search_excerpts_are_excluded_not_used_as_case_sources():
    records = json.loads((BASE / "web-research-exposure.json").read_bytes())["records"]
    assert len({r["entity_key"] for r in records} - {"93410"}) == 5
    assert all(
        r["exclude_entity_from_unseen"]
        and not r["full_body_opened"]
        and not r["used_for_case_calculation"]
        for r in records
    )


def test_old_major_notice_scope_is_preserved_without_new_user_claim():
    scope = json.loads((BASE / "prior-question-scope.json").read_bytes())
    assert "重大会计政策变更单独提醒" in scope["relevant_original_question_exact"]
    assert scope["response_exact"] == "已核对原文 值得提醒"
    assert not scope["new_independent_judgment"] and not scope["new_metadata_human_verified"]
    assert not scope["receipt_issued"]


def test_proposal_does_not_invent_adoption_day_or_receipt():
    event = json.loads((BASE / "event-proposal.json").read_bytes())
    assert (
        event["exact_issuer_adoption_date"] is event["first_public_event_disclosure_date"] is None
    )
    assert event["material"] is None and not event["receipt_issued"]
    assert len(event["supporting_blocks"]) == 2
