"""用原年报源格补齐周转比较；记录助手核对，不准入快照或选择风险阈值。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from datetime import date, timedelta
from decimal import Decimal, localcontext
from html import unescape
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.contracts import DecimalPolicy
from app.diligence.datasets import DatasetManifest
from app.ingest.html_tables import extract_tables
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.normalize import parse_number
from app.rules.equations import decimal_context
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

EVIDENCE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
OUT = PACKET / "batches/r07-r08-turnover-v1"
CACHE = ROOT / "backend/var/p5-development-source-research/2026-10-19"
SUPPLEMENTS = {
    "aapl-2025": {
        "source_id": "aapl-2024",
        "entity_key": "320193",
        "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm",
        "source_sha256": "37820369d5951fbeee40254dc7f37a41913c5baa55e255abb8e6154a86e772f4",
        "family": "SEC-320193-fy2024",
    },
    "msft-2025": {
        "source_id": "msft-2024",
        "entity_key": "789019",
        "source_url": "https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm",
        "source_sha256": "f24f03f765f9316be2708e0aa378cb8dedb62fafc6aca137a6cc8f15a11d3a80",
        "family": "SEC-789019-fy2024",
    },
    "amzn-2025": {
        "source_id": "amzn-2024",
        "entity_key": "1018724",
        "source_url": "https://www.sec.gov/Archives/edgar/data/1018724/000101872425000004/amzn-20241231.htm",
        "source_sha256": "93afb514b0fd416a10aad61233bcba7d9b8a07a92ad461499ff52942afc8a980",
        "family": "SEC-1018724-fy2024",
    },
    "adbe-2024": {
        "source_id": "adbe-2023",
        "entity_key": "796343",
        "source_url": "https://www.sec.gov/Archives/edgar/data/796343/000079634324000006/adbe-20231201.htm",
        "source_sha256": "5fb4c843ab34432a22305d61deea0e3ad0600615720e1b8c63075800330c5058",
        "family": "SEC-796343-fy2023",
    },
    "orcl-2024": {
        "source_id": "orcl-2023",
        "entity_key": "1341439",
        "source_url": "https://www.sec.gov/Archives/edgar/data/1341439/000095017023028914/orcl-20230531.htm",
        "source_sha256": "b98b1be7dc03cb2b455d87328417bf03e986cec6d0324d24bb07e43b8e5c3eee",
        "family": "SEC-1341439-fy2023",
    },
    "wmt-2025": {
        "source_id": "wmt-2024",
        "entity_key": "104169",
        "source_url": "https://www.sec.gov/Archives/edgar/data/104169/000010416924000056/wmt-20240131.htm",
        "source_sha256": "edb51059f325ee91e9143264ea0985784238a2fb4291d4a00c6df679c006f755",
        "family": "SEC-104169-fy2024",
    },
}
METRICS = {
    "R07": ("accounts_receivable_net", "AccountsReceivableNetCurrent"),
    "R08": ("inventories", "InventoryNet"),
}
DECIMAL_POLICY = DecimalPolicy(
    precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
)


def parsed_tables(raw):
    html = raw.decode("utf-8")
    tables = extract_tables(html)
    annotate_inline_context(tables, html)
    contexts = dict(
        re.findall(
            r'<xbrli:context\s+id="([^"]+)"[^>]*>(.*?)</xbrli:context>',
            html,
            re.DOTALL | re.IGNORECASE,
        )
    )
    tags = {}
    for attrs, body in re.findall(
        r"<ix:nonfraction\b([^>]*)>(.*?)</ix:nonfraction>",
        html,
        re.DOTALL | re.IGNORECASE,
    ):
        attributes = {k.lower(): v for k, v in re.findall(r'([\w:]+)="([^"]*)"', attrs)}
        key = (
            attributes.get("contextref"),
            attributes.get("name", "").split(":")[-1],
            parse_number(unescape(re.sub("<[^>]+>", "", body))),
        )
        tags.setdefault(key, []).append(attributes)
    return tables, contexts, tags


def source_cell(parsed, digest, table, row, col, period, concept):
    _, contexts, tags = parsed
    loc = (row, col)
    value = parse_number(table.grid[row][col])
    expected = (period["end"], period["start"])
    context = table.cell_context_refs.get(loc)
    attrs = tags.get((context, concept, value), [])
    if (
        value is None
        or table.cell_periods.get(loc) != expected
        or table.cell_concepts.get(loc) != concept
        or table.cell_currencies.get(loc) != "USD"
        or not context
        or context not in contexts
        or re.search(
            r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b",
            contexts[context],
            re.IGNORECASE,
        )
        or not attrs
        or any(a.get("scale") != "6" or a.get("sign") for a in attrs)
    ):
        raise ValueError("源格金额、概念、期间、合并范围或百万美元单位不一致")
    return {
        "source_sha256": digest,
        "table_ordinal": table.ordinal,
        "row": row,
        "col": col,
        "row_text": table.grid[row],
        "row_sha256": sha(json_bytes(table.grid[row])),
        "table_sha256": sha(json_bytes(table.grid)),
        "raw_text": table.raw_overrides.get(loc, table.grid[row][col]),
        "concept": concept,
        "context_ref": context,
        "context_sha256": sha(contexts[context].encode()),
        "period": period,
        "value": str(value),
        "currency": "USD",
        "scale": 1000000,
    }


def existing_cell(fact, parsed, expected_digest):
    src = fact["source"]
    if src["file_sha256"] != expected_digest or (
        fact["unit"],
        fact["scale"],
        fact["currency"],
        fact["scope"],
        fact["period_precision"],
    ) != ("million", 1000000, "USD", "consolidated", "exact"):
        raise ValueError("已有事实的原件、单位或范围不符")
    table = next(t for t in parsed[0] if t.ordinal == src["table_ordinal"])
    cell = source_cell(
        parsed,
        src["file_sha256"],
        table,
        src["row"],
        src["col"],
        fact["period"],
        table.cell_concepts[(src["row"], src["col"])],
    )
    if Decimal(cell["value"]) != Decimal(fact["value"]):
        raise ValueError("源格金额与已有事实不一致")
    cell["fact_id"] = fact["fact_id"]
    return cell


def balance_cell(parsed, digest, end, concept):
    period = {"kind": "point_in_time", "start": None, "end": end}
    matches = [
        source_cell(parsed, digest, t, row, col, period, concept)
        for t in parsed[0]
        if any((v or "").strip().casefold() == "total assets" for line in t.grid for v in line)
        for (row, col), code in t.cell_concepts.items()
        if code == concept and t.cell_periods.get((row, col)) == (end, None)
    ]
    if len(matches) != 1:
        raise ValueError("期初余额源格缺失或存在歧义")
    return matches[0]


def turnover(opening, closing, amount, start, end):
    if opening < 0 or closing < 0 or amount <= 0:
        raise ValueError("普通周转公式拒绝负余额或非正分母")
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    with localcontext(decimal_context(DECIMAL_POLICY)):
        return ((opening + closing) / 2) / amount * Decimal(days)


def build_payloads():
    frozen_files(PACKET)
    candidates = list(map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines()))
    sources, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if protected & {s["entity_key"] for s in SUPPLEMENTS.values()}:
        raise ValueError("新增来源不能与保护留出主体重合")
    parent_path = EVIDENCE / "followup-v1/dataset-with-supplement.json"
    dataset = json.loads(parent_path.read_bytes())
    supplement_parsed, supplement_records = {}, []
    for key, spec in SUPPLEMENTS.items():
        path = CACHE / (spec["source_id"] + ".html")
        raw = path.read_bytes()
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("补充原件字节变化")
        supplement_parsed[key] = parsed_tables(raw)
        record = {
            **spec,
            "bytes": len(raw),
            "local_path": path.relative_to(ROOT).as_posix(),
            "content_exposed": True,
            "split": "dev",
            "business_admitted": False,
        }
        supplement_records.append(record)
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
    snapshots, inputs_sha = {}, {}
    for key in (
        "aapl-2025",
        "msft-2025",
        "amzn-2025",
        "adbe-2024",
        "orcl-2024",
        "wmt-2025",
    ):
        folder = (
            "period-policy-v1"
            if key in ("aapl-2025", "msft-2025", "amzn-2025")
            else "r11-admission-v1"
        )
        if key == "adbe-2024":
            folder = "offline"
        raw = (EVIDENCE / folder / key / "inputs.json").read_bytes()
        inputs = json.loads(raw)
        snapshots[key] = inputs
        inputs_sha[key] = sha(raw)
    cases, coverage = [], []
    current_sources = {s.document.document_id: s for s in sources}
    current_parsed = {
        key: parsed_tables(verified_bytes(current_sources[key])) for key in SUPPLEMENTS
    }
    for candidate in candidates:
        code, key = candidate["rule_code"], candidate["source_id"]
        if code not in METRICS:
            continue
        inputs = snapshots[key]
        snapshot = inputs["target"]["snapshot"]
        period = candidate["period"]
        durations = sorted(
            (p for p in snapshot["analysis"]["periods"] if p["kind"] == "duration"),
            key=lambda p: p["end"],
        )
        prior = next((p for p in reversed(durations) if p["end"] < period["end"]), None)
        reason = None
        if code == "R07" and key == "amzn-2025":
            reason = "receivables_include_other_amounts_scope_unresolved"
        elif not any(f["metric_code"] == METRICS[code][0] for f in snapshot["facts"]):
            reason = "missing_required_balance_metric"
        elif prior is None:
            reason = "missing_prior_complete_duration"
        elif (
            abs(
                (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days
                - (date.fromisoformat(prior["end"]) - date.fromisoformat(prior["start"])).days
            )
            > 1
        ):
            reason = "period_day_difference_exceeds_one"
        elif key not in SUPPLEMENTS or period != durations[-1]:
            reason = "missing_opening_balance_or_source_scope"
        if reason:
            coverage.append(
                {
                    "case_id": candidate["case_id"],
                    "status": "unassessed",
                    "reason": reason,
                }
            )
            continue
        digest = current_sources[key].document.source_sha256
        if candidate["source_sha256"] != digest or inputs["policy"]["equations"][
            "decimal"
        ] != DECIMAL_POLICY.model_dump(mode="json"):
            raise ValueError("候选原件或精确小数政策不符")
        if date.fromisoformat(prior["end"]) + timedelta(days=1) != date.fromisoformat(
            period["start"]
        ):
            raise ValueError("期间必须连续")
        balance, concept = METRICS[code]
        denominator = inputs["policy"]["revenue_metric"] if code == "R07" else "cost_of_revenue"
        facts = snapshot["facts"]

        def fact(metric, selected_period, facts=facts):
            matches = [
                f for f in facts if f["metric_code"] == metric and f["period"] == selected_period
            ]
            if len(matches) != 1:
                raise ValueError("计算事实缺失或歧义")
            return matches[0]

        parsed = current_parsed[key]
        opening_end = str(date.fromisoformat(prior["start"]) - timedelta(days=1))
        opening = balance_cell(
            supplement_parsed[key],
            SUPPLEMENTS[key]["source_sha256"],
            opening_end,
            concept,
        )
        middle_fact = fact(balance, {"kind": "point_in_time", "start": None, "end": prior["end"]})
        closing_fact = fact(balance, {"kind": "point_in_time", "start": None, "end": period["end"]})
        middle, closing = (
            existing_cell(middle_fact, parsed, digest),
            existing_cell(closing_fact, parsed, digest),
        )
        overlap = balance_cell(
            supplement_parsed[key],
            SUPPLEMENTS[key]["source_sha256"],
            prior["end"],
            concept,
        )
        if Decimal(overlap["value"]) != Decimal(middle["value"]):
            raise ValueError("跨年报重叠余额不同，须核查重述或口径变更")
        prior_amount = existing_cell(fact(denominator, prior), parsed, digest)
        current_amount = existing_cell(fact(denominator, period), parsed, digest)
        with localcontext(decimal_context(DECIMAL_POLICY)):
            prior_days = turnover(
                Decimal(opening["value"]),
                Decimal(middle["value"]),
                Decimal(prior_amount["value"]),
                prior["start"],
                prior["end"],
            )
            current_days = turnover(
                Decimal(middle["value"]),
                Decimal(closing["value"]),
                Decimal(current_amount["value"]),
                period["start"],
                period["end"],
            )
            difference = current_days - prior_days
        cases.append(
            {
                "display_id": f"J{len(cases) + 1}",
                "case_id": candidate["case_id"],
                "rule_code": code,
                "source_id": key,
                "candidate_sha256": sha(
                    json.dumps(
                        candidate,
                        sort_keys=True,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode()
                ),
                "source_sha256": candidate["source_sha256"],
                "inputs_file_sha256": inputs_sha[key],
                "period": period,
                "prior_period": prior,
                "formula": "((opening + closing) / 2) / annual_amount * actual_calendar_days",
                "denominator_metric": denominator,
                "source_cells": {
                    "prior_opening": opening,
                    "shared_balance": middle,
                    "current_closing": closing,
                    "overlap_balance": overlap,
                    "prior_amount": prior_amount,
                    "current_amount": current_amount,
                },
                "prior_turnover_days": str(prior_days),
                "current_turnover_days": str(current_days),
                "days_increase": str(difference),
                "directional_judgment": "increased" if difference > 0 else "not_increased",
                "risk_label": None if difference > 0 else False,
                "risk_label_basis": "增幅为正仅证明方向，重大性阈值未定"
                if difference > 0
                else "天数未增加，不满足非负阈值的严格大于条件",
                "review_actor": "codex",
                "accepted_by": "user",
                "authorization_exact": "继续下一步吧",
                "authorization_context": "用户同意继续 R07/R08 样本核对，沿用助手核对、用户授权采用的记录方式",  # noqa: E501
                "independent_review": False,
                "is_independent_gold": False,
                "runtime_input_admitted": False,
                "runtime_threshold": None,
            }
        )
        coverage.append(
            {
                "case_id": candidate["case_id"],
                "status": "assistant_reviewed_direction_only",
            }
        )
    summary = {
        "date_local": "2026-10-19",
        "candidate_cases_checked": len(coverage),
        "assistant_reviewed_cases": len(cases),
        "increased_cases": sum(c["directional_judgment"] == "increased" for c in cases),
        "not_increased_cases": sum(c["directional_judgment"] == "not_increased" for c in cases),
        "risk_labels_withheld": sum(c["risk_label"] is None for c in cases),
        "assistant_negative_labels": sum(c["risk_label"] is False for c in cases),
        "unassessed_cases": sum(c["status"] == "unassessed" for c in coverage),
        "independent_gold_added": 0,
        "new_development_sources": len(supplement_records),
        "consumed_local_files": len(dataset["documents"]),
        "consumed_report_families": len({d["family"] for d in dataset["documents"]}),
        "parent_dataset_sha256": sha(parent_path.read_bytes()),
        "runtime_reports_changed": False,
        "thresholds_calibrated": False,
        "model_send_attempts": 0,
    }
    progress_raw = (PACKET / "reviews/round-012/progress.json").read_bytes()
    progress = json.loads(progress_raw)
    independent_ids = set()
    for name in progress["included_rounds"]:
        data = json.loads((PACKET / "reviews" / name / "review.json").read_bytes())
        independent_ids.update(r["case_id"] for r in (data if isinstance(data, list) else [data]))
    assisted_raw = (PACKET / "reviews/assisted/round-001/review.json").read_bytes()
    assisted = json.loads(assisted_raw)
    identifiers = [
        *independent_ids,
        *(r["case_id"] for r in assisted),
        *(c["case_id"] for c in cases),
    ]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("同一案例不得重复计入累计复核")
    summary.update(
        independent_progress_sha256=sha(progress_raw),
        previous_assisted_review_sha256=sha(assisted_raw),
        total_reviewed_cases=len(identifiers),
        independently_reviewed_cases=len(independent_ids),
        total_assistant_reviewed_cases=len(assisted) + len(cases),
        cases_without_any_review=len(candidates) - len(identifiers),
        independent_gold_cases=progress["usable_rule_gold_cases"],
        cases_without_independent_gold=progress["pending_rule_gold_cases"],
    )
    return {
        name: json_bytes(data)
        for name, data in {
            "cases.json": cases,
            "coverage.json": coverage,
            "sources.json": supplement_records,
            "dataset-with-turnover.json": dataset,
            "summary.json": summary,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("周转核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("周转复核证据或计算发生变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
