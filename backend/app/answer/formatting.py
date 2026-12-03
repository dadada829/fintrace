"""仅格式化已经裁决的数值，不选择证据或执行财务计算。"""

from decimal import ROUND_HALF_UP, Decimal, localcontext

from app.api.schemas.retrieve import AnswerSlotModel, EvidenceItemModel
from app.facts.metric_dict import by_code
from app.rag.models import ANNUAL_YOY_FORMULA


def annual_trend_sentence(direction: str) -> str:
    return {
        "rising": "所选期间逐年上升。",
        "falling": "所选期间逐年下降。",
        "flat": "所选期间各年金额持平。",
        "non_decreasing": "所选期间金额上升，部分相邻年度持平。",
        "non_increasing": "所选期间金额下降，部分相邻年度持平。",
        "mixed": "所选期间金额有升有降。",
    }[direction]


_CURRENCY = {
    "AUD": "澳元",
    "BRL": "巴西雷亚尔",
    "CAD": "加元",
    "CHF": "瑞士法郎",
    "CLP": "智利比索",
    "CNY": "元人民币",
    "DKK": "丹麦克朗",
    "EUR": "欧元",
    "GBP": "英镑",
    "HKD": "港元",
    "INR": "印度卢比",
    "JPY": "日元",
    "KRW": "韩元",
    "MXN": "墨西哥比索",
    "NOK": "挪威克朗",
    "NZD": "新西兰元",
    "SEK": "瑞典克朗",
    "SGD": "新加坡元",
    "TWD": "新台币",
    "USD": "美元",
    "ZAR": "南非兰特",
}
_SCOPE = {"consolidated": "合并口径", "parent": "母公司口径"}
_AMOUNT_UNITS = {
    "元",
    "千",
    "万",
    "百万",
    "千万",
    "亿",
    "千元",
    "万元",
    "百万元",
    "亿元",
    "thousand",
    "million",
    "billion",
}


def exact_value(slot: AnswerSlotModel) -> Decimal:
    value = Decimal(slot.value)
    with localcontext() as context:
        context.prec = max(context.prec, len(value.as_tuple().digits) + len(str(slot.scale)))
        return value * slot.scale


def is_currency_amount(unit: str, currency: str | None) -> bool:
    return bool(currency and (unit == currency or unit in _AMOUNT_UNITS))


def _decimal_text(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _display_amount(value: Decimal, currency: str) -> str:
    unit = _CURRENCY.get(currency, currency)
    with localcontext() as context:
        context.prec = max(context.prec, len(value.as_tuple().digits) + 4, value.adjusted() + 4)
        for divisor, prefix in ((100_000_000, "亿"), (10_000, "万")):
            if value.copy_abs() >= divisor:
                scaled = value / divisor
                rounded = scaled.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                approximate = "约 " if rounded != scaled else ""
                return f"{approximate}{_decimal_text(rounded)} {prefix}{unit}"
    return f"{_decimal_text(value)} {unit}"


def _display_value(slot: AnswerSlotModel, exact: Decimal) -> str:
    unit = slot.unit.strip()
    if slot.currency and is_currency_amount(unit, slot.currency):
        return _display_amount(exact, slot.currency)
    if unit == "ratio":
        with localcontext() as context:
            context.prec = max(context.prec, len(exact.as_tuple().digits) + 2)
            return f"{_decimal_text(exact * 100)}%"
    if unit in {"percent", "%", "百分比"}:
        return f"{_decimal_text(exact)}%"
    if unit == "per_share" and slot.currency:
        label = _CURRENCY.get(slot.currency, slot.currency)
        return f"{_decimal_text(exact)} {label}/股"
    label = {"percentage_point": "个百分点", "shares": "股", "bps": "基点"}.get(unit, unit)
    if unit in {"percentage_point", "shares", "bps"}:
        return f"{_decimal_text(exact)} {label}"
    currency = f" {slot.currency}" if slot.currency else ""
    scale = f"（原始倍率 {slot.scale}）" if slot.scale != 1 else ""
    return f"{_decimal_text(Decimal(slot.value))} {unit}{currency}{scale}"


def _period(item: EvidenceItemModel) -> str:
    if item.period_type == "point_in_time" and item.period_end and not item.period_start:
        return f"截至 {item.period_end}，"
    if item.period_start and item.period_end:
        return f"{item.period_start} 至 {item.period_end}，"
    if item.period_end:
        return f"期末日期为 {item.period_end}，"
    return ""


def numeric_sentence(slot: AnswerSlotModel, item: EvidenceItemModel, exact: Decimal) -> str:
    metric = by_code(item.metric_code) if item.metric_code else None
    name = metric.name_cn if metric else item.label or item.metric_code or "数值"
    scope = _SCOPE.get(item.scope or "")
    qualifier = f"（{scope}）" if scope else ""
    display = _display_value(slot, exact)
    if slot.source_type == "calc":
        annual_yoy = item.calc_formula == ANNUAL_YOY_FORMULA
        if metric and (metric.is_computed or annual_yoy) and slot.unit == "ratio":
            multiple = metric.code == "current_ratio"
            with localcontext() as context:
                context.prec = max(
                    context.prec, len(exact.as_tuple().digits) + 6, exact.adjusted() + 6
                )
                shown = (exact if multiple else exact * 100).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            unit = " 倍" if multiple else "%"
            result = f"{name}{qualifier}同比增长率" if annual_yoy else f"{name}{qualifier}"
            return f"{_period(item)}{result}按可回查输入计算为 {shown:.2f}{unit}。"
        result_label = {
            "current - base": "两期差额",
            "current / base - 1": "两期变动率",
        }.get(item.calc_formula or "", "结果")
        return f"按可回查的输入计算，{result_label}为 {display}。"
    if slot.source_type == "table":
        return f"{_period(item)}报告表格显示，{name}{qualifier}为 {display}。"
    return f"{_period(item)}{name}{qualifier}为 {display}。"
