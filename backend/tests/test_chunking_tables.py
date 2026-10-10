"""表格切片的 golden 回归测试（ADR-0017 row_qi 配方）。

模板即契约：本文件的断言是**逐字**的——改模板措辞必须显式更新这里，
并意识到那意味着 chunks 全量重建 + 重跑 P3 评测基线。
"""

from __future__ import annotations

from app.chunking import ChunkType, chunk_table
from app.ingest import parse_html_filing

# 与 test_ingest_header 的三大表 fixture 同构（前导空行 + 期间行 + 数据行），
# 另含 'ASSETS:' 段落行（不带年份 → 年份启发式判为段落层）。
BS_FIXTURE = """
<html><body><table>
  <tr><td colspan="3"></td></tr>
  <tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td></tr>
  <tr><td>ASSETS:</td><td></td><td></td></tr>
  <tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td></tr>
  <tr><td>Total assets</td><td>364,980</td><td>352,583</td></tr>
  <tr><td>Total liabilities and shareholders&rsquo; equity</td><td>364,980</td><td>352,583</td></tr>
</table></body></html>
"""


def _bs_table():
    result = parse_html_filing(BS_FIXTURE.encode("utf-8"), filename="bs.htm")
    assert result.tables[0].header_rows == 3
    return result.tables[0]


class TestRowChunks:
    def test_golden_row_chunk_text(self):
        """逐字 golden：段落前缀 + 期间归因 + 值规范化 + 口径尾巴 + 问法后缀。"""
        chunks = chunk_table(_bs_table())
        target = next(
            c for c in chunks if c.chunk_type is ChunkType.ROW and "Total assets" in c.text
        )
        assert target.text == (
            "资产负债表。ASSETS: 下，Total assets："
            "September 27, 2025 为 364980；September 28, 2024 为 352583。"
            " 常见问法：Total assets 是多少？"
            "Total assets 在 September 27, 2025 是多少？"
        )

    def test_row_chunk_fields(self):
        chunks = chunk_table(_bs_table())
        rows = [c for c in chunks if c.chunk_type is ChunkType.ROW]
        assert [c.row_idx for c in rows] == [3, 4, 5]
        assert all(c.has_header_path for c in rows)

    def test_header_and_numberless_rows_produce_no_chunk(self):
        """表头行（0~2）与纯文字行不产片；数值行 3~5 产片。"""
        chunks = chunk_table(_bs_table())
        assert [c.row_idx for c in chunks if c.chunk_type is ChunkType.ROW] == [3, 4, 5]

    def test_question_suffix_without_period(self):
        """退化形态（无 header_path）：问法后缀没有期间子句。"""
        from app.ingest.models import TableData

        table = TableData(grid=[["Note 1", "5"]])
        chunks = chunk_table(table)
        assert chunks[0].text == "报表附注表。Note 1：5。 常见问法：Note 1 是多少？Note 1 是多少？"
        assert chunks[0].has_header_path is False


class TestIntroChunk:
    def test_golden_intro_chunk_text(self):
        chunks = chunk_table(_bs_table())
        intro = next(c for c in chunks if c.chunk_type is ChunkType.INTRO)
        assert intro.text == (
            "资产负债表。涵盖期间：September 27, 2025、September 28, 2024。段落：ASSETS:。"
        )
        assert intro.row_idx is None
        assert intro.has_header_path is True

    def test_no_intro_without_row_chunks(self):
        """全文字表（无数值行）不产任何片——空表的概况没有可概括的内容。"""
        from app.ingest.models import TableData

        table = TableData(grid=[["Some paragraph", "text only"]])
        assert chunk_table(table) == []


class TestYearHeuristicLevels:
    def test_section_without_colon_is_detected(self):
        """年份启发式（第二轮实测修正）：`Operating Activities` 不带冒号，
        仍是段落层——冒号规则会把它丢进期间层。"""
        from app.ingest.models import TableData

        table = TableData(
            grid=[
                ["", "2025", "2024"],
                ["Operating Activities", "", ""],
                ["Net income", "13,137", "10,649"],
            ],
            header_rows=2,
        )
        chunks = chunk_table(table)
        row = next(c for c in chunks if c.chunk_type is ChunkType.ROW and "Net income" in c.text)
        assert row.text.startswith("报表附注表。Operating Activities 下，Net income：")
        assert "2025 为 13137" in row.text
        intro = next(c for c in chunks if c.chunk_type is ChunkType.INTRO)
        assert "段落：Operating Activities" in intro.text
        assert "涵盖期间：2025、2024" in intro.text

    def test_bare_year_is_period_not_section(self):
        """裸年份（2025）必须落进期间层——反之段落前缀会变成数字垃圾。"""
        from app.ingest.models import TableData

        table = TableData(
            grid=[["", "2025", "2024"], ["Revenue", "868,687", "886,086"]],
            header_rows=1,
        )
        row = next(c for c in chunk_table(table) if c.chunk_type is ChunkType.ROW)
        assert "2025 为 868687" in row.text
        assert "2024 为 886086" in row.text

    def test_unknown_statement_kind_falls_back_instead_of_keyerror(self) -> None:
        """`statement_kind` 是落库字符串，不保证还在 KIND_CN 的四个键里。

        新增报表分类忘了同步 chunking 时，下标访问会让**整个摄取任务** KeyError
        崩掉，而它本该只是"上下文描述取不到"——退回 `报表附注表`，切片继续产出。
        """
        from app.ingest.models import TableData

        # 直接塞字符串：`tables.statement_kind` 是**落库字符串**，读回来不保证
        # 还是枚举成员（新增分类、旧版本写入的值都可能落在四个键之外）。
        table = TableData(
            grid=[["", "2025"], ["Revenue", "868,687"]],
            header_rows=1,
            statement_kind="segment",  # type: ignore[arg-type]
        )
        row = next(c for c in chunk_table(table) if c.chunk_type is ChunkType.ROW)
        assert row.text.startswith("报表附注表。")
