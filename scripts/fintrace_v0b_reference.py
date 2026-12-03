"""Compile source-bound V0b internal reference answers; never query the product under test."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from statistics import median

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
EVALUATION = ROOT / "docs/evaluation"
SOURCES = ROOT / "backend/var/fintrace-v1-v0b-preflight"
ROSTER = EVALUATION / "fintrace-v1-v0b-source-review-20261202.json"
HEADERS = EVALUATION / "fintrace-v1-v0b-header-review-20261202.json"
POLICY = ROOT / "docs/adr/0081-v1-release-support-profile.md"
TABLES = {
    "balance_sheet": ("合并资产负债表", "母公司资产负债表"),
    "income_statement": ("合并利润表", "母公司利润表"),
    "cash_flow": ("合并现金流量表", "母公司现金流量表"),
}
METRICS = {
    "balance_sheet": {
        "total_assets": ("资产总计",),
        "total_current_assets": ("流动资产合计",),
        "cash_and_equivalents": ("货币资金",),
        "accounts_receivable_net": ("应收账款净额", "应收账款"),
        "inventories": ("存货",),
        "total_liabilities": ("负债合计", "负债总计"),
        "total_current_liabilities": ("流动负债合计",),
        "accounts_payable": ("应付账款",),
        "total_equity": ("所有者权益合计", "所有者权益(或股东权益)合计", "股东权益合计"),
        "total_liabilities_and_equity": (
            "负债和所有者权益总计",
            "负债和所有者权益(或股东权益)总计",
            "负债和股东权益总计",
            "负债及股东权益总计",
        ),
    },
    "income_statement": {
        "total_revenue": ("营业收入",),
        "cost_of_revenue": ("营业成本",),
        "operating_income": ("营业利润",),
        "income_before_tax": ("利润总额",),
        "net_income": ("净利润",),
        "net_income_attributable_parent": (
            "归属于母公司股东的净利润",
            "归属于母公司所有者的净利润",
            "归属于母公司股东净利润",
        ),
    },
    "cash_flow": {
        "cfo_operating": ("经营活动产生的现金流量净额",),
        "cfi_investing": ("投资活动产生的现金流量净额",),
        "cff_financing": ("筹资活动产生的现金流量净额",),
        "cash_at_end_of_period": ("期末现金及现金等价物余额", "期末现金和现金等价物余额"),
    },
}
_MONEY = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}")
_PREFIX = re.compile(
    r"^(?:(?:[一二三四五六七八九十]+|\d+)[、.]|\([一二三四五六七八九十\d]+\)|其中:|减:|加:)+"
)
_QUALIFIER = re.compile(r"\((?=[^)]*(?:亏损|损失|填列|以)[^)]*\))[^)]*\)$")


def normalized(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).replace("−", "-")).strip()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bounded_rect(words: list[Word]) -> list[float]:
    return [
        round(a, 2)
        for a in (
            min(w.x0 for w in words),
            min(w.y0 for w in words),
            max(w.x1 for w in words),
            max(w.y1 for w in words),
        )
    ]


@dataclass(frozen=True)
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass(frozen=True)
class Row:
    page: int
    words: list[Word]

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)


def words_on_page(page, low: float, high: float) -> list[Word]:
    clip = pymupdf.Rect(28, max(low, 0), page.rect.width - 20, min(high, page.rect.height))
    return [Word(*w[:5]) for w in page.get_text("words", clip=clip)]


def row_layout(words: list[Word], page_num: int) -> list[Row]:
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda item: item.center_y):
        if not lines or word.center_y - lines[-1][0].center_y > 2.8:
            lines.append([word])
        else:
            lines[-1].append(word)
    return [Row(page_num, sorted(line, key=lambda w: w.x0)) for line in lines]


def source_rows(doc, table: str, start: int) -> tuple[list[Row], int]:
    title, parent = TABLES[table]
    leading = doc[start - 1].search_for(title)
    if len(leading) != 1:
        raise ValueError(f"non-unique table title {start} {table}")
    data: list[Row] = []
    for number in range(start, min(start + 10, len(doc) + 1)):
        page = doc[number - 1]
        low = leading[0].y1 if number == start else 29
        stops = [item.y0 for item in page.search_for(parent) if item.y0 > low]
        high = min(stops) - 2 if stops else page.rect.height - 26
        data.extend(row_layout(words_on_page(page, low, high), number))
        if stops:
            return data, number
    raise ValueError(f"parent table not found {start} {table}")


def infer_columns(rows: list[Row]) -> tuple[float, float]:
    edges = [
        w.x1 for r in rows for w in r.words if w.x1 > 290 and _MONEY.fullmatch(normalized(w.text))
    ]
    centers = Counter(round(v) for v in edges)
    scores = sorted(centers, key=lambda c: (-sum(centers.get(c + k, 0) for k in range(-3, 4)), c))
    if not scores:
        raise ValueError("no amount columns")
    close = scores[0]
    other = next((x for x in scores if abs(x - close) > 55), None)
    if other is None:
        raise ValueError("only one amount column identified")
    return tuple(
        sorted(
            (
                median(x for x in edges if abs(x - close) < 4),
                median(x for x in edges if abs(x - other) < 4),
            )
        )
    )  # type: ignore[return-value]


def label_words(row: Row, left_limit: float) -> list[Word]:
    found: list[Word] = []
    for word in row.words:
        if word.x0 >= left_limit:
            break
        if found and word.x0 - found[-1].x1 > 11:
            break
        found.append(word)
    return found


def tidy_label(label: str) -> str:
    return _QUALIFIER.sub("", _PREFIX.sub("", label)).rstrip(":")


def extract_amount(row: Row, start: float, edge: float):
    cell = [w for w in row.words if w.x0 >= start - 2 and w.x1 <= edge + 3 and w.x1 > start]
    texts = [normalized(x.text) for x in cell if normalized(x.text)]
    if not texts:
        return None
    # Geometry must put the amount at the actual edge, not at a footnote within the column.
    if abs(cell[-1].x1 - edge) > 4:
        return None
    raw = "".join(texts)
    source = " ".join(w.text for w in cell)
    parsed = None
    kind = "pdf_text"
    if _MONEY.fullmatch(raw):
        parsed = raw.replace(",", "")
    elif raw.startswith("(") and raw.endswith(")") and _MONEY.fullmatch(raw[1:-1]):
        parsed = "-" + raw[1:-1].replace(",", "")
        kind = "accounting_parentheses"
    elif raw in {"-", "—", "–", "——"}:
        kind = "dash_not_zero"
    else:
        kind = "needs_visual_review"
    return {"raw": source, "value": parsed, "bbox": bounded_rect(cell), "format": kind}


def inspect(source):
    details = {}
    with pymupdf.open(SOURCES / source["file"]) as doc:
        for table, metrics in METRICS.items():
            start = source["main_table_start_pages_1based"][table]
            rows, end = source_rows(doc, table, start)
            a, b = infer_columns(rows)
            left = 2 * a - b + 3
            candidates = {k: [] for k in metrics}
            left_tokens = [label_words(row, left) for row in rows]
            labels = [normalized("".join(w.text for w in tokens)) for tokens in left_tokens]
            for i, row in enumerate(rows):
                label = labels[i]
                if not label:
                    continue
                for key, aliases in metrics.items():
                    span = [i]
                    # On split cells the amount can sit between two lines of its label.
                    following = next(
                        (j for j in range(i + 1, min(len(rows), i + 4)) if labels[j]), None
                    )
                    if following is not None and (
                        rows[following].page != row.page
                        or rows[following].words[0].center_y - row.words[0].center_y > 16
                    ):
                        following = None
                    if following is not None and tidy_label(label + labels[following]) in aliases:
                        span.append(following)
                    elif tidy_label(label) not in aliases:
                        continue
                    label_words_used = [w for j in span for w in left_tokens[j]]
                    ylo, yhi = (
                        min(w.y0 for w in label_words_used),
                        max(w.y1 for w in label_words_used),
                    )
                    # The digits may sit at the visual center of a multiline label, on a separate
                    # extraction row. Stay within its y-extent and reject sibling labels.
                    values = {"current": [], "prior": []}
                    for j in range(max(0, i - 2), min(len(rows), span[-1] + 3)):
                        candidate = rows[j]
                        if (
                            candidate.page != row.page
                            or not ylo - 3.5 <= candidate.words[0].center_y <= yhi + 3.5
                        ):
                            continue
                        if j not in span and labels[j] and not re.fullmatch(r"[\d.、]+", labels[j]):
                            continue
                        for which, lo, hi in (("current", left, a), ("prior", a + 4, b)):
                            amount = extract_amount(candidate, lo, hi)
                            if amount is not None:
                                values[which].append(amount)
                    candidates[key].append(
                        {
                            "page": row.page,
                            "label": "".join(labels[j] for j in span),
                            "row_text": " | ".join(rows[j].text for j in span),
                            "current": values["current"][0]
                            if len(values["current"]) == 1
                            else None,
                            "prior": values["prior"][0] if len(values["prior"]) == 1 else None,
                            "label_bbox": bounded_rect(label_words_used),
                            "ambiguous_values": {
                                k: len(v) for k, v in values.items() if len(v) > 1
                            },
                        }
                    )
            details[table] = {
                "start_page": start,
                "end_page": end,
                "columns": (a, b),
                "candidates": candidates,
            }
    return details


NAMES = {
    "total_assets": "资产总计",
    "total_current_assets": "流动资产合计",
    "cash_and_equivalents": "货币资金",
    "accounts_receivable_net": "应收账款净额",
    "inventories": "存货",
    "total_liabilities": "负债合计",
    "total_current_liabilities": "流动负债合计",
    "accounts_payable": "应付账款",
    "total_equity": "所有者权益合计（含少数股东权益）",
    "total_liabilities_and_equity": "负债和所有者权益总计",
    "total_revenue": "营业收入",
    "cost_of_revenue": "营业成本",
    "operating_income": "营业利润",
    "income_before_tax": "利润总额",
    "net_income": "合并净利润",
    "net_income_attributable_parent": "归母净利润",
    "cfo_operating": "经营活动现金流量净额",
    "cfi_investing": "投资活动现金流量净额",
    "cff_financing": "筹资活动现金流量净额",
    "cash_at_end_of_period": "期末现金及现金等价物余额",
    "debt_to_assets": "资产负债率",
    "gross_margin": "毛利率",
    "operating_margin": "营业利润率",
    "net_margin": "合并净利率",
    "roe": "合并 ROE",
    "roa": "合并 ROA",
    "current_ratio": "流动比率",
    "debt_to_equity": "产权比率",
}
FORMULAS = {
    "debt_to_assets": ("负债合计 ÷ 资产总计", "percent", ("total_liabilities",), ("total_assets",)),
    "gross_margin": (
        "(营业收入 − 营业成本) ÷ 营业收入",
        "percent",
        ("total_revenue", "cost_of_revenue"),
        ("total_revenue",),
    ),
    "operating_margin": (
        "营业利润 ÷ 营业收入",
        "percent",
        ("operating_income",),
        ("total_revenue",),
    ),
    "net_margin": ("合并净利润 ÷ 营业收入", "percent", ("net_income",), ("total_revenue",)),
    "roe": (
        "合并净利润 ÷ 期初、期末所有者权益平均值",
        "percent",
        ("net_income",),
        ("total_equity", "opening_total_equity"),
    ),
    "roa": (
        "合并净利润 ÷ 期初、期末资产平均值",
        "percent",
        ("net_income",),
        ("total_assets", "opening_total_assets"),
    ),
    "current_ratio": (
        "流动资产 ÷ 流动负债",
        "multiple",
        ("total_current_assets",),
        ("total_current_liabilities",),
    ),
    "debt_to_equity": (
        "负债合计 ÷ 所有者权益合计",
        "percent",
        ("total_liabilities",),
        ("total_equity",),
    ),
}


def normalized_amount(text: str) -> str:
    raw = normalized(text)
    if raw.startswith("(") and raw.endswith(")"):
        return "-" + raw[1:-1].replace(",", "")
    return raw.replace(",", "")


def verify_cell(doc, page: int, box: list[float], value: str) -> None:
    """Reopen only the original cell's bounding box; no output can use nearby amounts."""
    x0, y0, x1, y1 = box
    recovered = doc[page - 1].get_text(
        clip=pymupdf.Rect(x0 - 0.7, y0 - 0.7, x1 + 0.7, y1 + 0.7), sort=True
    )
    if normalized_amount(recovered) != value:
        raise ValueError(f"source cell round-trip failed: page {page}, x {box}")


