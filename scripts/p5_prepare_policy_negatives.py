"""R12 负例复核准备：完整政策范围、反证及未决时点，不把搜索空结果当 gold。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.ingest.layout import html_blocks
from scripts import p5_prepare_policy_events as events
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r12-negative-scope-v1"
CHANGE = re.compile(
    r"change in (?:accounting|estimate)|changed.{0,80}(?:accounting|estimate|useful)|"
    r"revised.{0,50}estimate|(?:increased|extended|decreased|reduced).{0,80}useful li|"
    r"useful li.{0,80}(?:increased|extended|decreased|reduced)|cumulative.effect|"
    r"modified retrospective|reclassif|recast",
    re.IGNORECASE,
)
PROFILES = (
    {
        "source_id": "adbe-2022",
        "start": "2021-12-04",
        "end": "2022-12-02",
        "sections": (("critical_policies", 512, 535), ("note_1", 797, 896)),
        "anchor": 895,
        "required": "during fiscal 2022 that are of significance or potential significance",
        "disposition": "negative_proposal",
        "extra": (878,),
        "reason": "准则说明明确无重要或潜在重要新指引；广告费用重分类说明无损益影响。按已整理范围提出负例草案，仍需独立复核其他附注。",  # noqa: E501
    },
    {
        "source_id": "kss-2021",
        "start": "2021-01-31",
        "end": "2022-01-29",
        "sections": (("critical_policies", 462, 497), ("note_1", 555, 651)),
        "anchor": 650,
        "required": "There was no material impact on our financial statements due to adoption",
        "disposition": "negative_proposal",
        "extra": (495, 496),
        "reason": "当期采用所得税简化准则，原文明确无重大影响；Sephora 新业务安排的会计处理另列，不自动当作会计政策改变。负例仍为待复核草案。",  # noqa: E501
    },
    {
        "source_id": "adbe-2023",
        "start": "2022-12-03",
        "end": "2023-12-01",
        "sections": (("critical_policies", 524, 538), ("note_1", 798, 894)),
        "anchor": 893,
        "required": "during fiscal 2023 that are of significance or potential significance",
        "disposition": "withheld",
        "extra": (844, 892),
        "reason": "准则概述不能覆盖所有估计；固定资产寿命描述相较 FY2022 改变，实际变更或披露方式调整及重大性尚未核实。",  # noqa: E501
    },
    {
        "source_id": "adbe-2024",
        "start": "2023-12-02",
        "end": "2024-11-29",
        "sections": (("critical_policies", 535, 549), ("note_1", 810, 906)),
        "anchor": 905,
        "required": "during fiscal 2024 that are of significance or potential significance",
        "disposition": "withheld",
        "extra": (858, 902, 903, 904),
        "reason": "无其他重要准则的范围受前文三项未来准则限定，仍在评估的影响不能自动当作不重大；未来重大披露如何归入 R12 尚待明确。",  # noqa: E501
    },
    {
        "source_id": "msft-2022",
        "start": "2021-07-01",
        "end": "2022-06-30",
        "sections": (("critical_and_estimate_change", 734, 766), ("note_1", 826, 938)),
        "anchor": 937,
        "required": "Adoption of the standard did not have a material impact",
        "disposition": "withheld",
        "extra": (764, 834),
        "reason": "当期税务准则采用虽无重大影响，年报同时披露 FY2023 生效、预计影响运营利润 37 亿美元的估计变更；不能据当期税务采用一句话判整份年报负例。",  # noqa: E501
    },
    {
        "source_id": "orcl-2023",
        "start": "2022-06-01",
        "end": "2023-05-31",
        "sections": (("critical_overview_only", 653, 666), ("note_1", 1053, 1203)),
        "anchor": 665,
        "required": "There were no significant changes to our critical accounting policies and estimates",  # noqa: E501
        "disposition": "rejected_negative",
        "extra": (1066,),
        "reason": "概述的关键政策范围不能覆盖全部实际估计变更；完整附注披露当期服务器寿命变更减少费用 4.34 亿美元，与已独立复核正例原文一致，否决负例草案。",  # noqa: E501
    },
)


def section(blocks, kind, start, end):
    if not 0 <= start < end < len(blocks):
        raise ValueError("政策复核范围越界")
    first, following = blocks[start].text, blocks[end].text
    if kind == "note_1" and (
        not re.match(r"^(?:NOTE\s+1\b|1\.)", first, re.IGNORECASE)
        or not re.match(r"^(?:NOTE\s+2\b|2\.)", following, re.IGNORECASE)
    ):
        raise ValueError("Note 1 必须从本章标题连续保留到 Note 2 边界")
    if kind.startswith("critical") and not re.search("critical accounting", first, re.IGNORECASE):
        raise ValueError("关键政策范围必须从真实标题开始")
    if (
        kind != "critical_overview_only"
        and kind.startswith("critical")
        and not re.match(
            r"^(?:RESULTS OF OPERATIONS|ACQUISITIONS|Item 7A\.|PART II)",
            following,
            re.IGNORECASE,
        )
    ):
        raise ValueError("关键政策范围缺少真实下一节边界")
    rows = [events.fragment(blocks, i) for i in range(start, end)]
    return {
        "kind": kind,
        "start": start,
        "end_exclusive": end,
        "blocks": rows,
        "blocks_sha256": sha(json_bytes(rows)),
        "following_block": events.fragment(blocks, end),
    }


def proposed_label(disposition, current_material=False, unresolved=False):
    if disposition == "negative_proposal":
        if current_material or unresolved:
            raise ValueError("有当前重大变更或未解决范围时，禁止提出负例")
        return False
    if disposition not in {"withheld", "rejected_negative"}:
        raise ValueError("未登记的复核状态")
    return None


def build_payloads():
    parent_sha = frozen_files(events.OUT)
    public, plan = inventory()
    public = {s.document.document_id: s for s in public}
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    registered = {}
    for folder in (
        "r07-r08-turnover-v1",
        "r07-r08-history-v1",
        "r08-retailer-incidents-v1",
    ):
        directory = PACKET / "batches" / folder
        frozen_files(directory)
        registered.update(
            {s["source_id"]: s for s in json.loads((directory / "sources.json").read_bytes())}
        )
    consumed = json.loads((events.PARENT / "dataset-with-retailers.json").read_bytes())
    hashes = {d["file_sha256"] for d in consumed["documents"]}
    specs = {}
    for p in PROFILES:
        key = p["source_id"]
        if key in registered:
            spec = registered[key]
        else:
            s = public[key]
            spec = {
                "source_id": key,
                "entity_key": s.document.entity_key,
                "source_sha256": s.document.source_sha256,
                "source_url": s.document.source_url,
                "local_path": s.path.relative_to(ROOT).as_posix(),
                "family": s.document.family_id,
            }
        if spec["entity_key"] in protected or spec["source_sha256"] not in hashes:
            raise ValueError("只接受已经消费的公开材料，不读取保护留出")
        specs[key] = spec
    parsed = {}
    for key, s in specs.items():
        raw = (
            verified_bytes(public[key]) if key in public else (ROOT / s["local_path"]).read_bytes()
        )
        if sha(raw) != s["source_sha256"]:
            raise ValueError("政策范围原件摘要变化")
        parsed[key] = html_blocks(raw.decode("utf-8"))
    original = list(map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines()))
    review_path = PACKET / "reviews/round-002/review.json"
    reviewed = json.loads(review_path.read_bytes())
    if sha(parsed["orcl-2023"][1066].text.encode()) != reviewed["reviewed_narrative_sha256"]:
        raise ValueError("Oracle 反证不再与既有独立正例原文一致")
    if parsed["adbe-2023"][844].text == parsed["adbe-2022"][848].text:
        raise ValueError("Adobe 寿命描述差异已变化，需重新复核而非沿用暂缓结论")
    results = []
    for i, p in enumerate(PROFILES, 1):
        key = p["source_id"]
        blocks = parsed[key]
        spec = specs[key]
        if p["required"] not in blocks[p["anchor"]].text:
            raise ValueError("明确非重大/概述断言与冻结段落不符")
        sections = [section(blocks, *s) for s in p["sections"]]
        if not any(s["kind"] == "note_1" for s in sections):
            raise ValueError("缺少完整 Note 1，不能仅靠概述提出负例")
        linked = [
            c["case_id"]
            for c in original
            if c["rule_code"] == "R12"
            and c["period"] == {"kind": "duration", "start": p["start"], "end": p["end"]}
            and public[c["source_id"]].document.entity_key == spec["entity_key"]
        ]
        same = [
            c["case_id"]
            for c in original
            if c["case_id"] in linked and c["source_sha256"] == spec["source_sha256"]
        ]
        label = proposed_label(
            p["disposition"],
            current_material=key == "orcl-2023",
            unresolved=key in {"adbe-2023", "adbe-2024", "msft-2022"},
        )
        results.append(
            {
                "display_id": f"O{i}",
                "source_id": key,
                "case_id": same[0] if same else f"supplement:{key}:R12:{p['end']}",
                "source_url": spec["source_url"],
                "source_sha256": spec["source_sha256"],
                "period": {"kind": "duration", "start": p["start"], "end": p["end"]},
                "disposition": p["disposition"],
                "proposed_rule_label": label,
                "reason": p["reason"],
                "sections": sections,
                "anchor": events.fragment(blocks, p["anchor"]),
                "additional_evidence": [events.fragment(blocks, n) for n in p["extra"]],
                "document_signal_scan": {
                    "scanned_blocks": len(blocks),
                    "pattern": CHANGE.pattern,
                    "all_block_text_sha256": sha(json_bytes([b.text for b in blocks])),
                    "hits": [
                        events.fragment(blocks, n)
                        for n, b in enumerate(blocks)
                        if CHANGE.search(b.text)
                    ],
                    "exhaustive_semantic_review": False,
                },
                "event_dependency_key": f"entity:{spec['entity_key']}:R12:{p['start']}:{p['end']}",
                "linked_original_case_ids": linked,
                "included_in_original_192_cases": bool(same),
                "preparation_actor": "codex",
                "review_actor": None,
                "review_status": "pending_independent_review",
                "review_scope": "完整已列政策范围＋全正文变更词扫描；不等于独立通读所有附注或核实所有表格",  # noqa: E501
                "rule_gold_label": None,
                "is_gold": False,
                "runtime_input_admitted": False,
            }
        )
    # 核心复核事项另外保存，不让概述、未来变更和口径差异被隐含省略。
    caveats = {
        "oracle_positive_counterexample": {
            "overview": events.fragment(parsed["orcl-2023"], 665),
            "actual_change": events.fragment(parsed["orcl-2023"], 1066),
            "independent_review_case_id": reviewed["case_id"],
            "review_record_sha256": sha(review_path.read_bytes()),
            "current_period_negative_allowed": False,
        },
        "adobe_useful_life_wording": {
            "prior": events.fragment(parsed["adbe-2022"], 848),
            "current": events.fragment(parsed["adbe-2023"], 844),
            "following": events.fragment(parsed["adbe-2024"], 858),
            "actual_change_and_materiality_established": False,
        },
        "future_material_change_scope": {
            "source_id": "msft-2022",
            "evidence": events.fragment(parsed["msft-2022"], 764),
            "reporting_period_end": "2022-06-30",
            "effective_period_start": "2022-07-01",
            "related_event_dependency_key": "entity:789019:R12:2022-07-01:2023-06-30",
            "policy_decision": "pending",
            "whole_period_negative_allowed": False,
        },
    }
    parent = json.loads((events.OUT / "summary.json").read_bytes())
    negative = [r for r in results if r["disposition"] == "negative_proposal"]
    summary = {
        "date_local": "2026-10-19",
        "source_review_profiles": len(results),
        "negative_proposals": len(negative),
        "withheld": sum(r["disposition"] == "withheld" for r in results),
        "rejected_negative": sum(r["disposition"] == "rejected_negative" for r in results),
        "new_supplemental_negative_proposals": sum(
            not r["included_in_original_192_cases"] for r in negative
        ),
        "supplemental_candidate_cases": parent["supplemental_candidate_cases"] + len(negative),
        "source_blocks_in_review_sections": sum(
            len(s["blocks"]) for r in results for s in r["sections"]
        ),
        "document_blocks_scanned": sum(
            r["document_signal_scan"]["scanned_blocks"] for r in results
        ),
        "new_sources": 0,
        "consumed_local_files": parent["consumed_local_files"],
        "consumed_local_report_families": parent["consumed_local_report_families"],
        "independent_gold_cases": parent["independent_gold_cases"],
        "independent_gold_added": 0,
        "original_packet_reviewed_cases": parent["original_packet_reviewed_cases"],
        "original_packet_unreviewed_cases": parent["original_packet_unreviewed_cases"],
        "parent_manifest_sha256": parent_sha,
        "business_time_scope_decision": "pending",
        "runtime_reports_changed": False,
        "thresholds_calibrated": False,
        "model_send_attempts": 0,
    }
    return {
        name: json_bytes(value)
        for name, value in {
            "sources.json": [specs[k] for k in sorted(specs)],
            "cases.json": results,
            "caveats.json": caveats,
            "summary.json": summary,
        }.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("负例准备禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("负例范围、反证或汇总改变")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")
