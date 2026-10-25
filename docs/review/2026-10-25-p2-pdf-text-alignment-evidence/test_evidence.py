"""独立重放拒收年度错配和相邻报表混入。"""

# 证据目录中的 pytest 测试沿用 backend/tests 的断言约定。
# ruff: noqa: S101

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("pdf_alignment_verify", BASE / "verify.py")
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


def test_replay_matches_three_frozen_derivatives():
    outputs = verify.build()
    assert len(outputs) == 3
    for name, raw in outputs.items():
        assert (BASE / name).read_bytes() == raw


@pytest.mark.parametrize("change", ["prior_year_value", "prior_year_scale", "adjacent_statement"])
def test_current_success_does_not_hide_wrong_prior_year_or_merged_page(change):
    original_read = Path.read_bytes

    def changed_read(path):
        raw = original_read(path)
        if path != BASE / "native-okta.json":
            return raw
        result = json.loads(raw)
        if change == "adjacent_statement":
            result["statement_page_tables"][-1]["pages"].append(154)
        else:
            candidate = next(
                c
                for c in result["candidates"]
                if c["metric_code"] == "total_revenue"
                and c["period_end"] == "2025-01-31"
                and not c["missing"]
            )
            if change == "prior_year_value":
                candidate["value"] = "2263"
            else:
                candidate["scale"] = 1000
        return verify.encoded(result)

    message = "独立主表" if change == "adjacent_statement" else "年度归属"
    with patch.object(Path, "read_bytes", changed_read), pytest.raises(ValueError, match=message):
        verify.build()
