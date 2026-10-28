"""固定SAP完整20-F源格、小计独立算式及展示精度边界，不制造Gold或运行事实。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import copy
import gzip
import hashlib
import importlib.util
import json
import re
import socket
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PARENT = ROOT / "docs/review/2026-10-28-p5-r11-lottery-source-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p5_prepare_turnover_review import parsed_tables

from app.diligence.datasets import DatasetManifest
from app.ingest.normalize import parse_number
from app.rules.equations import EquationPolicy, decimal_context


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


acquire = module("subtotal_acquire", BASE / "acquire.py")
source_helper = module(
    "subtotal_text_helper",
    ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence/acquire.py",
).helper
load = lambda path: json.loads(path.read_bytes())  # noqa: E731
sha = lambda raw: hashlib.sha256(raw).hexdigest()  # noqa: E731


def cell(parsed, table, row, col, source):
    _, contexts, tags = parsed
    loc = row, col
    value = parse_number(table.grid[row][col])
    context = table.cell_context_refs.get(loc)
    concept = table.cell_concepts.get(loc)
    attrs = tags.get((context, concept, value), [])
    body = contexts.get(context, "")
    if (
        value is None
        or table.cell_currencies.get(loc) != "EUR"
        or table.cell_periods.get(loc, (None, 1))[1] is not None
        or not attrs
        or any(a.get("scale") != "6" or a.get("decimals") != "-6" or a.get("sign") for a in attrs)
        or any(a.get("name") != "ifrs-full:" + concept for a in attrs)
        or not re.search(r">0*1000184</xbrli:identifier>", body)
        or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b", body, re.I)
    ):
        raise ValueError("源格的金额、EUR百万、精度、合并上下文或IFRS概念不合格")
    return {
        "source_key": source["key"],
        "source_sha256": source["sha256"],
        "table_ordinal": table.ordinal,
        "row": row,
        "col": col,
        "row_text": table.grid[row],
        "raw_text": table.raw_overrides.get(loc, table.grid[row][col]),
        "table_sha256": sha(json.dumps(table.grid, ensure_ascii=False).encode()),
        "row_sha256": sha(json.dumps(table.grid[row], ensure_ascii=False).encode()),
        "concept": concept,
        "context_ref": context,
        "context_sha256": sha(body.encode()),
        "period_end": table.cell_periods[loc][0],
        "currency": "EUR",
        "scale": 1000000,
        "decimals": -6,
        "value": str(value),
    }


def calculate(cells, policy):
    if (
        len(cells) != 3
        or len({(c["currency"], c["scale"], c["period_end"], c["source_key"]) for c in cells}) != 1
    ):
        raise ValueError("不得跨币种、倍率、时点或原件拼接小计")
    with localcontext(decimal_context(policy.decimal)):
        values = [Decimal(c["value"]) * c["scale"] for c in cells]
        residual = values[0] - sum(values[1:])
        tolerance = Decimal("0.000001") * max(abs(values[0]), abs(sum(values[1:])))
        exact_residual = Fraction(values[0]) - sum(map(Fraction, values[1:]))
        if Fraction(residual) != exact_residual:
            raise ValueError("Decimal与Fraction重算不同")
        return {
            "residual_eur": str(residual),
            "existing_relative_tolerance_eur": str(tolerance),
            "within_existing_relative_tolerance": abs(residual) <= tolerance,
            "display_precision_quantum_eur": "1000000",
            "diagnostic_only": "展示精度及原件舍入说明随案保留；不调整既有容差，不自动给风险标签",
        }


def sources_and_cases():
    policy = EquationPolicy.model_validate_json(
        (ROOT / "docs/evaluation/p5/equation-policy-v1.json").read_bytes()
    )
    sources, cases = [], []
    for row in acquire.plan():
        receipt = load(BASE / (row["key"] + "-receipt.json"))
        raw = gzip.decompress((BASE / (row["key"] + ".html.gz")).read_bytes())
        if (
            not receipt["complete_original"]
            or any(receipt[key] != value for key, value in row.items())
            or sha(raw) != receipt["sha256"]
            or len(raw) != receipt["bytes"]
        ):
            raise ValueError("完整原件或收据不符")
        text = source_helper.document_text(raw)
        quote = (
            "Certain amounts that appear in this report may not add up "
            "because of differences due to rounding."
        )
        if text.count(quote) != 1:
            raise ValueError("没有唯一的原文舍入限定")
        source = {
            **row,
            "sha256": receipt["sha256"],
            "bytes": len(raw),
            "text": text,
            "rounding_notice": {"exact": quote, "start": text.index(quote)},
        }
        parsed = parsed_tables(raw)
        tables = [
            t
            for t in parsed[0]
            if {
                "Assets",
                "CurrentAssets",
                "NoncurrentAssets",
                "Liabilities",
                "CurrentLiabilities",
                "NoncurrentLiabilities",
            }
            <= set(t.cell_concepts.values())
        ]
        if len(tables) != 1:
            raise ValueError("没有唯一的完整合并资产负债表")
        table = tables[0]
        for end in sorted({period[0] for period in table.cell_periods.values()}):
            for code, concepts in (
                ("R02", ("Assets", "CurrentAssets", "NoncurrentAssets")),
                ("R03", ("Liabilities", "CurrentLiabilities", "NoncurrentLiabilities")),
            ):
                cells = []
                for concept in concepts:
                    locations = [
                        loc
                        for loc, value in table.cell_concepts.items()
                        if value == concept and table.cell_periods.get(loc) == (end, None)
                    ]
                    if len(locations) != 1:
                        raise ValueError("小计源格缺失或歧义")
                    cells.append(cell(parsed, table, *locations[0], source))
                cases.append(
                    {
                        "case_id": f"candidate:{row['key']}:{code}:{end}",
                        "rule": code,
                        "period_end": end,
                        "source_key": row["key"],
                        "cells_total_current_noncurrent": cells,
                        "calculation": calculate(cells, policy),
                        "review_label": None,
                        "review_actor": None,
                        "review_receipt": None,
                        "runtime_snapshot": None,
                        "dependency_group": "entity:1000184:development-consumed",
                    }
                )
        sources.append(source)
    return sources, cases


def build():
    sources, cases = sources_and_cases()
    parent = load(PARENT / "dataset-with-lottery-sources.json")
    dataset = copy.deepcopy(parent)
    for row in sources:
        family = "SEC-1000184-fy" + row["reportDate"][:4]
        dataset["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, row["url"] + ":" + row["sha256"])),
                "file_sha256": row["sha256"],
                "family": family,
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": row["url"],
                "license_basis": "SEC公开20-F原件，仅本地研究，不声明再分发许可。",
                "dependency_keys": [family, "entity:1000184:development-consumed"],
                "derived_from": [],
            }
        )
    DatasetManifest.model_validate(dataset)
    # 复用前继的纯名称扫描；保留其既有历史字段，另记本批新增字段。
    previous = module("subtotal_exposure_scan", PARENT / "build.py")
    previous.PARENT = PARENT
    exclusions, exposure_summary = previous.exposure(sources, dataset["documents"])
    prior_exclusions = load(PARENT / "exposure-exclusions.json")
    matches = exclusions.pop("new_lottery_name_matches")
    added = exclusions.pop("new_lottery_incidental_entity_keys")
    for key in ("new_lottery_name_matches", "new_lottery_incidental_entity_keys"):
        exclusions[key] = prior_exclusions[key]
    # 搜索返回的其他申报主体只读了结果片段，也排除未见资格；没有打开其正文。
    search_ciks = {"2062440", "1988894", "1091223", "6176", "1000184"}
    keys = set(exclusions["exposed_entity_keys"]) | search_ciks
    exclusions.update(
        exposed_entity_keys=sorted(keys),
        new_subtotal_name_matches=matches,
        new_subtotal_incidental_entity_keys=sorted(
            keys - set(prior_exclusions["exposed_entity_keys"])
        ),
        new_source_scan_only_entity_keys=added,
        search_only_incidental_entity_keys=sorted(search_ciks - {"1000184"}),
        boundary="SAP小计开发原件及检索旁及排除；不替换R10名单或恢复任何未见资格。",
    )
    exposure_summary["exclusions"] = len(keys)
    exposure_summary["new_incidental_exclusions"] = len(
        keys - set(prior_exclusions["exposed_entity_keys"])
    )
    exposure_summary["protected_intersection"] = sorted(keys & previous.protected_entities())
    comparisons = []
    values = {
        (case["source_key"], cell["concept"]): cell["value"]
        for case in cases
        if case["period_end"] == "2024-12-31"
        for cell in case["cells_total_current_noncurrent"]
    }
    for concept in sorted({key[1] for key in values}):
        old, new = values[("sap-2024", concept)], values[("sap-2025", concept)]
        comparisons.append(
            {
                "concept": concept,
                "same_period_end": "2024-12-31",
                "fy2024_report_value_eur_million": old,
                "fy2025_report_comparative_value_eur_million": new,
                "delta_eur_million": str(Decimal(new) - Decimal(old)),
                "cause_independently_verified": False,
            }
        )
    lines = [
        "# SAP R02／R03 来源复核候选",
        "",
        "仅供后续独立复核，未预填判断；不要把算式相等或超容差自动转为风险标签。",
        "两份原件均为EUR百万、合并IFRS，所有视图只来自同一发行人。",
        "2024同一时点在两份年报中的金额有差异，保持各原件版本；不得拼接。",
        "",
        "| 候选 | 原件／时点 | 总计 | 流动小计 | 非流动小计 | 残差EUR | 相对容差EUR |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for case in cases:
        total, current, noncurrent = (c["value"] for c in case["cells_total_current_noncurrent"])
        calc = case["calculation"]
        lines.append(
            f"| {case['rule']} | {case['source_key']}／{case['period_end']} | {total} | "
            f"{current} | {noncurrent} | {calc['residual_eur']} | "
            f"{calc['existing_relative_tolerance_eur']} |"
        )
    lines.extend(
        [
            "",
            "年报明确提示舍入差异可能造成金额不加总；iXBRL精度为decimals=-6。",
            "SAP2025的R03非零残差不能直接认定为财务错误，需区分展示舍入与提醒语义。",
            "运行事实、快照、本人回执与Gold均未生成；旧配额不变。",
            "",
            "逐格概念、上下文SHA、准确时点、EUR及原件定位见cases.json；",
            "两份原件信息和舍入说明见sources.json；版本差异见comparative-versions.json。",
            "",
        ]
    )
    return {
        "review-cards.md": "\n".join(lines),
        "comparative-versions.json": comparisons,
        "sources.json": [{k: v for k, v in row.items() if k != "text"} for row in sources],
        "cases.json": cases,
        "dataset-with-subtotal-sources.json": dataset,
        "exposure-exclusions.json": exclusions,
        "summary.json": {
            "originals": len(sources),
            "original_bytes": sum(row["bytes"] for row in sources),
            "source_cells": sum(len(row["cells_total_current_noncurrent"]) for row in cases),
            "candidate_views": len(cases),
            "distinct_rule_periods": len({(row["rule"], row["period_end"]) for row in cases}),
            "independent_issuers": 1,
            "source_arithmetic_gaps": sum(
                not row["calculation"]["within_existing_relative_tolerance"] for row in cases
            ),
            "source_arithmetic_passes": sum(
                row["calculation"]["within_existing_relative_tolerance"] for row in cases
            ),
            "documents": len(dataset["documents"]),
            "families": len({row["family"] for row in dataset["documents"]}),
            "exposure": exposure_summary,
            "new_gold": 0,
            "new_human_decisions": 0,
            "runtime_admissions": 0,
            "database_writes": 0,
            "model_calls": 0,
        },
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线复放禁止网络")):
        result = build()
    for name, value in result.items():
        raw = (
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        ).encode()
        path = BASE / name
        if path.exists() or "--verify" in sys.argv:
            if path.read_bytes() != raw:
                raise ValueError("小计候选或账本无法逐字重放")
        else:
            with path.open("xb") as stream:
                stream.write(raw)
    print(json.dumps(result["summary.json"], ensure_ascii=False))
