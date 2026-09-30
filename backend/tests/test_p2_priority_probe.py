"""PDF 样本的报表标题页未命中时，探针必须显式失败。"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p2_priority_probe  # noqa: E402


def test_selected_page_probe_rejects_empty_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(p2_priority_probe, "selected_pages", lambda _path: set())

    with pytest.raises(p2_priority_probe.StatementPagesNotFoundError, match="显式使用 --full"):
        p2_priority_probe.parse_pages(Path("unmatched-title.pdf"), full=False)


def test_full_probe_does_not_depend_on_statement_title_match(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_call(_path: Path) -> set[int]:
        raise AssertionError("full parse must not call selected_pages")

    monkeypatch.setattr(p2_priority_probe, "selected_pages", unexpected_call)

    assert p2_priority_probe.parse_pages(Path("report.pdf"), full=True) is None


def test_statement_page_selection_ignores_english_titles_repeated_below_page_heading() -> None:
    repeated_contents_title = ("Consolidated Income Statement", SimpleNamespace(y0=220))
    actual_page_title = ("Consolidated Income Statement", SimpleNamespace(y0=42))
    chinese_statement_title = ("合并利润表", SimpleNamespace(y0=220))

    assert not p2_priority_probe._has_statement_title_at_top([repeated_contents_title], 842)
    assert p2_priority_probe._has_statement_title_at_top([actual_page_title], 842)
    assert p2_priority_probe._has_statement_title_at_top([chinese_statement_title], 842)


@pytest.mark.parametrize(
    "title",
    [
        "合并及公司资产负债表",
        "2024 年度合并及公司利润表",
        "一、合并资产负债表",
        "2、母公司现金流量表",
        "2、合并年初到报告期末利润表",
        "3、合并年初到报告期末现金流量表",
        "1 、合并资产负债表",
        "2024 年 12 月 31 日银行资产负债表",
        "Consolidated Income Statement",
        "Consolidated Statement of Financial Position",
        "Consolidated Statement of Changes in Equity",
        "Consolidated Statement of Cash Flows",
    ],
)
def test_statement_heading_recognizes_real_a_share_title_shapes(title: str) -> None:
    assert p2_priority_probe.is_statement_heading(title)


@pytest.mark.parametrize("text", ["资产负债表日后事项", "本公司资产负债表日", "净利润表"])
def test_statement_heading_rejects_note_prose(text: str) -> None:
    assert not p2_priority_probe.is_statement_heading(text)