def column_witness(doc, source: dict, table: str, around: int) -> dict:
    year = source["year"]
    for page in (around, around + 1):
        for text in doc[page - 1].get_text(sort=True).splitlines():
            line = normalized(text)
            if not line.startswith("项目"):
                continue
            if table == "balance_sheet":
                present = f"{year}年12月31日"
                opening = f"{year}年1月1日"
                earlier = f"{year - 1}年12月31日"
                if present in line and (opening in line or earlier in line):
                    prior = opening if opening in line else earlier
                    if line.index(present) < line.index(prior):
                        return {
                            "page": page,
                            "label": line,
                            "orientation": "dated_closing_then_opening",
                            "prior_label": prior,
                        }
                if re.search(r"期末(?:余额|数)(?:期初余额|期初数|上年年末数)", line):
                    return {
                        "page": page,
                        "label": line,
                        "orientation": "relative_closing_then_opening",
                        "prior_label": "上年年末数" if "上年年末数" in line else "期初",
                    }
            elif re.search(rf"{year}年度{year - 1}年度", line):
                return {
                    "page": page,
                    "label": line,
                    "orientation": "same_report_fy_then_comparative",
                    "prior_label": f"{year - 1}年度",
                }
    raise ValueError(f"unconfirmed statement column order: {source['file']} {table}")


