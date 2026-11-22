"""两家发行人完整小计逐格候选；不推导未披露总计，不创建独立标签。"""

import gzip
import json
import re
import socket
import sys
from decimal import Decimal, localcontext
from html import unescape
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.contracts import DecimalPolicy
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.normalize import parse_number
from scripts.p5_acquire_independent_subtotal_sources import BASE as SOURCES
from scripts.p5_acquire_independent_subtotal_sources import sha
from scripts.p5_prepare_turnover_review import parsed_tables
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-independent-subtotal-review-evidence"
RULES = {
    "R02": ("Assets", "CurrentAssets", "NoncurrentAssets"),
    "R03": ("Liabilities", "CurrentLiabilities", "NoncurrentLiabilities"),
}


def reviewed_cases():
    raw = (BASE / "user-decision.json").read_bytes()
    decision = json.loads(raw)
    if (
        decision["exact_answer"] != "签收6项clear，仅开发"
        or decision["question_reference"]
        != "request_user_input_async:call_856c47cf06dd480eb2ab16c63c260160:0"
    ):
        raise ValueError("独立签收范围已变化")
    for name, field in (
        ("review-with-scope.md", "review_card_sha256"),
        ("cases.json", "cases_sha256"),
        ("scope-and-boundary-verification.json", "scope_verification_sha256"),
    ):
        if sha((BASE / name).read_bytes()) != decision[field]:
            raise ValueError("已签收内容摘要不符")
    cases = json.loads((BASE / "cases.json").read_bytes())
    if {c["case_id"] for c in cases} != {c["case_id"] for c in decision["labels"]} or len(
        cases
    ) != 6:
        raise ValueError("签收案例不完整或扩签")
    return cases, decision, sha(raw)


def original(record):
    raw = gzip.decompress((SOURCES / (record["key"] + ".html.gz")).read_bytes())
    if sha(raw) != record["sha256"] or len(raw) != record["bytes"] or record["status"] != 200:
        raise ValueError("完整原件已变化")
    return raw


def resource_context(report, resource):
    if (
        report["url"].rsplit("/", 1)[0] != resource["url"].rsplit("/", 1)[0]
        or report["entity_key"] != resource["entity_key"]
    ):
        raise ValueError("不得跨申报或发行人拼接资源")
    html = original(resource).decode("utf-8")
    if report["key"] != resource["key"] and (
        report["url"].rsplit("/", 1)[1] not in html or "incorporat" not in html.lower()
    ):
        raise ValueError("申报主文未绑定纳入引用的财务原件")
    contexts = dict(
        re.findall(r'<xbrli:context\s+id="([^"]+)"[^>]*>(.*?)</xbrli:context>', html, re.S | re.I)
    )
    return html, contexts


def cell(table, loc, concept, period, report, resource, contexts, tags):
    ref = table.cell_context_refs.get(loc)
    context = contexts.get(ref, "")
    identifiers = re.findall(
        r"<xbrli:identifier\b[^>]*>(.*?)</xbrli:identifier>", context, re.S | re.I
    )
    value = parse_number(table.grid[loc[0]][loc[1]])
    attrs = tags.get((ref, concept, value), [])
    if (
        not context
        or len(identifiers) != 1
        or identifiers[0].lstrip("0") != report["entity_key"]
        or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", context, re.I)
        or table.cell_periods.get(loc) != period
        or period[1] is not None
        or table.cell_currencies.get(loc) not in ("EUR", "SEK")
        or value is None
        or value < 0
        or not attrs
        or any(
            a.get("name") != "ifrs-full:" + concept
            or a.get("scale") != "6"
            or a.get("decimals") != "-6"
            or a.get("sign")
            for a in attrs
        )
    ):
        raise ValueError("源格概念、期间、范围、币种或倍率不合格")
    return {
        "concept": concept,
        "source_sha256": report["sha256"],
        "resource_source_sha256": resource["sha256"],
        "table_ordinal": table.ordinal,
        "row": loc[0],
        "col": loc[1],
        "raw_text": table.raw_overrides.get(loc, table.grid[loc[0]][loc[1]]),
        "row_text": table.grid[loc[0]],
        "value": str(value),
        "scale": 1000000,
        "currency": table.cell_currencies[loc],
        "context_ref": ref,
        "context_sha256": sha(context.encode()),
        "period_end_start": list(period),
        "ixbrl_matching_occurrences": attrs,
    }


