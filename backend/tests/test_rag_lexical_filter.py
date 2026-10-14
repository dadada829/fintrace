"""吸收律覆盖数字、空白、转义与未知语法；过滤不能替代原评分词项。"""

from itertools import product

import pytest

from app.rag.lexical_filter import absorbed_or_filter


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("'profit' & '2025' | 'profit' | ' '", "' ' | 'profit'"),
        ("('a' & 'b') | ('c' & 'd') | 'a' | 'c'", "'a' | 'c'"),
        ("(('a') & 'b') | ('a') | 'a'", "'a'"),
        ("'foo' | 'foo' | 'bar'", "'bar' | 'foo'"),
        ("'a|b' & 'x&y' | 'a|b'", "'a|b'"),
        (r"'can\'t' & '2025' | 'can\'t'", r"'can\'t'"),
        ("'a''b' & '2025' | 'a''b'", "'a''b'"),
    ],
)
def test_native_or_query_keeps_exact_unique_atoms(original, expected):
    assert absorbed_or_filter(original) == expected
    assert absorbed_or_filter(expected) == expected


@pytest.mark.parametrize(
    "original",
    [
        "'a' & 'b'",
        "'a':* | 'a'",
        "'a':A | 'a'",
        "!'a' | 'a'",
        "'a' <-> 'b' | 'a'",
        "'a' & 'b' | 'c'",
        "('a' | 'b') & 'c' | 'a'",
        "'a' |",
        "| 'a'",
        "'a' | '",
        "('a' | 'b'",
        "'a' | 'b')",
        "",
        "garbage | 'a'",
    ],
)
def test_unknown_or_nonabsorbed_query_is_preserved(original):
    assert absorbed_or_filter(original) == original


def test_absorption_keeps_matches_for_every_boolean_assignment_including_no_match():
    value = "'text' & '2025' | 'text' | ' '"
    assert absorbed_or_filter(value) == "' ' | 'text'"
    for text, numeric, whitespace in product((False, True), repeat=3):
        assert ((text and numeric) or text or whitespace) == (text or whitespace)
    value = "'a' & 'b' | 'c' & 'd' | 'a' | 'c'"
    assert absorbed_or_filter(value) == "'a' | 'c'"
    for a, b, c, d in product((False, True), repeat=4):
        assert ((a and b) or (c and d) or a or c) == (a or c)
