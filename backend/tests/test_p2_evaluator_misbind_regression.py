"""评测器错绑判定的双向回归：合法母公司事实不替代缺失合并身份，原格错绑必严重。

直接重放首跑封存的完整伊利查询输出，不重跑生产抽取或改写历史成绩。
负例只改变事实身份，原格保持不变，不能用 no_data 掩盖原格错绑。
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p2_gold_contract import GoldFact  # noqa: E402
from scripts.p2_gold_eval import score_case  # noqa: E402

FIXTURES = ROOT / "backend/tests/fixtures/p2/first-core-regressions-v1"
SEALED_QUERY = json.loads((FIXTURES / "yili-sealed-query.json").read_bytes())

# 2026-10-03 诊断重分类的 12 条封存 case（6 个合并口径资产负债表科目 × 两年）。
SEALED_RECLASSIFIED_CASES = (
    "ashare-600887-2024-cash_and_equivalents-2024",
    "ashare-600887-2024-cash_and_equivalents-2023",
    "ashare-600887-2024-inventories-2024",
    "ashare-600887-2024-inventories-2023",
    "ashare-600887-2024-other_current_assets-2024",
    "ashare-600887-2024-other_current_assets-2023",
    "ashare-600887-2024-property_plant_equipment-2024",
    "ashare-600887-2024-property_plant_equipment-2023",
    "ashare-600887-2024-intangible_assets-2024",
    "ashare-600887-2024-intangible_assets-2023",
    "ashare-600887-2024-deferred_tax_assets-2024",
    "ashare-600887-2024-deferred_tax_assets-2023",
)


def _yili_gold(case_id):
    data = json.loads((FIXTURES / "ashare-600887-2024.json").read_bytes())
    return GoldFact.model_validate(next(f for f in data["facts"] if f["case_id"] == case_id))


def test_query_fixture_is_the_complete_immutable_first_run_output():
    evidence = SEALED_QUERY["evidence"]
    payload = b"".join((ROOT / p["path"]).read_bytes() for p in evidence["parts"])
    assert hashlib.sha256(payload).hexdigest() == evidence["details_sha256"]
    original = json.loads(payload)
    assert SEALED_QUERY["actual_facts"] == [
        f for f in original["actual_facts"] if f["document_id"] == "ashare-600887-2024"
    ]
    assert set(SEALED_QUERY["case_ids"]) == set(SEALED_RECLASSIFIED_CASES)


@pytest.mark.parametrize("case_id", SEALED_RECLASSIFIED_CASES)
def test_sealed_parent_facts_do_not_answer_missing_consolidated_cases(case_id):
    gold = _yili_gold(case_id)
    actual = SEALED_QUERY["actual_facts"]
    parents = [
        f
        for f in actual
        if f["scope"] == "parent"
        and f["metric_code"] == gold.metric_code
        and f["period_end"] == gold.period_end
    ]
    assert len(parents) == 1 and not parents[0]["source_errors"]
    result = score_case(gold, actual)
    assert result["status"] == "no_data", case_id
    assert not result["serious_errors"], case_id
    assert score_case(gold, [])["status"] == "no_data"


@pytest.mark.parametrize(
    ("field", "wrong"),
    [
        ("metric_code", "total_assets"),
        ("scope", "parent"),
        ("currency", "USD"),
        ("unit", "千"),
        ("scale", 1000),
        ("period_start", "2023-01-01"),
        ("period_end", "flipped"),
        ("period_type", "duration"),
    ],
)
@pytest.mark.parametrize("case_id", SEALED_RECLASSIFIED_CASES)
def test_sealed_gold_cell_misbound_in_any_dimension_stays_severe(case_id, field, wrong):
    """gold 原格的八维身份任一维度错绑，都必须触发严重错口径。

    period_end 错绑是双向回归补出的漏洞：该事实不落入 broad（同 metric + 同
    period_end），错绑判定若只扫 broad 会把它静默放行成 no_data。
    """
    gold = _yili_gold(case_id)
    actual = gold.model_dump()
    if field == "period_end":
        actual["period_end"] = "2023-12-31" if gold.period_end == "2024-12-31" else "2024-12-31"
    else:
        actual[field] = wrong
    actual["source"] = gold.sources[0].model_dump()
    actual["source_errors"] = []
    result = score_case(gold, [actual])
    assert result["status"] == "mismatch", (case_id, field)
    assert result["serious_errors"] == ["caliber_mismatch"], (case_id, field)
