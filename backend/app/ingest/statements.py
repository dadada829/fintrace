"""解析与事实权威度共享的报表标题识别。"""

import re

from app.ingest.normalize import normalize_text

# 全项目唯一一份报表标题正则：解析（parse_html_filing 的附近标题、PDF 的
# annotate_pdf_context）、报表分类（quality.match_anchors）与事实权威度
# （facts.authority）共用。2026-10-03 首次正式验收实测：pdf_context 曾另存
# 一份副本且已漂移——漏裸"公司"前缀（长城年报 PDF 文本层丢了"母"字，标题只剩
# "公司资产负债表"，母公司报表因此被缝进合并表）与英文复数/紧凑形态。两份合并
# 时以覆盖并集为准，新增形态必须来自真实样本并附回归测试。
STATEMENT_TITLE = re.compile(
    r"(?:consolidated\s+(?:balance\s+sheets?|statements?\s+of\s+"
    r"(?:(?:comprehensive\s+)?income|operations|earnings|cash\s+flows?|financial\s+position)))"
    r"|(?:(?:consolidated\s+)?(?:balance\s+sheets?|income\s+statement|"
    r"statement\s+of\s+financial\s+position|statements?\s+of\s+cash\s+flows?))"
    r"|(?:(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
    r"(?:年初(?:到|至)(?:本)?报告期末)?"
    r"(?:资产负债表|利润表|损益表|现金流量表))",
    re.I,
)

_PARENTHETICAL = re.compile(r"[（(][^（）()]*[）)]")


def consolidated_statement_heading(text: str) -> str | None:
    """独立集团报表标题容忍单词内部排版空白，不接受正文或附加限定。"""
    compact = re.sub(r"\s+", "", normalize_text(text)).casefold().rstrip(".:")
    if compact in {
        "consolidatedstatementofincome",
        "consolidatedstatementsofincome",
        "consolidatedstatementofoperations",
        "consolidatedstatementsofoperations",
        "consolidatedstatementofearnings",
        "consolidatedstatementsofearnings",
        "statementofconsolidatedincome",
        "statementsofconsolidatedincome",
        "statementofconsolidatedoperations",
        "statementsofconsolidatedoperations",
        "statementofconsolidatedearnings",
        "statementsofconsolidatedearnings",
        "consolidatedincomestatement",
        "consolidatedincomestatements",
        "consolidatedstatementsofoperationsandcomprehensiveincome(loss)",
    }:
        return "income"
    if compact in {"consolidatedbalancesheet", "consolidatedbalancesheets"}:
        return "balance"
    if compact in {
        "consolidatedstatementofcashflows",
        "consolidatedstatementsofcashflows",
        "statementofconsolidatedcashflows",
        "statementsofconsolidatedcashflows",
    }:
        return "cash_flow"
    if compact in {
        "notestoconsolidatedfinancialstatements",
        "notestotheconsolidatedfinancialstatements",
    }:
        return "notes"
    return None


def is_statement_title_line(text: str, core: str, *, registrant_name: str | None = None) -> bool:
    """整行是否就是一条（可带装饰的）报表标题行。

    裸标题（`Consolidated Statements of Operations`）恒真。带装饰的标题按
    2026-10-03 首次正式验收实测放宽：强生 10-K 的标题形如
    `Johnson & Johnson and subsidiaries consolidated statements of earnings
    (Dollars and Shares in Millions Except Per Share Amounts) (Note 1)`
    ——公司名前缀加括号注释。前缀必须与原报告显式 EntityRegistrantName 相同，
    可附带 and subsidiaries；没有唯一发行人元数据时只接受裸标题及括号装饰。
    正文和附注提及报表名称，即使以名称结尾，也不能得到主表权威度。
    """
    normalized = normalize_text(text).casefold().strip(" .:")
    # Numbered primary-statement headings are still standalone titles. Strip
    # only the list marker; the rest must pass the same exact-title checks.
    normalized = re.sub(r"^(?:[0-9]+|[一二三四五六七八九十]+)\s*[、．.]\s*", "", normalized)
    core = normalize_text(core).casefold().strip(" .:")
    if normalized == core:
        return True
    residual = _PARENTHETICAL.sub("", normalized).strip(" .:-—")
    if residual == core:
        return True
    if not registrant_name or not residual.endswith(" " + core):
        return False
    prefix = residual[: -len(core)].strip(" .:-")
    registrant = normalize_text(registrant_name).casefold().strip(" .:-")
    return prefix in {registrant, registrant + " and subsidiaries"}
