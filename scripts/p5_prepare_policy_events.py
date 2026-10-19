"""整理已消费原件中的真实估计变更和未来生效对照，不预填独立规则 gold。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs
from app.ingest.layout import html_blocks
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r12-policy-events-v1"
PARENT = PACKET / "batches/r08-retailer-incidents-v1"
COVERAGE = ROOT / "docs/review/2026-10-18-p5-development-expansion/r12-coverage-v1"
SELECTION = (
    {
        "source_id": "msft-2023",
        "start": "2022-07-01",
        "end": "2023-06-30",
        "effective": "2022-07-01",
        "orders": (922,),
        "skip": (),
        "time_literal": "effective beginning fiscal year 2023",
        "completed_literal": "the effect of this change in estimate for fiscal year 2023 was",
        "change": "服务器及网络设备使用年限从四年延长至六年，2023 财年起生效。",
        "effects": (
            (
                "operating_income_increase",
                r"operating income of \$\s+(?P<value>3\.7) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "net_income_increase",
                r"net income of \$\s+(?P<value>3\.0) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "basic_and_diluted_eps_increase",
                r"or \$\s+(?P<value>0\.40) per both basic and diluted share",
                "USD/share",
                1,
                "both",
            ),
        ),
        "runtime_gaps": (
            "未将该较早年报加入运行目标文档范围",
            "单一数字同时表示基本及稀释每股影响，现行段落金额契约未覆盖该口径",
        ),
    },
    {
        "source_id": "amzn-2022",
        "start": "2022-01-01",
        "end": "2022-12-31",
        "effective": "2022-01-01",
        "orders": (530,),
        "skip": (),
        "time_literal": "effective January 1, 2022 we changed our estimate",
        "completed_literal": "The effect of this change in estimate for the year ended December 31, 2022",  # noqa: E501
        "change": "服务器四年延长至五年，网络设备五年延长至六年，2022-01-01 起生效。",
        "effects": (
            (
                "depreciation_expense_decrease",
                r"amortization expense of \$\s+(?P<value>3\.6) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "net_loss_benefit",
                r"benefit to net loss of \$\s+(?P<value>2\.8) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "basic_eps_benefit",
                r"or \$\s+(?P<value>0\.28) per basic share",
                "USD/share",
                1,
                "basic",
            ),
            (
                "diluted_eps_benefit",
                r"and \$\s+(?P<value>0\.28) per diluted share",
                "USD/share",
                1,
                "diluted",
            ),
        ),
        "runtime_gaps": ("该 2022 年报及期间未纳入当前运行目标范围",),
    },
    {
        "source_id": "amzn-2024",
        "start": "2024-01-01",
        "end": "2024-12-31",
        "effective": "2024-01-01",
        "orders": (545, 548),
        "skip": (546, 547),
        "time_literal": "effective January 1, 2024",
        "completed_literal": "The effect of this change for the year ended December 31, 2024",
        "change": "服务器使用年限从五年延长至六年，2024-01-01 起生效；实际影响跨页披露。",
        "effects": (
            (
                "depreciation_expense_decrease",
                r"amortization expense of \$\s+(?P<value>3\.2) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "net_income_benefit",
                r"benefit to net income of \$\s+(?P<value>2\.5) billion",
                "USD",
                10**9,
                None,
            ),
            (
                "basic_eps_benefit",
                r"or \$\s+(?P<value>0\.23) per basic share",
                "USD/share",
                1,
                "basic",
            ),
            (
                "diluted_eps_benefit",
                r"and \$\s+(?P<value>0\.23) per diluted share",
                "USD/share",
                1,
                "diluted",
            ),
        ),
        "runtime_gaps": (
            "较早年报未纳入当前目标文档范围",
            "完整披露跨两个正文块，须绑定真实多块及 chunk 后另建运行后继",
        ),
    },
)
CONTROLS = (
    (
        "adbe-2024",
        902,
        2024,
        2025,
        "fiscal_year",
        None,
        None,
        (
            "effective for our annual periods beginning in fiscal 2025",
            "currently evaluating",
        ),
    ),
    (
        "adbe-2024",
        903,
        2024,
        2026,
        "fiscal_year",
        None,
        None,
        ("beginning with our fiscal year 2026", "currently evaluating"),
    ),
    (
        "adbe-2024",
        904,
        2024,
        2028,
        "fiscal_year",
        None,
        None,
        ("annual periods beginning in fiscal 2028", "currently evaluating"),
    ),
    (
        "amzn-2023",
        548,
        2023,
        2024,
        "calendar_year",
        "For example, in Q4 2023",
        "We had previously",
        ("in January 2024", "anticipated impact to our 2024 operating income"),
    ),
    (
        "amzn-2024",
        543,
        2024,
        2025,
        "calendar_year",
        None,
        None,
        ("effective January 1, 2025", "estimate an increase in 2025"),
    ),
    (
        "amzn-2024",
        544,
        2024,
        2025,
        "calendar_year",
        None,
        "In 2024, we also determined",
        ("effective January 1, 2025", "anticipate a decrease in 2025"),
    ),
)


def fragment(blocks, order):
    b = blocks[order]
    return {
        "block_ordinal": order,
        "text": b.text,
        "text_sha256": sha(b.text.encode()),
        "source_anchor": b.source_anchor,
    }


def assembled_event(blocks, selection):
    orders, skipped = selection["orders"], selection["skip"]
    if tuple(sorted(set(orders))) != orders or not orders:
        raise ValueError("事件正文块顺序无效")
    if set(range(orders[0], orders[-1] + 1)) != set(orders) | set(skipped):
        raise ValueError("跨页正文缺失，禁止无记录跳过段落")
    omitted = [fragment(blocks, i) for i in skipped]
    for b in omitted:
        if not (re.fullmatch(r"\d{1,3}", b["text"]) or b["text"] == "Table of Contents"):
            raise ValueError("跨页仅可显式排除页码和目录标题，不能删掉财务正文")
    fragments = [fragment(blocks, i) for i in orders]
    text = " ".join(b["text"] for b in fragments)
    if selection["time_literal"] not in text or selection["completed_literal"] not in text:
        raise ValueError("缺少该期间已生效及已实现影响的完整披露")
    if (
        not date.fromisoformat(selection["start"])
        <= date.fromisoformat(selection["effective"])
        <= date.fromisoformat(selection["end"])
    ):
        raise ValueError("生效日期不在案例期间内")
    # 生效断言与期间绑定；财政年度与日历年度分别按已选原文处理。
    if selection["source_id"] == "msft-2023":
        if (selection["start"], selection["end"], selection["effective"]) != (
            "2022-07-01",
            "2023-06-30",
            "2022-07-01",
        ):
            raise ValueError("Microsoft 2023 财年不能改作 2022 或 2024 日历年")
    elif selection["time_literal"] != "effective January 1, " + selection["effective"][:4] + (
        " we changed our estimate" if selection["source_id"] == "amzn-2022" else ""
    ):
        raise ValueError("Amazon 原文生效年与案例期间不一致")
    return text, fragments, omitted


def actual_case(spec, blocks, selection, display_id):
    text, fragments, omitted = assembled_event(blocks, selection)
    effects = []
    for role, pattern, unit, scale, basis in selection["effects"]:
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            raise ValueError("实际财务影响未与唯一完整原文对应")
        match = matches[0]
        effects.append(
            {
                "role": role,
                "start": match.start("value"),
                "end": match.end("value"),
                "raw_value": match["value"],
                "unit": unit,
                "scale": scale,
                "absolute_value": str(Decimal(match["value"]) * scale),
                "per_share_basis": basis,
                "measurement": "realized_current_period",
            }
        )
    return {
        "display_id": display_id,
        "case_id": f"supplement:{spec['source_id']}:R12:{selection['end']}",
        "source_id": spec["source_id"],
        "source_url": spec["source_url"],
        "source_sha256": spec["source_sha256"],
        "rule_code": "R12",
        "period": {
            "kind": "duration",
            "start": selection["start"],
            "end": selection["end"],
        },
        "effective_date": selection["effective"],
        "change": selection["change"],
        "source_fragments": fragments,
        "explicitly_omitted_metadata": omitted,
        "assembled_text": text,
        "assembled_text_sha256": sha(text.encode()),
        "effects": effects,
        "assistant_material_change_candidate": True,
        "candidate_basis": "已发生估计变更并披露当期数十亿美元损益影响，值得作为重大性复核候选；不据此创建独立标签。",  # noqa: E501
        "review_actor": "codex",
        "authorized_by": "user",
        "independent_review": False,
        "rule_gold_label": None,
        "is_gold": False,
        "included_in_original_192_cases": False,
        "runtime_input_admitted": False,
        "runtime_gaps": list(selection["runtime_gaps"]),
    }


def caution(spec, blocks, config, display_id):
    key, order, report_year, effective_year, kind, begin, end, required = config
    block = fragment(blocks, order)
    text = block["text"]
    start = text.index(begin) if begin else 0
    stop = text.index(end, start) if end else len(text)
    scope = text[start:stop]
    if effective_year <= report_year or any(word not in scope for word in required):
        raise ValueError("未来生效对照缺少完整时态/期间依据")
    return {
        "display_id": display_id,
        "source_id": key,
        "source_sha256": spec["source_sha256"],
        "source_url": spec["source_url"],
        "source_fragment": block,
        "scope_start": start,
        "scope_end": stop,
        "scoped_text": scope,
        "reporting_year": report_year,
        "effective_reference": {"kind": kind, "year": effective_year},
        "current_adoption_supported_by_this_scope": False,
        "whole_period_rule_label": None,
        "rule_gold_label": None,
        "is_gold": False,
        "basis": "该范围描述未来生效/预期影响，不能单凭该范围判作报告当期已实施；也不据此判整份报告无其他重大变更。",  # noqa: E501
    }


def label_readiness():
    """只计原独立复核标签；新增候选、未来对照及助手意见均不进入分母。"""
    candidates = {
        c["case_id"]: c
        for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
    }
    progress_path = PACKET / "reviews/round-012/progress.json"
    progress = json.loads(progress_path.read_bytes())
    counts = {r["rule_code"]: {"positive": 0, "negative": 0} for r in progress["rules"]}
    seen = set()
    for name in progress["included_rounds"]:
        folder = PACKET / "reviews" / name
        review_raw = (folder / "review.json").read_bytes()
        values = json.loads((folder / "development-gold.json").read_bytes())
        for value in values if isinstance(values, list) else [values]:
            gold = RuleGold.model_validate(value)
            original = candidates[gold.case_id]
            if (
                gold.case_id in seen
                or gold.kind != "real_financial"
                or gold.review_actor != "user"
                or gold.review_receipt_sha256 != sha(review_raw)
                or gold.source_sha256 != original["source_sha256"]
                or str(gold.doc_id) != original["doc_id"]
                or gold.rule_code != original["rule_code"]
            ):
                raise ValueError("独立标签来源、复核身份或去重核验失败")
            seen.add(gold.case_id)
            counts[gold.rule_code]["positive" if gold.triggered else "negative"] += 1
    rows = []
    for r in progress["rules"]:
        count = counts[r["rule_code"]]
        if (count["positive"], count["negative"]) != (
            r["reviewed_positive_gold"],
            r["reviewed_negative_gold"],
        ):
            raise ValueError("独立标签逐条重算与既有进度不一致")
        pos = max(0, r["required_positive_gold"] - count["positive"])
        neg = max(0, r["required_negative_gold"] - count["negative"])
        rows.append(
            {
                "rule_code": r["rule_code"],
                **count,
                "positive_quota_gap": pos,
                "negative_quota_gap": neg,
                "label_quota_ready": not (pos or neg),
            }
        )
    fields = (
        "divergence_threshold",
        "receivable_days_increase",
        "inventory_days_increase",
        "goodwill_equity_threshold",
        "peer_iqr_multiplier",
    )
    coverage = json.loads((COVERAGE / "coverage.json").read_bytes())
    policies = []
    for r in coverage["sources"]:
        if not r["target_development_report"]:
            continue
        inputs = DiligenceInputs.model_validate_json((ROOT / r["inputs_path"]).read_bytes())
        if inputs.sha256 != r["inputs_sha256"]:
            raise ValueError("当前运行政策输入身份变化")
        policies.append(
            {
                "source_id": r["source_id"],
                "input_sha256": inputs.sha256,
                "thresholds": {f: getattr(inputs.policy, f) for f in fields},
            }
        )
    return {
        "independent_gold_cases": len(seen),
        "rules": rows,
        "rules_meeting_label_quota": sum(r["label_quota_ready"] for r in rows),
        "positive_quota_gap": sum(r["positive_quota_gap"] for r in rows),
        "negative_quota_gap": sum(r["negative_quota_gap"] for r in rows),
        "current_target_policies": policies,
        "new_candidates_counted_as_gold": 0,
        "future_scopes_counted_as_negative_gold": 0,
        "independent_progress_sha256": sha(progress_path.read_bytes()),
        "label_counts_are_necessary_not_sufficient": True,
        "threshold_selected": False,
    }


def build_payloads():
    parent_sha = frozen_files(PARENT)
    coverage_sha = frozen_files(COVERAGE)
    dataset_raw = (PARENT / "dataset-with-retailers.json").read_bytes()
    dataset = json.loads(dataset_raw)
    consumed = {d["file_sha256"] for d in dataset["documents"]}
    public, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    registered = {}
    for batch in ("r07-r08-turnover-v1", "r07-r08-history-v1"):
        folder = PACKET / "batches" / batch
        frozen_files(folder)
        registered.update(
            {s["source_id"]: s for s in json.loads((folder / "sources.json").read_bytes())}
        )
    needed = {s["source_id"] for s in SELECTION} | {c[0] for c in CONTROLS}
    wanted = {}
    by_public = {s.document.document_id: s for s in public}
    for key in needed:
        if key in registered:
            spec = registered[key]
        else:
            source = by_public[key]
            spec = {
                "source_id": key,
                "entity_key": source.document.entity_key,
                "source_url": source.document.source_url,
                "source_sha256": source.document.source_sha256,
                "local_path": source.path.relative_to(ROOT).as_posix(),
                "family": source.document.family_id,
            }
        if spec["entity_key"] in protected or spec["source_sha256"] not in consumed:
            raise ValueError("只接受已消费的公开原件，不读取保护留出或新增未登记来源")
        wanted[key] = spec
    parsed = {}
    for key, spec in wanted.items():
        raw = (
            verified_bytes(by_public[key])
            if key in by_public
            else (ROOT / spec["local_path"]).read_bytes()
        )
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("年报原件与冻结登记不符")
        parsed[key] = html_blocks(raw.decode("utf-8"))
    cases = [
        actual_case(wanted[s["source_id"]], parsed[s["source_id"]], s, f"N{i}")
        for i, s in enumerate(SELECTION, 1)
    ]
    controls = [caution(wanted[c[0]], parsed[c[0]], c, f"T{i}") for i, c in enumerate(CONTROLS, 1)]
    original_cases = list(map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines()))
    dependencies = []
    for case in cases:
        entity_key = wanted[case["source_id"]]["entity_key"]
        linked = [
            c["case_id"]
            for c in original_cases
            if c["rule_code"] == "R12"
            and c["period"] == case["period"]
            and by_public[c["source_id"]].document.entity_key == entity_key
        ]
        dependencies.append(
            {
                "case_id": case["case_id"],
                "event_dependency_key": f"entity:{entity_key}:R12:{case['period']['start']}:{case['period']['end']}",  # noqa: E501
                "linked_original_case_ids": linked,
                "additional_independent_label_if_original_event_is_reviewed": False,
                "reason": "同一主体/规则/期间的补充年报证据不能与原池事件重复计数。",
            }
        )
    parent = json.loads((PARENT / "summary.json").read_bytes())
    summary = {
        "date_local": "2026-10-19",
        "new_realized_change_candidates": len(cases),
        "actual_financial_effect_occurrences": sum(len(c["effects"]) for c in cases),
        "future_scope_controls": len(controls),
        "full_period_negative_gold_added": 0,
        "new_sources": 0,
        "reused_source_files": len(wanted),
        "consumed_local_files": len(dataset["documents"]),
        "consumed_local_report_families": len({d["family"] for d in dataset["documents"]}),
        "supplemental_candidate_cases": parent["supplemental_candidate_cases"] + len(cases),
        "supplemental_r08_candidates": parent["supplemental_candidate_cases"],
        "supplemental_r12_candidates": len(cases),
        "independent_gold_cases": parent["independent_gold_cases"],
        "independent_gold_added": 0,
        "original_packet_reviewed_cases": parent["original_packet_reviewed_cases"],
        "original_packet_unreviewed_cases": parent["original_packet_unreviewed_cases"],
        "parent_batch_manifest_sha256": parent_sha,
        "current_coverage_manifest_sha256": coverage_sha,
        "consumed_dataset_sha256": sha(dataset_raw),
        "thresholds_calibrated": False,
        "runtime_reports_changed": False,
        "model_send_attempts": 0,
    }
    return {
        name: json_bytes(value)
        for name, value in {
            "sources.json": [wanted[k] for k in sorted(wanted)],
            "cases.json": cases,
            "future-scope-controls.json": controls,
            "summary.json": summary,
            "threshold-readiness.json": label_readiness(),
            "event-dependencies.json": dependencies,
        }.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("政策事件核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("政策事件原文、期间或汇总变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")