def derive(facts: dict, openings: dict, code: str) -> dict:
    formula, kind, num_keys, den_keys = FORMULAS[code]
    inputs = {**facts, **openings}
    keys = list(dict.fromkeys((*num_keys, *den_keys)))
    amounts = {key: Decimal(inputs[key]["value_yuan"]) for key in keys}
    numerator = amounts[num_keys[0]]
    if len(num_keys) == 2:
        numerator -= amounts[num_keys[1]]
    denominator = sum(amounts[k] for k in den_keys) / len(den_keys)
    status = "待复核" if all(inputs[k]["currency"] == "CNY" for k in keys) else "币种见证待复核"
    shown = None
    precise = None
    if denominator > 0:
        with localcontext() as ctx:
            ctx.prec = 50
            fraction = numerator / denominator
            precise = format(fraction, "f")
            factor = 100 if kind == "percent" else 1
            shown = f"{(fraction * factor).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
            shown += "%" if kind == "percent" else " 倍"
    else:
        status = "分母非正，不计算"
    return {
        "metric": code,
        "label": NAMES[code],
        "formula": formula,
        "display": shown,
        "ratio_decimal_50digit_context": precise,
        "numerator": format(numerator, "f"),
        "denominator": format(denominator, "f"),
        "status": status,
        "inputs": [
            {
                "key": k,
                "fact_id": inputs[k]["id"],
                "value_yuan": inputs[k]["value_yuan"],
                "page_1based": inputs[k]["page_1based"],
            }
            for k in keys
        ],
    }