def prepare():
    records = {r["key"]: r for r in json.loads((SOURCES / "sources.json").read_bytes())}
    cases, gaps, witnesses = [], [], []
    for key, resource_key in (
        ("nokia-2025", "nokia-2025"),
        ("ericsson-2025", "ericsson-2025-wrapper"),
    ):
        report, resource = records[key], records[resource_key]
        raw = original(report)
        tables, _, tags = parsed_tables(raw)
        html, contexts = resource_context(report, resource)
        # 原格仍来自财务附录；资源只读同一申报主文的原context/unit，不伪造合并后的原件SHA。
        annotate_inline_context(tables, html)
        text = " ".join(unescape(re.sub("<[^>]+>", " ", raw.decode("utf-8"))).split())
        rounding = [
            m.group(0)
            for m in re.finditer(r"[^.]{0,100}(?:rounding|rounded)[^.]{0,160}\.", text, re.I)
        ][:8]
        for code, concepts in RULES.items():
            eligible = [t for t in tables if set(concepts) <= set(t.cell_concepts.values())]
            if len(eligible) != 1:
                gaps.append(
                    {
                        "source_key": key,
                        "rule": code,
                        "status": "unassessed",
                        "complete_tables": len(eligible),
                        "reason": "没有唯一同时披露总计、流动及非流动三项的完整表；"
                        "不通过资产减权益补造负债。",
                    }
                )
                continue
            table = eligible[0]
            periods = sorted(
                {
                    p
                    for loc, p in table.cell_periods.items()
                    if table.cell_concepts.get(loc) in concepts
                    and p[0] in ("2024-12-31", "2025-12-31")
                }
            )
            if len(periods) != 2:
                raise ValueError("两期完整原件期间不全")
            witnesses.append(
                {
                    "source_key": key,
                    "source_sha256": report["sha256"],
                    "resource_source_sha256": resource["sha256"],
                    "table_ordinal": table.ordinal,
                    "actual_statement_kind": str(table.statement_kind),
                    "full_grid": table.grid,
                    "full_grid_sha256": sha(json.dumps(table.grid, ensure_ascii=False).encode()),
                    "rounding_text_candidates": rounding,
                }
            )
            for period in periods:
                cells = []
                for concept in concepts:
                    locs = [
                        loc
                        for loc, c in table.cell_concepts.items()
                        if c == concept and table.cell_periods.get(loc) == period
                    ]
                    if len(locs) != 1:
                        raise ValueError("同概念及期间格歧义")
                    cells.append(
                        cell(table, locs[0], concept, period, report, resource, contexts, tags)
                    )
                if len({(c["currency"], c["scale"]) for c in cells}) != 1:
                    raise ValueError("禁止跨单位求和")
                values = [Decimal(c["value"]) * c["scale"] for c in cells]
                residual = values[0] - values[1] - values[2]
                tolerance = Decimal("0.000001") * max(abs(values[0]), abs(values[1] + values[2]))
                cases.append(
                    {
                        "case_id": f"candidate:{key}:{code}:{period[0]}",
                        "source_key": key,
                        "entity_key": report["entity_key"],
                        "rule": code,
                        "period_end": period[0],
                        "cells": cells,
                        "residual": str(residual),
                        "existing_tolerance": str(tolerance),
                        "within_tolerance": abs(residual) <= tolerance,
                        "candidate_label": "clear"
                        if abs(residual) <= tolerance
                        else "equation_difference_with_rounding_caveat",
                        "human_review": None,
                        "runtime_admitted": False,
                        "dependency_group": "issuer:"
                        + report["entity_key"]
                        + ":development-consumed",
                        "independent_economic_group_verified": False,
                    }
                )
    return records, cases, gaps, witnesses


def main():
    from app.rules.equations import decimal_context

    policy = DecimalPolicy(
        precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
    )
    with (
        patch.object(socket.socket, "connect", side_effect=AssertionError("离线准备禁止联网")),
        localcontext(decimal_context(policy)),
    ):
        records, cases, gaps, witnesses = prepare()
    BASE.mkdir(exist_ok=True)
    save(BASE / "cases.json", cases)
    save(BASE / "source-witnesses.json", witnesses)
    save(BASE / "gaps.json", gaps)
    lines = [
        "# Nokia／Ericsson小计开发候选复核卡",
        "",
        "候选不是独立标签或运行结果。金额均为各表原始百万货币；仅核对已披露三项，不生成负债总计。",
        "",
        "| 原件 | 规则／期末 | 原格总计＝流动＋非流动 | 残差（币种基数） | 既有容差 | 候选 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in cases:
        a, b, d = [x["value"] for x in c["cells"]]
        lines.append(
            f"| {c['source_key']} | {c['rule']}／{c['period_end']} | "
            f"{a}＝{b}＋{d}（百万{c['cells'][0]['currency']}） | "
            f"{c['residual']} | {c['existing_tolerance']} | {c['candidate_label']} |"
        )
    lines.extend(
        [
            "",
            "Ericsson财务附录的context及unit定义实际位于同一SEC申报主文。逐格见证同时绑定两原件SHA；该资源映射不是独立第二来源。Ericsson未披露本规则所需唯一负债总计，R03保持未评估，不用资产减权益代替。",
            "",
            "两报告共涉及两个发行人，不自动认定经济集团独立；各自年度重叠比较也不增加独立事件。Nokia和Ericsson都不加入R10安全软件同业组。原件舍入文字候选及完整表保留在[source-witnesses.json](source-witnesses.json)，分类及集团范围待独立复核。",
            "",
            "[逐格案例及原context／iXBRL](cases.json)；[未满足的输入](gaps.json)。",
            "",
            "官方原件：",
        ]
    )
    for key in ("nokia-2025", "ericsson-2025-wrapper", "ericsson-2025"):
        lines.append(f"- [{key}]({records[key]['url']})")
    content = ("\n".join(lines) + "\n").encode()
    card = BASE / "review.md"
    if card.exists() and card.read_bytes() != content:
        raise ValueError("禁止覆盖复核卡")
    card.write_bytes(content)
    summary = {
        "candidate_views": len(cases),
        "source_cells": sum(len(c["cells"]) for c in cases),
        "clear_candidates": sum(c["within_tolerance"] for c in cases),
        "difference_candidates": sum(not c["within_tolerance"] for c in cases),
        "unsupported_source_rule_pairs": len(gaps),
        "issuer_candidates": 2,
        "approved_independent_groups": 0,
        "review_card_sha256": sha(content),
        "cases_sha256": sha((BASE / "cases.json").read_bytes()),
        "human_labels_added": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
        "product_code_changed": False,
    }
    save(BASE / "summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
