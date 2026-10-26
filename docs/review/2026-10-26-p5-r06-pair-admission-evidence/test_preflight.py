"""固定两案的原生候选与工程写入入口防错；不连数据库。"""

# 固定工程包模块先进入搜索路径；assert 仅用于测试。
# ruff: noqa: S101

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source

from app.ingest.parser import parse_document


@pytest.fixture(scope="module")
def actual():
    return {
        ticker: (
            source.original(ticker),
            parse_document(
                source.original(ticker), filename=source.case_spec(ticker)["source"]["file"]
            ),
        )
        for ticker in source.CIKS
    }


@pytest.mark.parametrize("ticker", ["GOOG", "NVDA"])
def test_actual_four_native_primary_candidates_are_complete(actual, ticker):
    raw, parsed = actual[ticker]
    candidates = source.selected(parsed, raw, ticker)
    assert len(candidates) == 4 and all(f.is_complete() for f in candidates)
    assert {f.metric_code for f in candidates} == {"total_revenue", "cfo_operating"}
    assert source.case_spec(ticker)["expected_duplicates"] == 0


@pytest.mark.parametrize("ticker", ["GOOG", "NVDA"])
def test_raw_source_mutation_is_rejected_before_using_candidates(actual, ticker):
    raw, parsed = actual[ticker]
    with pytest.raises(ValueError, match="登记原件"):
        source.selected(parsed, raw + b" ", ticker)


@pytest.mark.parametrize("ticker", ["GOOG", "NVDA"])
@pytest.mark.parametrize(
    "field,value", [("value", "0"), ("source_cell", [0, 0]), ("period_start", "2020-01-01")]
)
def test_reviewed_candidate_cannot_be_rebound_to_other_value_or_period(
    actual, ticker, field, value, monkeypatch
):
    raw, parsed = actual[ticker]
    changed = copy.deepcopy(source.case_spec(ticker))
    changed["expected"][0][field] = value
    monkeypatch.setattr(source, "case_spec", lambda _ticker: changed)
    with pytest.raises(ValueError, match="不唯一匹配"):
        source.selected(parsed, raw, ticker)


def test_owner_cannot_enter_engineering_write_path():
    assert source.actor()["sid"] != source.ENGINEERING_SID
    with pytest.raises(ValueError, match="真实 Windows 工程账户"):
        source.engineering_actor()


def test_same_batch_roles_and_exact_two_issuer_roster():
    spec = source.spec()
    assert source.CIKS == {"GOOG": "1652044", "NVDA": "1045810"}
    assert {c["source"]["ticker"] for c in spec["cases"]} == set(source.CIKS)
    assert source.plan()["writer_role"].startswith("p5_r06p_wr_")
    assert source.plan()["reader_role"].startswith("p5_r06p_ro_")
