"""来源标识年份不得覆盖真实问句期间；保留范围、显式参数及重排输入。"""

import json
import sys
import zipfile
from datetime import date
from functools import lru_cache
from pathlib import Path
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_calibration_inputs import load_eligibility_supplement, load_supplement
from scripts.p3_gold_contract import content_sha256

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.evaluation import _constraints_view
from app.rag.models import ComparisonKind
from app.rag.query_analysis import ExplicitConstraints, analyze, retrieval_query

ROOT = Path(__file__).resolve().parents[2]
DOC = UUID("222ca8df-f03f-42fa-968f-a1c2d32e5e7b")
ACTUAL_TRAIN = [
    r
    for r in [*load_supplement(), *load_eligibility_supplement()]
    if r["control"]["split"] == "train"
]


@lru_cache
def frozen_index():
    directory = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"
    index = json.loads((directory / "calibration-measurement-v2-results-index.json").read_bytes())
    return directory, {r["path"]: r for r in index["members"]}


def frozen_json(name):
    directory, members = frozen_index()
    record = members[name]
    with zipfile.ZipFile(directory / record["part"]) as archive:
        raw = archive.read(name)
    assert content_sha256(raw) == record["sha256"]
    return json.loads(raw)


@lru_cache
def actual_requests():
    return {r["query_id"]: r for r in frozen_json("run/inputs.json")["cases"]}


@pytest.mark.parametrize("row", ACTUAL_TRAIN, ids=lambda r: r["control"]["control_id"])
def test_actual_approved_train_questions_use_requested_2028_not_source_2024(row):
    request = RetrieveRequest.model_validate(
        actual_requests()[row["control"]["control_id"]]["request"]
    )
    parsed = _parse(request)
    assert parsed.constraints.period is not None
    assert parsed.constraints.period.period_start == date(2028, 1, 1)
    assert parsed.constraints.period.period_end == date(2028, 12, 31)
    assert parsed.constraints.allowed_doc_ids == frozenset(request.allowed_doc_ids)
    assert parsed.query == request.query
    assert retrieval_query(parsed) == request.query


def test_all_100_frozen_train_positive_constraints_remain_exactly_equal():
    checked = 0
    for index in range(135):
        row = frozen_json(f"run/samples/{index:03d}.json")
        assert row["split"] == "train" and row["path"] == "rerank"
        if not row["nominal_positive"]:
            continue
        body = RetrieveRequest.model_validate(actual_requests()[row["query_id"]]["request"])
        parsed = _parse(body)
        assert _constraints_view(parsed) == row["bundle"]["constraints"], row["query_id"]
        assert parsed.intent.value == row["bundle"]["intent"], row["query_id"]
        checked += 1
    assert checked == 100


@pytest.mark.parametrize(
    "query",
    [
        "仅使用冻结的 ashare-600276-2024 报告，说明市场风险披露。",
        "Using only the frozen aapl-2025 report, describe market-risk disclosure.",
    ],
)
def test_source_year_is_not_used_as_an_undeclared_question_period(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.constraints.period is None
    assert parsed.sources["period"].value == "missing"
    assert parsed.query == query


@pytest.mark.parametrize(
    "query",
    [
        "仅使用冻结的 corp-2024-03-31 报告，2028年13月99日总资产是多少？",
        "Using only the frozen corp-2024-03-31 report, total assets at 2028-13-99?",
    ],
)
def test_invalid_body_date_cannot_fall_back_to_a_source_date(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.constraints.period is None
    assert parsed.sources["period"].value == "ambiguous"


def test_quarter_and_comparison_ignore_a_date_and_quarter_inside_the_source_name():
    query = (
        "Using only the frozen annual-q4-2024-03-31 report, 2028年二季度营业收入同比增长率是多少？"
    )
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    period = parsed.constraints.period
    assert period is not None
    assert (period.period_start, period.period_end) == (date(2028, 4, 1), date(2028, 6, 30))
    comparison = parsed.comparison
    assert comparison is not None and comparison.kind is ComparisonKind.YOY
    assert comparison.base_period is not None
    assert (comparison.base_period.period_start, comparison.base_period.period_end) == (
        date(2027, 4, 1),
        date(2027, 6, 30),
    )


def test_explicit_endpoint_still_dominates_the_body_rule():
    parsed = analyze(
        "仅使用冻结的 corp-2024-03-31 报告，2028年12月31日总资产是多少？",
        explicit=ExplicitConstraints(allowed_doc_ids={DOC}, period_end=date(2027, 6, 30)),
    )
    period = parsed.constraints.period
    assert period is not None and period.period_start is None
    assert period.period_end == date(2027, 6, 30)
    assert parsed.sources["period"].value == "explicit"


def test_conflicting_partial_explicit_quarter_still_requires_clarification():
    parsed = analyze(
        "Using only the frozen corp-2024-03-31 report, 2028Q4 营业收入是多少？",
        explicit=ExplicitConstraints(allowed_doc_ids={DOC}, period_end=date(2028, 9, 30)),
    )
    assert parsed.constraints.period is None
    assert parsed.sources["period"].value == "ambiguous"


def test_ordinary_question_without_a_scope_prefix_keeps_its_period():
    parsed = analyze("2024年营业收入是多少？", explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.constraints.period is not None
    assert parsed.constraints.period.period_end == date(2024, 12, 31)