def build():
    roster = json.loads(ROSTER.read_bytes())
    reviews = json.loads(HEADERS.read_bytes())
    assert reviews["source_roster_sha256"] == sha(ROSTER)
    headers = {(x["file"], x["table"]): x for x in reviews["table_headers"]}
    notes = {
        x["file"]: x["functional_currency_note_navigation_1based"]
        for x in reviews["currency_note_navigation_not_a_ruling"]
    }
    output = []
    for source in roster["rows"]:
        path = SOURCES / source["file"]
        if sha(path) != source["sha256"]:
            raise ValueError(f"unexpected primary source {path.name}")
        facts = {}
        opening = {}
        previous = {}
        validation = {}
        tables = inspect(source)
        key = f"{source['issuer_code']}-{source['year']}"
        with pymupdf.open(path) as doc:
            for tab, rules in METRICS.items():
                h = headers[(path.name, tab)]
                if h["unit_marked"] != "元":
                    raise ValueError(f"unproved unit {path.name}, {tab}")
                witness = column_witness(doc, source, tab, h["header_pdf_page_1based"])
                validation[tab] = {
                    "heading_page": h["heading_pdf_page_1based"],
                    "unit_witness_page": h["header_pdf_page_1based"],
                    "column_witness": witness,
                }
                currency = "CNY" if h["explicit_renminbi_text_in_header_window"] else None
                common = {
                    "table": tab,
                    "unit": "元",
                    "scale": 1,
                    "currency": currency,
                    "currency_witness": {
                        "kind": "table_header",
                        "pages": [h["header_pdf_page_1based"]],
                    }
                    if currency
                    else {
                        "kind": "functional_currency_note_requires_presentation_review",
                        "pages": notes.get(path.name, []),
                    },
                    "scope": "consolidated",
                    "column_witness": witness,
                }
                for code in rules:
                    options = tables[tab]["candidates"][code]
                    if (
                        len(options) != 1
                        or options[0]["current"] is None
                        or options[0]["current"]["value"] is None
                    ):
                        raise ValueError(f"unresolved direct reference {path.name}, {code}")
                    (o,) = options
                    raw = o["current"]
                    verify_cell(doc, o["page"], raw["bbox"], raw["value"])
                    identity = {
                        **common,
                        "label": NAMES[code],
                        "original_row_label": o["label"],
                        "label_bbox": o["label_bbox"],
                        "page_1based": o["page"],
                        "page_0based": o["page"] - 1,
                    }
                    type_name = (
                        "period_end"
                        if tab == "balance_sheet" or code == "cash_at_end_of_period"
                        else "annual_flow"
                    )
                    facts[code] = {
                        **identity,
                        "id": f"{key}/{code}",
                        "metric": code,
                        "period": {
                            "type": type_name,
                            "start": None
                            if type_name == "period_end"
                            else f"{source['year']}-01-01",
                            "end": f"{source['year']}-12-31",
                        },
                        "value_yuan": raw["value"],
                        "raw_cell": raw["raw"],
                        "bbox": raw["bbox"],
                        "cell_format": raw["format"],
                        "status": "待复核" if currency else "币种见证待复核",
                    }
                    prior = o["prior"]
                    if prior and prior["value"] is not None:
                        previous[code] = Decimal(prior["value"])
                    if code in {"total_assets", "total_equity"}:
                        if prior is None or prior["value"] is None:
                            raise ValueError(f"unresolved opening reference {path.name}, {code}")
                        verify_cell(doc, o["page"], prior["bbox"], prior["value"])
                        opening[f"opening_{code}"] = {
                            **identity,
                            "id": f"{key}/opening_{code}",
                            "period": {
                                "type": "opening_of_same_report_period",
                                "source_label": witness["prior_label"],
                            },
                            "value_yuan": prior["value"],
                            "raw_cell": prior["raw"],
                            "bbox": prior["bbox"],
                            "cell_format": prior["format"],
                            "status": "待复核" if currency else "币种见证待复核",
                        }
        balances = (
            "total_assets",
            "total_liabilities",
            "total_equity",
            "total_liabilities_and_equity",
        )
        for label, items in (
            ("current", {k: Decimal(facts[k]["value_yuan"]) for k in balances}),
            ("comparative", previous),
        ):
            assets, liabilities, equity, total = (items[k] for k in balances)
            if assets != total or assets != liabilities + equity:
                raise ValueError(f"source balance consistency failed {path.name} {label}")
        output.append(
            {
                "issuer_code": source["issuer_code"],
                "issuer_name": source["issuer_name"],
                "report_year": source["year"],
                "pdf": str(path.relative_to(ROOT)).replace("\\", "/"),
                "pdf_sha256": source["sha256"],
                "headers": validation,
                "compare_review_flag": source["comparison_prompt"],
                "direct": facts,
                "opening_witnesses": opening,
                "derived": {k: derive(facts, opening, k) for k in FORMULAS},
            }
        )
    expected = sum(map(len, METRICS.values()))
    assert len(output) == 24 and expected == 20 and len(FORMULAS) == 8
    return {
        "schema_version": "fintrace-v0b-non-independent-reference-v1",
        "date": "2026-12-02",
        "scope": "V0b内部非独立验收数值答案初稿，Codex编写、项目负责人待复核；未用被测系统生成。",
        "source_roster_sha256": sha(ROSTER),
        "header_review_sha256": sha(HEADERS),
        "policy_sha256": sha(POLICY),
        "generator_sha256": sha(Path(__file__)),
        "unit_policy": "原表元、倍率1；缺明确人民币列报见证的值不自动确认币种。",
        "presentation_policy": (
            "Decimal 原值；派生用50位上下文计算后按 ROUND_HALF_UP 展示两位，不据显示值判阈值。"
        ),
        "summary": {
            "reports": len(output),
            "direct": sum(len(x["direct"]) for x in output),
            "opening_witnesses": sum(len(x["opening_witnesses"]) for x in output),
            "derived": sum(len(x["derived"]) for x in output),
            "direct_currency_review": sum(
                x["currency"] is None for r in output for x in r["direct"].values()
            ),
            "derived_currency_review": sum(
                x["status"] == "币种见证待复核" for r in output for x in r["derived"].values()
            ),
            "balanced_current_and_comparatives": len(output),
        },
        "reports": output,
    }


