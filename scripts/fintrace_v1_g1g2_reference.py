"""Build reviewable numeric answers directly from the proposed primary PDFs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

import fintrace_v0b_reference as ref
import pymupdf

BALANCE_METRICS = (
    "total_assets",
    "total_liabilities",
    "total_equity",
    "total_liabilities_and_equity",
)
RELATIVE_COLUMNS = {
    "balance_sheet": re.compile(r"(?:本年)?年末数(?:上年年末数|年初数)$"),
    "income_statement": re.compile(r"本年金额上年金额$"),
    "cash_flow": re.compile(r"本年金额上年金额$"),
}
SOURCE_EXCEPTIONS = {
    ("603587-2025", "total_equity"): (78, "所有者权益(或股东权益)合", "计"),
    ("001914-2024", "cff_financing"): (92, "筹资活动产生的现金流量净额", None),
    ("001914-2025", "cff_financing"): (90, "筹资活动产生的现金流量净额", None),
    ("001914-2024", "cash_at_end_of_period"): (92, "年末现金及现金等价物余额", None),
    ("001914-2025", "cash_at_end_of_period"): (90, "年末现金及现金等价物余额", None),
    ("600138-2025", "cash_at_end_of_period"): (78, "期末现金及现金等价物余额", None),
}


def column_witness(pdf, source, table, start):
    try:
        return ref.column_witness(pdf, source, table, start)
    except ValueError as error:
        for number in (start, start + 1):
            for text in pdf[number - 1].get_text(sort=True).splitlines():
                line = ref.normalized(text)
                if not line.startswith("项目") or not RELATIVE_COLUMNS[table].search(line):
                    continue
                cover = ref.normalized(pdf[start - 1].get_text())
                if f"{source['year']}年12月31日" not in cover:
                    raise ValueError(
                        f"Missing report date for relative columns: {source['file']}"
                    ) from error
                return {
                    "page": number,
                    "label": line,
                    "orientation": "relative_current_then_prior",
                    "prior_label": "年初"
                    if line.endswith("年初数")
                    else "上年年末"
                    if table == "balance_sheet"
                    else "上年金额",
                }
        raise


def header_units(pdf, start, heading):
    page = pdf[start - 1]
    (box,) = page.search_for(heading)
    window = pymupdf.Rect(
        0, max(0, box.y0 - 4), page.rect.width, min(page.rect.height, box.y1 + 95)
    )
    lines = [ref.normalized(line) for line in page.get_text(clip=window, sort=True).splitlines()]
    units = [
        line for line in lines if re.fullmatch(r"(?:单位:)?(?:人民币)?元(?:币种:人民币)?", line)
    ]
    if not units:
        raise ValueError(f"No printed unit in statement header at page {start}")
    currency = "CNY" if any("人民币" in line for line in units) or "币种:人民币" in lines else None
    return {
        "page": start,
        "lines": units + [line for line in lines if line == "币种:人民币"],
        "currency": currency,
    }


def source_exception(pdf, table, start, key, metric):
    number, expected_label, continuation = SOURCE_EXCEPTIONS[key, metric]
    rows, _ = ref.source_rows(pdf, table, start)
    matches = []
    for row in rows:
        if row.page != number:
            continue
        for label in ref.label_words(row, 245):
            if ref.tidy_label(ref.normalized(label.text)) == expected_label:
                matches.append((row, label))
    row, label = matches[0] if len(matches) == 1 else (None, None)
    if row is None or label is None:
        raise ValueError(f"Cannot prove exceptional label: {key}, {metric}")
    amounts = [
        word
        for word in row.words
        if word.x0 > label.x1 and ref._MONEY.fullmatch(ref.normalized(word.text))
    ]
    if len(amounts) != 2:
        raise ValueError(f"Cannot prove exceptional amount pair: {key}, {metric}")
    extra = []
    if continuation:
        top = pdf[number].get_text(clip=pymupdf.Rect(label.x0 - 12, 54, label.x0 + 27, 120))
        if continuation not in top.split():
            raise ValueError(f"Cannot prove the continued label: {key}, {metric}")
        extra.append({"page_1based": number + 1, "text": continuation})
    return {
        "page": number,
        "label": expected_label + (continuation or ""),
        "label_bbox": ref.bounded_rect([label]),
        "continued_label": extra,
        **{
            side: {
                "raw": word.text,
                "value": ref.normalized_amount(word.text),
                "bbox": ref.bounded_rect([word]),
                "format": "pdf_text",
            }
            for side, word in zip(("current", "prior"), amounts, strict=True)
        },
    }


def selected_row(pdf, table, start, key, metric, candidates):
    if (key, metric) in SOURCE_EXCEPTIONS:
        return source_exception(pdf, table, start, key, metric)
    if (
        len(candidates) != 1
        or not candidates[0]["current"]
        or candidates[0]["current"]["value"] is None
    ):
        raise ValueError(f"Unresolved current reference: {key}, {metric}")
    return candidates[0]


def check_balance(values, key, period):
    assets, liabilities, equity, total = (Decimal(values[metric]) for metric in BALANCE_METRICS)
    if assets != total or assets != liabilities + equity:
        raise ValueError(f"Balance sheet check failed: {key}, {period}")


def verify_derived(calculation):
    if not calculation["display"]:
        return
    multiplier = 100 if calculation["display"].endswith("%") else 1
    ratio = Fraction(calculation["numerator"]) / Fraction(calculation["denominator"])
    scaled = ratio * multiplier * 100
    rounded = int(abs(scaled) + Fraction(1, 2)) * (-1 if scaled < 0 else 1)
    displayed = Decimal(calculation["display"].removesuffix("%").removesuffix(" 倍"))
    assert displayed == (Decimal(rounded) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build_report(issuer, report, directory):
    path = directory / report["file"]
    if not path.resolve().is_relative_to(directory.resolve()) or ref.sha(path) != report["sha256"]:
        raise ValueError(f"Unexpected primary PDF: {path.name}")
    key = path.stem
    year = report["year"]
    pages = report["statement_title_pages_one_based"]
    starts = {table: pages[names[0]][0] for table, names in ref.TABLES.items()}
    source = {
        "file": str(path.resolve()),
        "year": year,
        "main_table_start_pages_1based": starts,
    }
    table_rows = ref.inspect(source)
    headers, facts, openings, comparative = {}, {}, {}, {}
    with pymupdf.open(path) as pdf:
        for table, metrics in ref.METRICS.items():
            start = starts[table]
            columns = column_witness(pdf, source, table, start)
            units = header_units(pdf, start, ref.TABLES[table][0])
            headers[table] = {
                "heading_page": start,
                "column_witness": columns,
                "unit_witness": units,
            }
            for metric in metrics:
                row = selected_row(
                    pdf,
                    table,
                    start,
                    key,
                    metric,
                    table_rows[table]["candidates"][metric],
                )
                current, prior = row["current"], row["prior"]
                ref.verify_cell(pdf, row["page"], current["bbox"], current["value"])
                period_end = table == "balance_sheet" or metric == "cash_at_end_of_period"
                currency = units["currency"]
                identity = {
                    "label": ref.NAMES[metric],
                    "scope": "consolidated",
                    "table": table,
                    "unit": "元",
                    "scale": 1,
                    "currency": currency,
                    "unit_witness": units,
                    "column_witness": columns,
                    "original_row_label": row["label"],
                    "label_bbox": row["label_bbox"],
                    "continued_label": row.get("continued_label", []),
                    "page_1based": row["page"],
                    "page_0based": row["page"] - 1,
                    "status": "待复核" if currency else "币种见证待复核",
                }
                facts[metric] = {
                    **identity,
                    "id": f"{key}/{metric}",
                    "metric": metric,
                    "period": {
                        "type": "period_end" if period_end else "annual_flow",
                        "start": None if period_end else f"{year}-01-01",
                        "end": f"{year}-12-31",
                    },
                    "value_yuan": current["value"],
                    "raw_cell": current["raw"],
                    "bbox": current["bbox"],
                    "cell_format": current["format"],
                }
                if prior and prior["value"] is not None:
                    ref.verify_cell(pdf, row["page"], prior["bbox"], prior["value"])
                    comparative[metric] = {
                        "value_yuan": prior["value"],
                        "raw_cell": prior["raw"],
                        "page_1based": row["page"],
                        "bbox": prior["bbox"],
                        "source_label": columns["prior_label"],
                        "currency": currency,
                    }
                if metric in {"total_assets", "total_equity"}:
                    witness = comparative[metric]
                    openings[f"opening_{metric}"] = {
                        **identity,
                        **witness,
                        "id": f"{key}/opening_{metric}",
                        "period": {
                            "type": "opening_of_same_report_period",
                            "source_label": columns["prior_label"],
                        },
                    }
        restatement_pages = [
            index + 1
            for index in range(min(15, len(pdf)))
            if "追溯调整或重述以前年度会计数据" in ref.normalized(pdf[index].get_text())
        ]
    check_balance({metric: value["value_yuan"] for metric, value in facts.items()}, key, "current")
    check_balance(
        {metric: value["value_yuan"] for metric, value in comparative.items()},
        key,
        "comparative",
    )
    derived = {metric: ref.derive(facts, openings, metric) for metric in ref.FORMULAS}
    for calculation in derived.values():
        verify_derived(calculation)
    return {
        "issuer_code": issuer["code"],
        "issuer_name": issuer["name"],
        "report_year": year,
        "pdf": path.as_posix(),
        "pdf_sha256": report["sha256"],
        "official_url": report["url"],
        "headers": headers,
        "restatement_question_pages": restatement_pages,
        "direct": facts,
        "comparative": comparative,
        "opening_witnesses": openings,
        "derived": derived,
    }


def write_markdown(packet, path):
    stats = packet["summary"]
    lines = [
        "# FinTrace V1 G1/G2 数值标准答案（待复核）",
        "",
        (
            f"{stats['reports']} 份主选年报，{stats['direct']} 项基础取数、"
            f"{stats['derived']} 项派生，另附 {stats['opening_witnesses']} 项期初输入。"
            "Codex 直接从公开原件标注，由项目负责人复核。"
        ),
        "",
        (
            f"※ 表示仍缺人民币列报见证。涉及 {stats.get('direct_currency_review', 0)} "
            f"项基础和 {stats.get('derived_currency_review', 0)} 项派生。"
            "点金额旁页码打开原件，当期列为判分目标。"
        ),
        "派生公式、原格坐标、表头证据和比较列原值见 [逐项 JSON](reference.json)。",
        "",
        (
            "优先复核两处。广电计量两期三张主表仅见『单位：元』，"
            "2024 年第 116 页和 2025 年第 110 页"
            "的记账本位币说明留作线索。招商积余 2025 年报第 7 页披露因同一控制下企业合并追溯调整，"
            "2025 年报比较列与 2024 年报当期列分开保留。"
        ),
        "",
    ]
    for code in dict.fromkeys(report["issuer_code"] for report in packet["reports"]):
        years = [report for report in packet["reports"] if report["issuer_code"] == code]
        lines += [
            f"## {years[0]['issuer_name']}（{code}）",
            "",
            "| 指标 | 2024 | 2025 |",
            "|---|---:|---:|",
        ]
        for group in ("direct", "derived"):
            for metric in years[0][group]:
                cells = []
                for report in years:
                    row = report[group][metric]
                    if group == "direct":
                        page = row["page_1based"]
                        value = (
                            f"{Decimal(row['value_yuan']):,f} "
                            f"[p{page}]({report['official_url']}#page={page})"
                        )
                    else:
                        value = row["display"] or "不计算"
                    cells.append(value + (" ※" if row["status"] == "币种见证待复核" else ""))
                lines.append(f"| {ref.NAMES[metric]} | {cells[0]} | {cells[1]} |")
        differences = packet["cross_version_differences"].get(code, [])
        lines += [
            "",
            (
                f"2025 版比较列与 2024 版当期同指标的原值差异为 {len(differences)} 项。"
                "派生计算的期初值沿用各版同报告比较列。"
            ),
            "",
        ]
    with path.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.handoff.read_bytes())
    directory = args.handoff.parent
    reports = [
        build_report(issuer, report, directory)
        for issuer in manifest["issuers"]
        if issuer["role"] == "proposed_primary"
        for report in issuer["reports"]
    ]
    assert len(reports) == 16
    counts = Counter(reports=len(reports), source_balance_pairs_checked=len(reports))
    differences = {}
    for report in reports:
        for group in ("direct", "derived", "opening_witnesses"):
            counts[group] += len(report[group])
            if group != "opening_witnesses":
                counts[f"{group}_currency_review"] += sum(
                    row["status"] == "币种见证待复核" for row in report[group].values()
                )
        if report["report_year"] == 2025:
            code = report["issuer_code"]
            earlier = next(
                row for row in reports if row["issuer_code"] == code and row["report_year"] == 2024
            )
            differences[code] = [
                {
                    "metric": metric,
                    "2024_report_current": earlier["direct"][metric]["value_yuan"],
                    "2025_report_comparative": row["value_yuan"],
                }
                for metric, row in report["comparative"].items()
                if Decimal(row["value_yuan"]) != Decimal(earlier["direct"][metric]["value_yuan"])
            ]
    assert (counts["direct"], counts["derived"], counts["opening_witnesses"]) == (
        320,
        128,
        32,
    )
    packet = {
        "status": "review_pending_codex_source_annotation",
        "handoff_sha256": ref.sha(args.handoff),
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "policy_sha256": ref.sha(ref.POLICY),
        "summary": dict(counts),
        "cross_version_differences": differences,
        "reports": reports,
    }
    with (directory / "reference.json").open("x", encoding="utf-8") as stream:
        json.dump(packet, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    write_markdown(packet, directory / "reference.md")
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
