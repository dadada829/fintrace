"""显式数值变换的确定性闸门；未实现的表达式/换算不能退化为原值查询。"""

from __future__ import annotations

import re

from app.rag.models import ParsedQuery, ProbeReason

_EXPRESSION_RE = re.compile(
    r"\b(?:divide|multiply)\b[^.!?;]*\bby\b"
    r"|\bsubtract\b[^.!?;]*\bfrom\b"
    r"|\badd\b[^.!?;]*\bto\b|除以|乘以|减去|加上",
    re.IGNORECASE,
)
_OUTPUT_RE = re.compile(
    r"\b(?:express|convert)\b[^.!?;]*\b(?:in|into|to)\s+(?P<unit>[^.!?;]+)",
    re.IGNORECASE,
)
_OUTPUT_CN_RE = re.compile(r"(?:换算为|换算成|折算为|转换为)\s*(?P<unit>[^。？！；]+)")
_NATIVE_RE = re.compile(
    r"(?:the\s+)?(?:report['’]s\s+)?(?:original|native)(?:\s+report)?\s+units?"
    r"|(?:报告)?原(?:始)?单位",
    re.IGNORECASE,
)
# 全短语匹配：不能把 'millions of credits' 当货币的百万单位。
_UNIT_RE = re.compile(
    r"(?:(?P<currency>USD|CNY|RMB|HKD|EUR|美元|人民币|港元|欧元)\s*)?"
    r"(?P<scale>thousands?|millions?|billions?|千元|万元|百万元|亿元|元|dollars?)"
    r"(?:\s+(?P<suffix>USD|CNY|RMB|HKD|EUR|美元|人民币|港元|欧元))?",
    re.IGNORECASE,
)
_SCALES = {
    "thousand": 1000,
    "thousands": 1000,
    "千元": 1000,
    "million": 1000000,
    "millions": 1000000,
    "百万元": 1000000,
    "billion": 1000000000,
    "billions": 1000000000,
    "亿元": 1000000000,
    "万元": 10000,
    "元": 1,
    "dollar": 1,
    "dollars": 1,
}
_CURRENCIES = {"RMB": "CNY", "人民币": "CNY", "美元": "USD", "港元": "HKD", "欧元": "EUR"}


def parse_numeric_request(query: str) -> tuple[bool, str | None]:
    """只识别明确的操作要求；普通原单位提问不改变现有路由。"""
    expression = bool(_EXPRESSION_RE.search(query))
    match = _OUTPUT_RE.search(query) or _OUTPUT_CN_RE.search(query)
    unit = match.group("unit").strip() if match else None
    if unit and _NATIVE_RE.fullmatch(unit):
        unit = None
    return expression, unit


def _unit_identity(unit: str) -> tuple[int, str | None] | None:
    match = _UNIT_RE.fullmatch(unit)
    if not match:
        return None
    currencies = {
        _CURRENCIES.get(v.upper(), v.upper())
        for v in (match.group("currency"), match.group("suffix"))
        if v
    }
    if len(currencies) > 1:
        return None
    if match.group("scale").lower() in ("dollar", "dollars") and (
        not currencies or not currencies <= {"USD", "HKD"}
    ):
        # dollars 带币种语义：不能只按 scale=1，把人民币原值当美元。
        # 未声明具体币种时也不从来源自动补成用户的换算目标。
        return None
    return _SCALES[match.group("scale").lower()], next(iter(currencies), None)


def numeric_request_gap(
    parsed: ParsedQuery, *, scale: int | None = None, currency: str | None = None
) -> tuple[ProbeReason, str] | None:
    """原生同单位可交付；未知单位/未执行换算/任意表达式明确拒绝答数。

    scale=None 只检查请求本身；最终数值槽还须核对量级和币种。
    不把 'x / (x-x)' 伪称为已执行计算：任意表达式尚无执行器。
    """
    if parsed.unsupported_expression:
        return (
            ProbeReason.UNSUPPORTED_EXPRESSION,
            "请求包含尚未支持的算术表达式；未验证分母及全部输入，不能返回原始指标值",
        )
    if parsed.requested_output_unit is None:
        return None
    target = _unit_identity(parsed.requested_output_unit)
    if target is None:
        return (
            ProbeReason.OUTPUT_UNIT_UNKNOWN,
            f"请求的输出单位无法确定：{parsed.requested_output_unit}；未提供可执行的定义或换算",
        )
    target_scale, target_currency = target
    if scale is not None and (
        scale != target_scale or (target_currency and currency != target_currency)
    ):
        return (
            ProbeReason.OUTPUT_UNIT_CONVERSION_UNSUPPORTED,
            "请求的输出量级或币种与原值不同；尚未执行可验证换算，不能返回原始金额",
        )
    return None
