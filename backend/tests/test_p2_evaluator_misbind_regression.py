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


def _same_cell_fact(
    gold: GoldFact, *, logical: tuple[int, int], original: tuple[int, int] | None
) -> dict:
    """构造一条来源事实：逻辑格=(table,row) 覆盖 logical，original_coordinates 覆盖 original。"""
    src = gold.sources[0]
    fact = gold.model_dump()
    fact["value"] = gold.value
    fact["fact_id"] = "00000000-0000-4000-8000-000000000000"
    fact["source"] = {
        "table_ordinal": logical[0],
        "row": logical[1],
        "col": src.col,
        "cell_id": "00000000-0000-4000-8000-000000000001",
        "chunk_id": "00000000-0000-4000-8000-000000000002",
        "document_sha256": "0" * 64,
        "page": src.page,
        "bbox": src.bbox,
    }
    if original is not None:
        fact["source"]["original_coordinates"] = {
            "table_ordinal": original[0],
            "row": original[1],
            "col": src.col,
        }
    fact["source_errors"] = []
    return fact


def test_source_matching_accepts_both_coordinate_conventions():
    """同一物理格的两套坐标约定都必须算命中（2026-10-03 首次正式验收 100 条误判的回归）。

    logical=gold 来源坐标（v3 冻结金标准 930/930 独立回读的约定）而 original_coordinates
    指向续表物理格时，值对格也对；original=gold 来源坐标（已消费 AAPL 续表回归的约定）
    而逻辑格指向合并后位置时，同样命中。两套坐标是同一物理格的两种记法，page+bbox 不变。
    """
    gold = _yili_gold(SEALED_RECLASSIFIED_CASES[0])
    src = gold.sources[0]
    stitched = (src.table_ordinal + 1, src.row - 4)
    v3_shape = score_case(
        gold, [_same_cell_fact(gold, logical=(src.table_ordinal, src.row), original=stitched)]
    )
    assert v3_shape["status"] == "match", v3_shape
    aapl_shape = score_case(
        gold, [_same_cell_fact(gold, logical=stitched, original=(src.table_ordinal, src.row))]
    )
    assert aapl_shape["status"] == "match", aapl_shape


def test_source_matching_still_rejects_other_physical_cell():
    """兼容两套约定不放宽错绑：逻辑格与原格都不命中 gold 物理格就是 severe。"""
    gold = _yili_gold(SEALED_RECLASSIFIED_CASES[0])
    src = gold.sources[0]
    other = (src.table_ordinal, src.row + 1)
    result = score_case(
        gold, [_same_cell_fact(gold, logical=other, original=(src.table_ordinal + 1, src.row - 3))]
    )
    assert result["status"] == "mismatch", result
    assert result["serious_errors"] == ["gold_source_mismatch"], result
    # bbox 不同也是异格：坐标即使碰巧相同，page/bbox 仍逐位核对。
    fact = _same_cell_fact(gold, logical=(src.table_ordinal, src.row), original=None)
    fact["source"]["bbox"] = [0.0, 0.0, 1.0, 1.0]
    shifted = score_case(gold, [fact])
    assert shifted["status"] == "mismatch", shifted
    assert shifted["serious_errors"] == ["gold_source_mismatch"], shifted


def test_misbound_scan_sees_original_coordinates_convention():
    """原格约定下身份错绑仍被扫出：gold 物理格出现在别的口径里 = caliber_mismatch。"""
    gold = _yili_gold(SEALED_RECLASSIFIED_CASES[0])
    src = gold.sources[0]
    stitched = (src.table_ordinal + 1, src.row - 4)
    fact = _same_cell_fact(gold, logical=stitched, original=(src.table_ordinal, src.row))
    fact["scope"] = "parent"
    result = score_case(gold, [fact])
    assert result["status"] == "mismatch", result
    assert result["serious_errors"] == ["caliber_mismatch"], result
