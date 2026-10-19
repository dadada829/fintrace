"""补齐原有周转案例的历史源格和披露依据；保留旧批次与风险判断缺口。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest
from app.ingest.layout import html_blocks
from app.rules.equations import decimal_context
from scripts import p5_prepare_turnover_review as previous
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r07-r08-history-v1"
EXPECTED_SOURCES = {
    "msft-2023",
    "msft-2022",
    "amzn-2023",
    "amzn-2022",
    "adbe-2022",
    "orcl-2022",
    "orcl-2021",
    "wmt-2023",
    "wmt-2022",
}
NARRATIVES = {
    "aapl-2025": {
        "blocks": (225, 506),
        "quote": "not covered by collateral, third-party bank support or financing arrangements, or credit insurance",  # noqa: E501
        "assessment": "年报披露贸易应收的信用风险与客户集中度；选取段落没有将本次约 2.72 天增幅明确归因为收款恶化，不能据此判重大异常。",  # noqa: E501
    },
    "msft-2025": {
        "blocks": (859,),
        "quote": "best estimate of credit losses inherent in the accounts receivable and financing receivable balances",  # noqa: E501
        "assessment": "选取段落说明坏账准备基于问题账款、历史经验和当前证据；属于会计估计方法，不足以证明本次约 3.31 天增幅构成重大收款异常。",  # noqa: E501
    },
    "orcl-2024": {
        "blocks": (1074, 1096, 1190),
        "quote": "impairment losses recognized on our receivables were immaterial",
        "assessment": "年报说明收入确认与开票时点可能不同，且所列三年应收减值损失不重大；Cerner 并购亦须作为可比性因素检查，不能认定其导致本次约 4.09 天变化。现有段落不足以判重大收款异常。",  # noqa: E501
    },
}


class HistoryGap(ValueError):  # noqa: N818
    def __init__(self, reason, evidence=None):
        self.reason = reason
        self.evidence = evidence
        super().__init__(reason)


def consensus(cells, reason):
    if not cells:
        raise HistoryGap("missing_source_cell")
    if len({(c["value"], c["period"]["start"], c["period"]["end"]) for c in cells}) != 1:
        raise HistoryGap(reason, cells)
    return {**cells[0], "corroborating_cells": cells[1:]}


def is_balance_table(table):
    return any((v or "").strip().casefold() == "total assets" for row in table.grid for v in row)


def balances(pool, end, concept):
    cells = []
    for spec, parsed in pool:
        if any(
            is_balance_table(t)
            and any(
                code == concept and t.cell_periods.get(loc) == (end, None)
                for loc, code in t.cell_concepts.items()
            )
            for t in parsed[0]
        ):
            cell = previous.balance_cell(parsed, spec["source_sha256"], end, concept)
            cell["source_id"] = spec["source_id"]
            cells.append(cell)
    return consensus(cells, "balance_revision_conflict")


def income(pool, end, concept, start=None):
    cells = []
    for spec, parsed in pool:
        for table in parsed[0]:
            if "EarningsPerShareDiluted" not in table.cell_concepts.values():
                continue
            for loc, code in table.cell_concepts.items():
                period = table.cell_periods.get(loc)
                if code != concept or not period or period[0] != end or period[1] is None:
                    continue
                days = (date.fromisoformat(end) - date.fromisoformat(period[1])).days + 1
                if not 360 <= days <= 371 or (start is not None and period[1] != start):
                    continue
                context = parsed[1][table.cell_context_refs[loc]]
                if re.search(
                    r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b",
                    context,
                    re.IGNORECASE,
                ):
                    continue
                cell = previous.source_cell(
                    parsed,
                    spec["source_sha256"],
                    table,
                    *loc,
                    {"kind": "duration", "start": period[1], "end": end},
                    concept,
                )
                cell["source_id"] = spec["source_id"]
                cells.append(cell)
    return consensus(cells, "income_revision_or_period_conflict")


def compare(candidate, inputs, pool):
    period, code = candidate["period"], candidate["rule_code"]
    denominator = inputs["policy"]["revenue_metric"] if code == "R07" else "cost_of_revenue"
    facts = inputs["target"]["snapshot"]["facts"]
    current_facts = [f for f in facts if f["metric_code"] == denominator and f["period"] == period]
    if len(current_facts) != 1:
        raise HistoryGap("missing_or_ambiguous_current_amount")
    fact = current_facts[0]
    src = fact["source"]
    current_parsed = pool[0][1]
    original = previous.existing_cell(fact, current_parsed, pool[0][0]["source_sha256"])
    concept = original["concept"]
    current_amount = income(pool, period["end"], concept, period["start"])
    if (
        Decimal(current_amount["value"]) != Decimal(fact["value"])
        or src["file_sha256"] != candidate["source_sha256"]
    ):
        raise ValueError("当前金额与冻结候选或原事实不符")
    prior_end = str(date.fromisoformat(period["start"]) - timedelta(days=1))
    prior_amount = income(pool, prior_end, concept)
    prior = prior_amount["period"]
    lengths = [
        (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
        for p in (prior, period)
    ]
    if abs(lengths[1] - lengths[0]) > 1:
        raise HistoryGap(
            "period_day_difference_exceeds_one",
            {
                "prior_period": prior,
                "current_period": period,
                "actual_days": lengths,
                "prior_amount_source": prior_amount,
                "current_amount_source": current_amount,
            },
        )
    balance, balance_concept = previous.METRICS[code]
    opening_end = str(date.fromisoformat(prior["start"]) - timedelta(days=1))
    cells = {
        "prior_opening": balances(pool, opening_end, balance_concept),
        "shared_balance": balances(pool, prior_end, balance_concept),
        "current_closing": balances(pool, period["end"], balance_concept),
        "prior_amount": prior_amount,
        "current_amount": current_amount,
    }
    with localcontext(decimal_context(previous.DECIMAL_POLICY)):
        prior_days = previous.turnover(
            Decimal(cells["prior_opening"]["value"]),
            Decimal(cells["shared_balance"]["value"]),
            Decimal(prior_amount["value"]),
            prior["start"],
            prior["end"],
        )
        current_days = previous.turnover(
            Decimal(cells["shared_balance"]["value"]),
            Decimal(cells["current_closing"]["value"]),
            Decimal(current_amount["value"]),
            period["start"],
            period["end"],
        )
        difference = current_days - prior_days
    return {
        "case_id": candidate["case_id"],
        "source_id": candidate["source_id"],
        "rule_code": code,
        "candidate_sha256": sha(
            json.dumps(
                candidate, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
        ),
        "source_sha256": candidate["source_sha256"],
        "period": period,
        "prior_period": prior,
        "balance_metric": balance,
        "denominator_metric": denominator,
        "source_cells": cells,
        "actual_period_days": lengths,
        "prior_turnover_days": str(prior_days),
        "current_turnover_days": str(current_days),
        "days_increase": str(difference),
        "directional_judgment": "increased" if difference > 0 else "not_increased",
        "risk_label": None if difference > 0 else False,
        "review_actor": "codex",
        "accepted_by": "user",
        "authorization_exact": "继续做下一步",
        "independent_review": False,
        "is_independent_gold": False,
        "runtime_input_admitted": False,
        "runtime_threshold": None,
    }


def narrative_notes(key, raw, digest):
    spec = NARRATIVES[key]
    blocks = html_blocks(raw.decode("utf-8"))
    selected = []
    for index in spec["blocks"]:
        text = blocks[index].text
        selected.append({"block_ordinal": index, "full_block_sha256": sha(text.encode())})
    matching = [i for i in spec["blocks"] if spec["quote"] in blocks[i].text]
    if len(matching) != 1:
        raise ValueError("披露短引文与绑定段落不符")
    ordinal = matching[0]
    start = blocks[ordinal].text.index(spec["quote"])
    return {
        "source_id": key,
        "source_sha256": digest,
        "blocks": selected,
        "quote": {
            "block_ordinal": ordinal,
            "start_char": start,
            "end_char": start + len(spec["quote"]),
            "text": spec["quote"],
        },
        "assessment": spec["assessment"],
        "review_actor": "codex",
        "materiality_verdict": "insufficient_to_establish_material_abnormality",
        "risk_label": None,
        "runtime_disclosure_admitted": False,
    }


def build_payloads():
    frozen_files(PACKET)
    parent_sha = frozen_files(previous.OUT)
    candidates = list(map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines()))
    old_cases = json.loads((previous.OUT / "cases.json").read_bytes())
    old_by_id = {c["case_id"]: c for c in old_cases}
    old_coverage = {
        c["case_id"]: c for c in json.loads((previous.OUT / "coverage.json").read_bytes())
    }
    specs = json.loads((OUT / "sources.json").read_bytes())
    if {s["source_id"] for s in specs} != EXPECTED_SOURCES or len(specs) != len(EXPECTED_SOURCES):
        raise ValueError("历史补充仅限已指定的九份原件")
    registered, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if protected & {s["entity_key"] for s in specs}:
        raise ValueError("补充来源与保护留出主体重合")
    source_by_id = {s.document.document_id: s for s in registered}
    dataset = json.loads((previous.OUT / "dataset-with-turnover.json").read_bytes())
    for spec in specs:
        expected = previous.SUPPLEMENTS[
            next(
                k
                for k in previous.SUPPLEMENTS
                if k.split("-")[0] == spec["source_id"].split("-")[0]
            )
        ]
        if spec["entity_key"] != expected["entity_key"]:
            raise ValueError("补充来源的主体身份不符")
        path = ROOT / spec["local_path"]
        if (
            path.resolve() != (previous.CACHE / (spec["source_id"] + ".html")).resolve()
            or sha(path.read_bytes()) != spec["source_sha256"]
        ):
            raise ValueError("历史原件路径或字节变化")
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(
                        NAMESPACE_URL,
                        spec["source_url"] + "#sha256=" + spec["source_sha256"],
                    )
                ),
                "file_sha256": spec["source_sha256"],
                "family": spec["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": spec["source_url"],
                "license_basis": "SEC 公开年报，仅本地研究核对。",
                "dependency_keys": [
                    spec["family"],
                    f"entity:{spec['entity_key']}:development-consumed",
                ],
            }
        )
    DatasetManifest.model_validate(dataset)
    cases, coverage, notes, inputs_digests = [], {}, [], {}
    for key, parent_spec in previous.SUPPLEMENTS.items():
        folder = (
            "period-policy-v1"
            if key in ("aapl-2025", "msft-2025", "amzn-2025")
            else "r11-admission-v1"
        )
        if key == "adbe-2024":
            folder = "offline"
        input_raw = (previous.EVIDENCE / folder / key / "inputs.json").read_bytes()
        if any(
            c["inputs_file_sha256"] != sha(input_raw) for c in old_cases if c["source_id"] == key
        ):
            raise ValueError("父批次的事实输入变化")
        inputs = json.loads(input_raw)
        inputs_digests[key] = sha(input_raw)
        source = source_by_id[key]
        current_raw = verified_bytes(source)
        pool = [
            (
                {"source_id": key, "source_sha256": source.document.source_sha256},
                previous.parsed_tables(current_raw),
            )
        ]
        parent_raw = (previous.CACHE / (parent_spec["source_id"] + ".html")).read_bytes()
        if sha(parent_raw) != parent_spec["source_sha256"]:
            raise ValueError("J 批补充原件变化")
        pool.append((parent_spec, previous.parsed_tables(parent_raw)))
        for spec in specs:
            if spec["entity_key"] == source.document.entity_key:
                pool.append(
                    (
                        spec,
                        previous.parsed_tables((ROOT / spec["local_path"]).read_bytes()),
                    )
                )
        if key in NARRATIVES:
            note = narrative_notes(key, current_raw, source.document.source_sha256)
            note["source_url"] = source.document.source_url
            notes.append(note)
        for candidate in candidates:
            case_id = candidate["case_id"]
            if candidate["source_id"] != key or candidate["rule_code"] not in previous.METRICS:
                continue
            prior_status = old_coverage[case_id]
            if case_id in old_by_id or prior_status.get("reason") in {
                "missing_required_balance_metric",
                "receivables_include_other_amounts_scope_unresolved",
            }:
                coverage[case_id] = prior_status
                continue
            try:
                case = compare(candidate, inputs, pool)
            except HistoryGap as gap:
                coverage[case_id] = {
                    "case_id": case_id,
                    "status": "unassessed",
                    "reason": gap.reason,
                    "evidence": gap.evidence,
                }
                continue
            case.update(display_id=f"K{len(cases) + 1}", inputs_file_sha256=sha(input_raw))
            cases.append(case)
            coverage[case_id] = {
                "case_id": case_id,
                "status": "assistant_reviewed_direction_only",
                "display_id": case["display_id"],
            }
    new_ids = {c["case_id"] for c in cases}
    if new_ids & old_by_id.keys() or len(new_ids) != len(cases):
        raise ValueError("新旧案例不得重复计数")
    ordered_coverage = [
        coverage[c["case_id"]] for c in candidates if c["rule_code"] in previous.METRICS
    ]
    previous_summary = json.loads((previous.OUT / "summary.json").read_bytes())
    reasons = Counter(c["reason"] for c in ordered_coverage if c["status"] == "unassessed")
    summary = {
        "date_local": "2026-10-19",
        "candidate_cases_checked": len(ordered_coverage),
        "new_assistant_reviewed_cases": len(cases),
        "new_increased_cases": sum(c["directional_judgment"] == "increased" for c in cases),
        "new_assistant_negative_labels": sum(c["risk_label"] is False for c in cases),
        "total_turnover_reviewed_cases": len(old_cases) + len(cases),
        "unassessed_turnover_cases": sum(reasons.values()),
        "unassessed_reasons": dict(reasons),
        "total_reviewed_cases": previous_summary["total_reviewed_cases"] + len(cases),
        "total_assistant_reviewed_cases": previous_summary["total_assistant_reviewed_cases"]
        + len(cases),
        "cases_without_any_review": previous_summary["cases_without_any_review"] - len(cases),
        "independently_reviewed_cases": previous_summary["independently_reviewed_cases"],
        "independent_gold_cases": previous_summary["independent_gold_cases"],
        "independent_gold_added": 0,
        "cases_without_independent_gold": previous_summary["cases_without_independent_gold"],
        "new_sources": len(specs),
        "consumed_local_files": len(dataset["documents"]),
        "consumed_report_families": len({d["family"] for d in dataset["documents"]}),
        "parent_batch_manifest_sha256": parent_sha,
        "inputs_file_sha256": inputs_digests,
        "narrative_cases_checked": len(notes),
        "new_material_risk_positive_labels": 0,
        "thresholds_calibrated": False,
        "runtime_reports_changed": False,
        "model_send_attempts": 0,
    }
    diagnostic_rows = []
    all_turnover = old_cases + cases
    for code in previous.METRICS:
        selected = [c for c in all_turnover if c["rule_code"] == code]
        for threshold in ("0", "1", "2", "3", "4", "5", "7", "10"):
            diagnostic_rows.append(
                {
                    "rule_code": code,
                    "diagnostic_threshold_days": threshold,
                    "reviewed_cases": len(selected),
                    "triggered_directional_cases": sum(
                        Decimal(c["days_increase"]) > Decimal(threshold) for c in selected
                    ),
                }
            )
    diagnostics = {
        "purpose": "仅显示非负阈值对现有开发算式的影响，不选择业务阈值",
        "selected_threshold": None,
        "performance_metrics": None,
        "reason": "风险正例尚无重大性结论；助手负例不满足独立复核门，不能报告准确率、召回率或 F1。",
        "runtime_policy_changed": False,
        "rows": diagnostic_rows,
    }
    return {
        name: json_bytes(data)
        for name, data in {
            "cases.json": cases,
            "coverage.json": ordered_coverage,
            "narrative-notes.json": notes,
            "dataset-with-history.json": dataset,
            "summary.json": summary,
            "threshold-diagnostics.json": diagnostics,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("历史核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("历史周转证据或计算变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
