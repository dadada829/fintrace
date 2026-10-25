"""独立读取原件 iXBRL 复核十二源金额，保留精度差及尚未取得的判断。"""

from __future__ import annotations

import html
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, ROOT, encoded, read_source, sha, write_new

from app.ingest.layout import html_blocks

ATTR = re.compile(r'([\w:]+)="([^"]*)"')
FACT = re.compile(r"<ix:nonfraction\b([^>]*)>(.*?)</ix:nonfraction>", re.I | re.S)
CONTEXT = re.compile(r"<xbrli:context\b([^>]*)>(.*?)</xbrli:context>", re.I | re.S)
UNIT = re.compile(r"<xbrli:unit\b([^>]*)>(.*?)</xbrli:unit>", re.I | re.S)


def attributes(text):
    return {key.casefold(): html.unescape(value) for key, value in ATTR.findall(text)}


def inline_values(raw, issuer):
    text = raw.decode("utf-8")
    contexts = {}
    for header, body in CONTEXT.findall(text):
        attrs = attributes(header)
        if re.search(r"xbrldi:(?:explicitmember|typedmember)", body, re.I):
            continue
        identifier = re.search(
            r"<xbrli:identifier\b[^>]*>(.*?)</xbrli:identifier>", body, re.I | re.S
        )
        start = re.search(r"<xbrli:startdate>\s*(\d{4}-\d\d-\d\d)\s*</", body, re.I)
        end = re.search(r"<xbrli:enddate>\s*(\d{4}-\d\d-\d\d)\s*</", body, re.I)
        if not identifier or identifier[1].strip().lstrip("0") != issuer or not start or not end:
            continue
        contexts[attrs["id"]] = (start[1], end[1])
    units = set()
    for header, body in UNIT.findall(text):
        measures = re.findall(r"<xbrli:measure\b[^>]*>(.*?)</xbrli:measure>", body, re.I | re.S)
        if [m.strip() for m in measures] == ["iso4217:USD"] and "divide" not in body.casefold():
            units.add(attributes(header)["id"])
    facts = []
    for header, body in FACT.findall(text):
        a = attributes(header)
        if a.get("contextref") not in contexts or a.get("unitref") not in units:
            continue
        if a.get("xsi:nil") == "true":
            continue
        number = (
            html.unescape(re.sub(r"<[^>]+>", "", body)).replace(",", "").replace("\xa0", "").strip()
        )
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", number):
            continue
        value = Fraction(number) * Fraction(10) ** int(a.get("scale", "0"))
        if a.get("sign") == "-":
            value = -value
        facts.append(
            {
                "concept": a.get("name", "").split(":")[-1],
                "period": contexts[a["contextref"]],
                "usd": value,
            }
        )
    return facts