def write_markdown(packet: dict, path: Path) -> None:
    stats = packet["summary"]
    lines = [
        "# V0b 非独立验收：数值参考答案（待复核）",
        "",
        f"24 份年报，{stats['direct']} 个直接取数答案、{stats['derived']} 个派生答案；"
        f"另有 {stats['opening_witnesses']} 个期初输入。Codex 编写，项目负责人待复核。"
        "不是独立 Gold，未调用被测系统。",
        "",
        "**复核怎么做**：点金额旁的页码，看对应合并主表的当期列。"
        "Markdown 页码从 1 起，JSON 同时有零基页索引、原格和行标签的坐标。"
        "金额直接保留原表精度，公式与每笔输入在 JSON。",
        "",
        f"**先看标 ※ 的项**：{stats['direct_currency_review']} 个直接取数、"
        f"{stats['derived_currency_review']} 个派生答案只有原表元及记账本位币附注线索，"
        "人民币列报见证待确认。数值列是原表数或复算值，不表示币种已签收。",
        "",
        "**跨期口径**：ROE/ROA 的期初值取同版年报的表头比较列，区分期初和上年年末字样；"
        "不拿上一版年报覆盖重述比较列。水晶光电、华测检测 2023 年报的重述提示原样保留。",
        "",
        "[原格坐标、公式和逐项输入（JSON）](fintrace-v1-v0b-non-independent-reference-v1.json)"
        " · [分工与签收记录](fintrace-v1-v0b-signoff.md)",
        "",
        "本稿只做基础和派生数值，不猜披露原因；"
        "不代表 G3/G4 的标准答案、自然 Fact 缺口或正式验收已经完成。",
        "",
    ]
    for code in dict.fromkeys(r["issuer_code"] for r in packet["reports"]):
        family = [r for r in packet["reports"] if r["issuer_code"] == code]
        lines += [
            f"## {family[0]['issuer_name']}（{code}）",
            "",
            "| 指标 | 2022 | 2023 | 2024 |",
            "|---|---:|---:|---:|",
        ]
        for group in ("direct", "derived"):
            for key in family[0][group]:
                cells = []
                for r in family:
                    m = r[group][key]
                    if group == "direct":
                        p = m["page_1based"]
                        amount = f"{Decimal(m['value_yuan']):,f}"
                        cell = f"{amount} [p{p}](../../{r['pdf']}#page={p})"
                    else:
                        cell = m["display"] or "不计算"
                    cells.append(cell + (" ※" if m["status"] == "币种见证待复核" else ""))
                lines.append("| " + " | ".join([NAMES[key], *cells]) + " |")
        lines.append("")
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", type=Path, required=True)
    cli.add_argument("--markdown", type=Path, required=True)
    args = cli.parse_args()
    packet = build()
    with args.json.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(packet, f, ensure_ascii=False, indent=2)
        f.write("\n")
    write_markdown(packet, args.markdown)
    print(json.dumps(packet["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
