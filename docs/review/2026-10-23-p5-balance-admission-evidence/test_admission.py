"""真实开发源格的语义、期间与倍率拒绝路径。"""
# ruff: noqa: S101

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, candidate, load, read_original, rows_for_source

from app.diligence.inputs import DiligenceInputs
from app.ingest.parser import parse_document


@pytest.fixture(scope="module")
def corpus():
    cases, specs, _ = load()
    pool = {
        key: (raw := read_original(spec), parse_document(raw, filename=key + ".html"))
        for key, spec in specs.items()
    }
    return cases, specs, pool


@pytest.mark.parametrize("key", ["tsla-2024", "tgt-2021", "tgt-2022", "kss-2021", "kss-2022"])
def test_reviewed_real_cells_produce_complete_candidates(corpus, key):
    cases, specs, pool = corpus
    raw, parsed = pool[key]
    rows = rows_for_source(cases, key)
    candidates = [candidate(parsed, raw, specs[key], role, cell) for role, cell in rows]
    assert len(candidates) == (1 if key.endswith("2021") else 4)
    assert all(c.is_complete() and c.currency == "USD" and c.scale == 1000000 for c in candidates)


def test_tesla_parent_equity_cannot_replace_consolidated_total(corpus):
    cases, specs, pool = corpus
    raw, parsed = pool["tsla-2024"]
    wrong = cases[0]["source_cells"]["parent_equity"]
    with pytest.raises(ValueError, match="概念"):
        candidate(parsed, raw, specs["tsla-2024"], "total_equity", wrong)


def test_wrong_period_cannot_relabel_a_real_cell(corpus):
    cases, specs, pool = corpus
    raw, parsed = pool["tsla-2024"]
    wrong = copy.deepcopy(cases[0]["source_cells"]["goodwill"])
    wrong["period"]["end"] = "2022-12-31"
    with pytest.raises(ValueError, match="完整期间"):
        candidate(parsed, raw, specs["tsla-2024"], "goodwill", wrong)


def test_kohls_scaled_dollars_cannot_be_used_as_display_value(corpus):
    cases, specs, pool = corpus
    raw, parsed = pool["kss-2022"]
    wrong = copy.deepcopy(cases[3]["source_cells"]["current_amount"])
    wrong["display_value"] = wrong["value"]
    with pytest.raises(ValueError, match="二次换算"):
        candidate(parsed, raw, specs["kss-2022"], "current_amount", wrong)


def test_foreign_file_hash_cannot_reuse_same_amount(corpus):
    cases, specs, pool = corpus
    raw, parsed = pool["tsla-2024"]
    wrong = copy.deepcopy(cases[0]["source_cells"]["goodwill"])
    wrong["source_sha256"] = cases[2]["source_sha256"]
    with pytest.raises(ValueError, match="源格"):
        candidate(parsed, raw, specs["tsla-2024"], "goodwill", wrong)


@pytest.mark.parametrize("key", ["tsla-2024", "tgt-2022", "kss-2022"])
def test_qualified_inputs_do_not_select_business_thresholds(key):
    inputs = DiligenceInputs.model_validate_json((OUT / key / "inputs.json").read_bytes())
    assert inputs.policy.goodwill_equity_threshold is None
    assert inputs.policy.inventory_days_increase is None
    assert inputs.policy.max_period_day_difference is None
    report = json.loads((OUT / key / "report.json").read_bytes())
    assert all(r["outcome"] == "unassessed" for r in report["rules"])
