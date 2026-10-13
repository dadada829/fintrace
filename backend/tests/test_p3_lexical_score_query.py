"""评分词项实验的保守范围与转义；真实分值等价另由公开实库全匹配行核验。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.p3_lexical_score_query import unique_or_score_query


@pytest.mark.parametrize(
    "value",
    [
        "'a' & 'a'",
        "('a' | 'b') & 'c'",
        "'a':* | 'a'",
        "'a':AB | 'a'",
        "!'a' | 'a'",
        "'a' <-> 'a'",
        "",
        "('a' | 'a'",
        "'a' | 'a')",
    ],
)
def test_unknown_flags_non_or_root_or_unbalanced_tree_keep_original(value):
    result = unique_or_score_query(value)
    assert result.value == value and not result.reduced


@pytest.mark.parametrize(
    "value,expected",
    [
        ("'a' & 'b' | 'a' | 'b'", "'a' | 'b'"),
        ("( 'a' & 'b' ) | 'a' | 'b'", "'a' | 'b'"),
        ("(( 'a' & 'b' ) | 'a' | 'b')", "'a' | 'b'"),
        ("' ' & '利润' & '2025' | ' ' | '利润' | ' '", "' ' | '2025' | '利润'"),
        (r"'a\'b' | 'a\'b' | 'x&y'", r"'a\'b' | 'x&y'"),
        (r"'a\\b' | 'a\\b' | 'a|b'", r"'a\\b' | 'a|b'"),
        ("'a''b' | 'a''b' | 'x'", "'a''b' | 'x'"),
        ("'a:*' | 'a:*' | 'b:AB'", "'a:*' | 'b:AB'"),
    ],
)
def test_or_rank_preserves_all_unique_quoted_operands_and_escape_bytes(value, expected):
    result = unique_or_score_query(value)
    assert result.reduced
    assert result.value == expected
    assert result.original_operands > result.unique_operands


def test_unique_or_query_keeps_original_order_and_value():
    value = "'c' | 'a' | 'b'"
    result = unique_or_score_query(value)
    assert result.value == value and result.reason == "already_unique"
