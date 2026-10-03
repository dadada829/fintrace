"""评测器错绑判定的双向回归：合法母公司事实不替代缺失合并身份，原格错绑必严重。

用例全部是**纯计分语义**（构造返回集，不跑生产抽取），因此不依赖任何在途
生产修复，pre-commit 暂存态（stash 未暂存改动后）同样成立。
封存依据：docs/reviews/2026-10-03-p2-no-data-diagnosis.md 的 rescore_status_changes——
评测器曾把 12 条"合法母公司事实在场、合并身份缺失"的 case 误判为口径 mismatch。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p2_gold_contract import GoldFact  # noqa: E402
from scripts.p2_gold_eval import score_case  # noqa: E402

FIXTURES = ROOT / "backend/tests/fixtures/p2/first-core-regressions-v1"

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


def _parent_answer(gold):
    """同指标同期间的合法母公司事实：来源在母公司报表（table 153），与 gold 原格无关。

    no_data 判定不比较数值，因此 value 沿用 gold 值不影响语义。
    """
    return {
        **gold.model_dump(),
        "scope": "parent",
        "source": {"table_ordinal": 153, "row": 1, "col": 2, "page": 91, "bbox": None},
        "source_errors": [],
    }


@pytest.mark.parametrize("case_id", SEALED_RECLASSIFIED_CASES)
def test_sealed_parent_facts_do_not_answer_missing_consolidated_cases(case_id):
    gold = _yili_gold(case_id)
    result = score_case(gold, [_parent_answer(gold)])
    assert result["status"] == "no_data", case_id
    assert not result["serious_errors"], case_id


@pytest.mark.parametrize(
    ("field", "wrong"),
    [
        ("scope", "parent"),
        ("currency", "USD"),
        ("period_end", "flipped"),
        ("period_type", "duration"),
    ],
    ids=("scope", "currency", "period_end", "period_type"),
)
@pytest.mark.parametrize("case_id", SEALED_RECLASSIFIED_CASES)
def test_sealed_gold_cell_misbound_in_any_dimension_stays_severe(case_id, field, wrong):
    """gold 原格被错绑成母公司/币种/期间/期间类型，任一维度都必须触发严重错口径。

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
