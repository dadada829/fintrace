"""P7 创建前置纯函数回归：服务端预算天花板。"""

from types import SimpleNamespace

from app.diligence.input_access import _check_ceiling
from app.errors import ValidationError


def _grant(**limits):
    return SimpleNamespace(
        budget_limits={"tokens": "10", "tool_calls": "2", "replans": "1", **limits}
    )


def test_ceiling_allows_equal_or_lower_request():
    _check_ceiling(_grant(), {"tokens": "10", "tool_calls": "2", "replans": "1"})
    _check_ceiling(_grant(), {"tokens": "0", "tool_calls": "0", "replans": "0"})


def test_ceiling_rejects_any_dimension_over_limit():
    try:
        _check_ceiling(_grant(), {"tokens": "11", "tool_calls": "0", "replans": "0"})
    except ValidationError as error:
        assert "天花板" in str(error)
        assert error.details["over_budget"]["tokens"] == {
            "requested": "11",
            "ceiling": "10",
        }
    else:
        raise AssertionError("超预算必须拒绝")


def test_ceiling_requires_all_three_dimensions():
    try:
        _check_ceiling(_grant(), {"tokens": "1"})
    except ValidationError as error:
        assert "budget_limits" in str(error) or "缺少维度" in str(error)
    else:
        raise AssertionError("缺少预算维度必须拒绝")
