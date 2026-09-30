"""解析与事实权威度共享的报表标题识别。"""

import re

STATEMENT_TITLE = re.compile(
    r"(?:consolidated\s+(?:balance\s+sheets?|statements?\s+of\s+"
    r"(?:income|operations|earnings|cash\s+flows?|financial\s+position)))"
    r"|(?:(?:合并(?:及(?:母公司|公司))?|母公司|银行|公司)"
    r"(?:年初(?:到|至)(?:本)?报告期末)?"
    r"(?:资产负债表|利润表|损益表|现金流量表))",
    re.I,
)
