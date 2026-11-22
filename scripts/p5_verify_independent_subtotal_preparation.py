"""核对原件合并标题、申报内资源和六源格候选；记录未支持视图及负向探针。"""

import copy
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.facts.extractor import extract_facts
from app.ingest.layout import html_blocks
from app.ingest.parser import parse_document
from scripts.p5_acquire_independent_subtotal_sources import BASE as SOURCES
from scripts.p5_acquire_independent_subtotal_sources import sha
from scripts.p5_prepare_independent_subtotal_review import (
    BASE,
    cell,
    original,
    resource_context,
)
from scripts.p5_prepare_positive_audits import protected_entities
from scripts.p5_prepare_turnover_review import parsed_tables
from scripts.p5_register_sap_subtotal_sources import save


def check():
    records = {r["key"]: r for r in json.loads((SOURCES / "sources.json").read_bytes())}
    cases = json.loads((BASE / "cases.json").read_bytes())
    gaps = json.loads((BASE / "gaps.json").read_bytes())
    witnesses, readiness = [], []
    metrics = {
        "Assets": "total_assets",
        "CurrentAssets": "total_current_assets",
        "NoncurrentAssets": "total_noncurrent_assets",
        "Liabilities": "total_liabilities",
        "CurrentLiabilities": "total_current_liabilities",
        "NoncurrentLiabilities": "total_noncurrent_liabilities",
    }
    for key in ("nokia-2025", "ericsson-2025"):
        raw = original(records[key])
        parsed = parse_document(raw, filename=key + ".html")
        native, _ = extract_facts(parsed.tables, parsed.blocks)
        wanted = {
            (c["table_ordinal"], (c["row"], c["col"]))
            for case in cases
            if case["source_key"] == key
            for c in case["cells"]
        }
        hits = [c for c in native if (c.source_table_ordinal, c.source_cell) in wanted]
        for case in [c for c in cases if c["source_key"] == key]:
            count = 0
            for expected in case["cells"]:
                matched = [
                    c
                    for c in hits
                    if (c.source_table_ordinal, c.source_cell)
                    == (expected["table_ordinal"], (expected["row"], expected["col"]))
                ]
                if len(matched) == 1:
                    c = matched[0]
                    if (
                        c.metric_code,
                        c.value,
                        str(c.period_end),
                        c.currency,
                        c.scale,
                        str(c.scope),
                    ) == (
                        metrics[expected["concept"]],
                        Decimal(expected["value"]),
                        case["period_end"],
                        expected["currency"],
                        expected["scale"],
                        "consolidated",
                    ):
                        count += 1
            readiness.append(
                {
                    "case_id": case["case_id"],
                    "qualified_native_cells": count,
                    "required_cells": 3,
                    "complete_native_qualified": count == 3,
                }
            )
        blocks = html_blocks(raw.decode("utf-8"))
        for ordinal in sorted({loc[0] for loc in wanted}):
            indices = [i for i, b in enumerate(blocks) if b.source_table_ordinal == ordinal]
            if len(indices) != 1:
                raise ValueError("完整表没有唯一正文块")
            preceding = blocks[max(0, indices[0] - 4) : indices[0]]
            titles = [b for b in preceding if b.text and "consolidated" in b.text.lower()]
            if len(titles) != 1:
                raise ValueError("完整源表缺少明确合并标题")
            title = titles[0]
            actual_table = next(t for t in parsed.tables if t.ordinal == ordinal)
            witnesses.append(
                {
                    "source_key": key,
                    "source_sha256": records[key]["sha256"],
                    "table_ordinal": ordinal,
                    "consolidated_heading": title.text,
                    "heading_source_anchor": title.source_anchor,
                    "heading_sha256": sha(title.text.encode()),
                    "table_source_anchor": blocks[indices[0]].source_anchor,
                    "actual_statement_kind": str(actual_table.statement_kind),
                    "native_source_cell_candidates": sum(
                        c.source_table_ordinal == ordinal for c in hits
                    ),
                }
            )
    if (
        len(cases) != 6
        or len(gaps) != 1
        or any(c["source_key"] == "ericsson-2025" and c["rule"] == "R03" for c in cases)
    ):
        raise ValueError("六候选及两个未支持期间必须保留完整分母")
    rejected = []

    def reject(name, operation):
        try:
            operation()
        except ValueError as exc:
            rejected.append({"probe": name, "rejected": True, "reason": str(exc)})
        else:
            raise ValueError("源格篡改未被拒绝: " + name)

    nokia = records["nokia-2025"]
    reject("wrong_original_sha", lambda: original({**nokia, "sha256": "0" * 64}))
    reject(
        "cross_issuer_resource", lambda: resource_context(nokia, records["ericsson-2025-wrapper"])
    )
    row = cases[0]["cells"][0]
    tables, _, tags = parsed_tables(original(nokia))
    _, contexts = resource_context(nokia, nokia)
    table = next(t for t in tables if t.ordinal == row["table_ordinal"])
    loc = row["row"], row["col"]
    period = tuple(row["period_end_start"])
    reject(
        "cross_period",
        lambda: cell(
            table, loc, row["concept"], ("2023-12-31", None), nokia, nokia, contexts, tags
        ),
    )
    bad_context = copy.deepcopy(contexts)
    bad_context[row["context_ref"]] = bad_context[row["context_ref"]].replace(
        "0000924613", "0000717826"
    )
    # CIK原文可能不带零；两种真实编码形式均明确替换。
    bad_context[row["context_ref"]] = bad_context[row["context_ref"]].replace(
        ">924613<", ">717826<"
    )
    reject(
        "wrong_context_issuer",
        lambda: cell(table, loc, row["concept"], period, nokia, nokia, bad_context, tags),
    )
    bad_tags = copy.deepcopy(tags)

    for attr in bad_tags[(row["context_ref"], row["concept"], Decimal(row["value"]))]:
        attr["scale"] = "3"
    reject(
        "changed_ixbrl_scale",
        lambda: cell(table, loc, row["concept"], period, nokia, nokia, contexts, bad_tags),
    )
    rejected.append(
        {
            "probe": "missing_liabilities_total_not_derived",
            "rejected": True,
            "reason": "Ericsson R03两期间均不生成补造总计或clear标签",
        }
    )
    save(
        BASE / "scope-and-boundary-verification.json",
        {
            "scope_witnesses": witnesses,
            "negative_probes": rejected,
            "negative_probes_passed": len(rejected),
            "candidate_views": 6,
            "unsupported_period_views": 2,
            "total_source_rule_period_slots": 8,
            "native_qualified_views": sum(r["complete_native_qualified"] for r in readiness),
            "native_readiness": readiness,
            "database_writes": 0,
            "model_calls": 0,
        },
    )
    prior = (BASE / "review.md").read_bytes()
    extra = (
        "\n合并口径及原生资格补充：[原件标题、真实锚点及六项边界验证](scope-and-boundary-verification.json)。"
        "六个视图均来自明确的合并报表标题；Nokia两个R02有完整原生候选，"
        "Nokia负债续表仍other，Ericsson原生资格仍缺项；以完整生产解析为准，"
        "不把基础表提取器的other快照当成最终产品分类。"
        "Ericsson的两项R03来源期间缺口计入八个来源／规则／期间槽位，不能删掉以六项候选冒称全部可评估。\n"
    ).encode()
    card = prior + extra
    path = BASE / "review-with-scope.md"
    if path.exists() and path.read_bytes() != card:
        raise ValueError("不能覆盖已冻结复核卡")
    path.write_bytes(card)
    binding = {
        "review_card_sha256": sha(card),
        "cases_sha256": sha((BASE / "cases.json").read_bytes()),
        "scope_verification_sha256": sha(
            (BASE / "scope-and-boundary-verification.json").read_bytes()
        ),
        "human_review": None,
        "new_gold": 0,
    }
    save(BASE / "review-binding.json", binding)
    return {
        "candidate_views": 6,
        "unsupported_period_views": 2,
        "scope_witnesses": len(witnesses),
        "negative_probes_passed": len(rejected),
        "new_gold": 0,
    }