def validate_cases(cases):
    if [(c["display_id"], c["rule_code"]) for c in cases] != [
        ("C1", "R06"),
        ("C2", "R06"),
        ("C3", "R06"),
        ("C4", "R12"),
    ]:
        raise ValueError("固定四项分母不符")
    metadata = {"C1": "N1", "C2": "N3", "C3": "N4", "C4": "N2"}
    native = 0
    exact_values = 0
    math = []
    for case in cases:
        expected, raw = read_source(metadata[case["display_id"]])
        if case["source"] != expected:
            raise ValueError("来源身份或原件摘要变化")
        if (
            case["proposed_label"] is not None
            or case["review_actor"] is not None
            or case["runtime_admitted"]
        ):
            raise ValueError("未取得的判断或准入不得预填")
        if case["rule_code"] == "R12":
            block = case["source_block"]
            matches = [
                b
                for b in html_blocks(raw.decode("utf-8"))
                if b.source_anchor == block["source_anchor"]
            ]
            if (
                len(matches) != 1
                or matches[0].text != block["text"]
                or sha(block["text"].encode()) != case["block_sha256"]
            ):
                raise ValueError("采用及影响原文或锚点不符")
            if (
                "has adopted" not in block["text"]
                or "did not have an impact" not in block["text"]
                or "2023-09" not in block["text"]
                or case["material"] is not None
                or case["classification"] is not None
                or case["disclosed_on"] is not None
            ):
                raise ValueError("不得将未决影响、分类或时点补成已核验")
            continue
        periods = case["periods"]
        if len(periods) != 2 or date.fromisoformat(periods[0]["end"]) + timedelta(
            days=1
        ) != date.fromisoformat(periods[1]["start"]):
            raise ValueError("完整年度不连续")
        days = [
            (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
            for p in periods
        ]
        if any(d < 360 or d > 371 for d in days) or abs(days[0] - days[1]) > 1:
            raise ValueError("完整年度长度或一天容差不符")
        if days != [p["days"] for p in periods]:
            raise ValueError("显示天数不符")
        cells = case["cells"]
        if [c["role"] for c in cells] != ["revenue", "cfo", "revenue", "cfo"]:
            raise ValueError("四源格角色不符")
        xbrl = inline_values(raw, expected["cik"])
        amounts = []
        for index, cell in enumerate(cells):
            m = cell["measurement"]
            period = periods[index // 2]
            if (m["period_start"], m["period_end"]) != (period["start"], period["end"]):
                raise ValueError("源格期间不符")
            c = cell["candidate"]
            if c is not None:
                native += 1
                if (
                    c["value"] != m["value"]
                    or c["scale"] != m["scale"]
                    or c["currency"] != "USD"
                    or c["scope"] != "consolidated"
                    or c["source_authority"] != "statement"
                    or c["period_precision"] != "exact"
                    or (c["period_start"], c["period_end"]) != (m["period_start"], m["period_end"])
                    or cell["evidence_kind"] != "native_p2_candidate"
                ):
                    raise ValueError("原生候选金额、口径或来源不符")
                concept = c["source_concept"]
                column = c["source_cell"][1]
            else:
                if (
                    case["display_id"] != "C3"
                    or cell["role"] != "revenue"
                    or cell["evidence_kind"] != "issuer_inline_xbrl_cell_only"
                    or case["native_input_status"] != "revenue_missing"
                    or cell["source_table_ordinal"] != 26
                    or cell["source_cell"] != [3, 4 if index == 2 else 10]
                ):
                    raise ValueError("Meta 来源级收入不得冒充原生候选")
                concept = cell["source_concept"]
                column = cell["source_cell"][1]
            if cell["raw_row"][column] != cell["raw_cell"]:
                raise ValueError("行与源格不符")
            display = Fraction(cell["raw_cell"].replace(",", "").replace("\xa0", "").strip())
            amount = Fraction(m["value"]) * m["scale"]
            observed = {
                f["usd"]
                for f in xbrl
                if f["concept"] == concept and f["period"] == (period["start"], period["end"])
            }
            if display != Fraction(m["value"]) or observed != {amount}:
                raise ValueError("独立 iXBRL 金额或期间不匹配")
            amounts.append(amount)
            exact_values += 1
        if amounts[0] <= 0 or amounts[1] <= 0:
            raise ValueError("前期基数非正")
        revenue = (amounts[2] - amounts[0]) / amounts[0]
        cfo = (amounts[3] - amounts[1]) / amounts[1]
        with localcontext() as context:
            context.prec = 28
            for key, value in (
                ("revenue_growth", revenue),
                ("cfo_growth", cfo),
                ("growth_difference", revenue - cfo),
            ):
                if case["calculation"][key] != {
                    "fraction": str(value),
                    "decimal28": str(Decimal(value.numerator) / Decimal(value.denominator)),
                }:
                    raise ValueError("独立算式不一致")
            dec = [Decimal(v.numerator) / Decimal(v.denominator) for v in amounts]
            engine_gap = (dec[2] - dec[0]) / dec[0] - (dec[3] - dec[1]) / dec[1]
            once = Decimal((revenue - cfo).numerator) / Decimal((revenue - cfo).denominator)
            math.append(
                {
                    "display_id": case["display_id"],
                    "engine_sequential_decimal28": str(engine_gap),
                    "exact_fraction_rounded28": str(once),
                    "rounding_delta": str(engine_gap - once),
                }
            )
    if native != 10 or exact_values != 12:
        raise ValueError("原生候选与来源级源格分母不符")
    return {
        "ixbrl_amounts_verified": exact_values,
        "native_candidates": native,
        "source_only_cells": 2,
        "r12_passages_verified": 1,
        "rounding_comparison": math,
    }


def main():
    cases = json.loads((BASE / "candidates.json").read_bytes())
    binding = json.loads((BASE / "bindings.json").read_bytes())
    if any(sha((ROOT / p).read_bytes()) != h for p, h in binding.items()):
        raise ValueError("候选与产品代码不一致")
    result = validate_cases(cases)
    for c, t in zip(cases, json.loads((BASE / "review-template.json").read_bytes()), strict=True):
        if t["candidate_sha256"] != sha(encoded(c)):
            raise ValueError("复核卡与候选摘要不一致")
    write_new(BASE / "verification.json", encoded(result))
    sys.stdout.write(encoded(result).decode())


if __name__ == "__main__":
    main()
