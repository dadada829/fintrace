"""分位数口径和无效观测不能静默进入基线。"""

import pytest
from scripts.p6_governance_latency_summary import summarize


@pytest.mark.parametrize("values,p50,p95", [(list(range(1, 51)), 25, 48), ([9, 3, 1, 7, 5], 5, 9)])
def test_nearest_rank_quantiles(values, p50, p95):
    result = summarize(values)
    assert result["p50_ns"] == p50 and result["p95_ns"] == p95
    assert result["samples"] == len(values)


@pytest.mark.parametrize("values", [[], [0], [-1], [True], [1.5]])
def test_invalid_measurements_are_rejected(values):
    with pytest.raises(ValueError):
        summarize(values)