def exposure_followup():
    parent = SOURCES / "exposure-exclusions.json"
    boundary = json.loads(parent.read_bytes())
    # 仅检索结果页出现的申报路径；CIK提示保守排除，不声称已验证其发行主体或阅读全文。
    hints = {
        "1104659",
        "1924482",
        "715153",
        "1823986",
        "1067491",
        "1289877",
        "1738699",
        "1015820",
        "2033377",
        "1119639",
        "1969401",
        "1973832",
        "1900304",
        "1000184",
    }
    old = set(boundary["exposed_entity_keys"])
    keys = old | hints
    boundary.update(
        parent_exclusions_sha256=sha(parent.read_bytes()),
        exposed_entity_keys=sorted(keys),
        new_search_result_cik_hints=sorted(hints),
        new_search_only_exclusions=sorted(keys - old),
        search_result_identity_verified=False,
        incidental_full_body_reads=0,
        protected_incidental_intersection=sorted(keys & protected_entities()),
        boundary="两家开发原件后继，另记录限定SEC检索返回的旁及申报路径；CIK提示仅作保守排除，未打开其正文，不改变密封名册。",
    )
    save(SOURCES / "exposure-exclusions-v2.json", boundary)
    return {
        "exclusions": len(keys),
        "search_additions": len(keys - old),
        "protected_incidental_intersection": sorted(keys & protected_entities()),
    }


if __name__ == "__main__":
    print(json.dumps({**check(), **exposure_followup()}))
