"""解析与事实权威度共享的报表标题识别。"""

import re

# 全项目唯一一份报表标题正则：解析（parse_html_filing 的附近标题、PDF 的
# annotate_pdf_context）、报表分类（quality.match_anchors）与事实权威度
# （facts.authority）共用。2026-10-03 首次正式验收实测：pdf_context 曾另存
# 一份副本且已漂移——漏裸"公司"前缀（长城年报 PDF 文本层丢了"母"字，标题只剩
# "公司资产负债表"，母公司报表因此被缝进合并表）与英文复数/紧凑形态。两份合并
# 时以覆盖并集为准，新增形态必须来自真实样本并附回归测试。
STATEMENT_TITLE = re.compile(
    r"(?:consolidated\s+(?:balance\s+sheets?|statements?\s+of\s+"
    r"(?:income|operations|earnings|cash\s+flows?|financial\s+position)))"
    r"|(?:(?:consolidated\s+)?(?:balance\s+sheets?|income\s+statement|"
    r"statement\s+of\s+financial\s+position|statements?\s+of\s+cash\s+flows?))"
    r"|(?:(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
    r"(?:年初(?:到|至)(?:本)?报告期末)?"
    r"(?:资产负债表|利润表|损益表|现金流量表))",
    re.I,
)

_PARENTHETICAL = re.compile(r"[（(][^（）()]*[）)]")


def is_statement_title_line(text: str, core: str) -> bool:
    """整行是否就是一条（可带装饰的）报表标题行。

    裸标题（`Consolidated Statements of Operations`）恒真。带装饰的标题按
    2026-10-03 首次正式验收实测放宽：强生 10-K 的标题形如
    `Johnson & Johnson and subsidiaries consolidated statements of earnings
    (Dollars and Shares in Millions Except Per Share Amounts) (Note 1)`
    ——公司名前缀加括号注释。去掉括号装饰后剩余部分必须以标题短语**结尾**
    （前缀只允许是发布方名）；正文里提及报表名（"see our consolidated
    statements of earnings for details"）不以标题结尾，不当锚点。
    """
    normalized = text.lower().strip(" .:")
    core = core.lower().strip(" .:")
    if normalized == core:
        return True
    residual = _PARENTHETICAL.sub("", normalized).strip(" .:-—")
    return residual == core or residual.endswith(" " + core)
