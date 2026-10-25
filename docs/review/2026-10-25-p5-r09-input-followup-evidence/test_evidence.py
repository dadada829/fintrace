"""最终完整原件测量不可因错口径、金额漂移或手补商誉而通过。"""

# ruff: noqa: S101

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import records, validate


def test_actual_five_case_denominator():
    assert validate(records()) == ["N1", "N2", "N3", "N4"]


@pytest.mark.parametrize(
    "change", ["authority", "value", "scale", "parent_scope", "manual_goodwill"]
)
def test_native_boundaries_cannot_be_relaxed(change):
    values = copy.deepcopy(records())
    fact = values["N2"]["current_r09_candidates"][0]
    if change == "authority":
        fact["source_authority"] = "unknown"
    elif change == "value":
        fact["value"] = "4569"
    elif change == "scale":
        fact["scale"] = 1000
    elif change == "parent_scope":
        values["N5"]["current_r09_candidates"][1]["scope"] = "consolidated"
    else:
        invented = copy.deepcopy(values["N5"]["current_r09_candidates"][0])
        invented.update(metric_code="goodwill", value="83074")
        values["N5"]["current_r09_candidates"].append(invented)
    with pytest.raises(ValueError):
        validate(values)
