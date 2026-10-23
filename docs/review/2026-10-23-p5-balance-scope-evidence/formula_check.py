"""用精确有理数独立复算七个真实案例，核对Decimal28舍入，不评定业务标签。"""

import argparse
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
CASES = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1/cases.json"


def usd(cell):
    value = Fraction(cell["value"])
    return value if cell.get("value_unit") == "USD" else value * cell["scale"]


def actual_days(period):
    return (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days + 1


def decimal_value(value):
    with localcontext() as context:
        context.prec = 50
        return Decimal(value.numerator) / Decimal(value.denominator)


def build():
    raw = CASES.read_bytes()
    cases = json.loads(raw)
    checks = []
    for case in cases:
        facts = case["source_cells"]
        if case["rule_code"] == "R09":
            ratio = Fraction(facts["goodwill"]["value"]) / Fraction(facts["total_equity"]["value"])
            if Fraction(facts["parent_equity"]["value"]) + Fraction(facts["noncontrolling_equity"]["value"]) != Fraction(facts["total_equity"]["value"]):
                raise ValueError("合并权益组件不等于分母")
            error = abs(decimal_value(ratio) - Decimal(case["goodwill_equity_ratio"]))
        elif case["rule_code"] in {"R07", "R08"}:
            if case["rule_code"] == "R07":
                balances = case["customer_receivables"]
                opening, shared, closing = [Fraction(balances[k]["value_usd"]) for k in ["prior_opening", "shared_balance", "current_closing"]]
            else:
                opening, shared, closing = [usd(facts[k]) for k in ["prior_opening", "shared_balance", "current_closing"]]
            before = (opening + shared) / 2 / usd(facts["prior_amount"]) * actual_days(case["prior_period"])
            after = (shared + closing) / 2 / usd(facts["current_amount"]) * actual_days(case["period"])
            error = max(abs(decimal_value(before) - Decimal(case["prior_turnover_days"])),
                        abs(decimal_value(after) - Decimal(case["current_turnover_days"])),
                        abs(decimal_value(after - before) - Decimal(case["days_increase"])))
        else:
            raise ValueError("未登记的算式")
        if error >= Decimal("1e-24"):
            raise ValueError("精确有理数与已发布算式不符")
        checks.append({"display_id": case["display_id"], "rule_code": case["rule_code"],
                       "exact_rational_recomputation": "passed", "max_decimal_error": str(error)})
    if len(checks) != 7:
        raise ValueError("实际比较分母不是七项")
    return (json.dumps({"cases_sha256": hashlib.sha256(raw).hexdigest(), "passed": len(checks),
                        "total": len(cases), "cases": checks,
                        "method": "Fraction精确有理数，按完整日期重新算天数，独立核对Decimal28舍入；不增加原披露经济精度。"},
                       ensure_ascii=False, indent=2) + "\n").encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = build()
    target = OUT / "independent-formula-check.json"
    if args.check:
        if target.read_bytes() != raw:
            raise ValueError("独立算式比对与封存不符")
    else:
        target.write_bytes(raw)
    print("精确有理数独立算式核对7/7通过。")
