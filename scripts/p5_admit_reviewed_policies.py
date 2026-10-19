"""将两条已独立复核的 R12 披露及五处段落金额接入离线后继输入。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import AnalysisPeriod, NarrativeSource
from app.diligence.inputs import DiligenceInputs, Disclosure, ReviewReceipt, TextNumber
from app.diligence.narrative import NarrativeAmount
from app.grounding.text import verify_text_numbers
from scripts import p5_export_policy_sources as sources
from scripts import p5_prepare_policy_numbers as readiness
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import frozen_files, sha

OUT = readiness.BASE / "r12-admission-v1"


def previous_folder(key):
    return readiness.BASE / (
        "period-policy-v1/amzn-2025" if key == "amzn-2025" else "r11-admission-v1/orcl-2024"
    )


def admit(case, original_source, round_number):
    key = case["source_id"]
    old = DiligenceInputs.model_validate_json((previous_folder(key) / "inputs.json").read_bytes())
    old_report = DiligenceAnalysis.model_validate_json(
        (previous_folder(key) / "report.json").read_bytes()
    )
    source = NarrativeSource.model_validate(original_source["source"])
    if (
        source.raw_sha256 != case["block_sha256"]
        or source.file_sha256 != case["file_sha256"]
        or str(source.doc_id) != case["doc_id"]
        or tuple(map(str, source.block_ids)) != (case["block_id"],)
        or source.source_anchor != case["source_anchor"]
        or original_source["case_id"] != case["case_id"]
        or original_source["transaction_read_only"] is not True
        or sha(original_source["chunk_text"].encode()) != original_source["chunk_sha256"]
        or original_source["chunk_text"][original_source["quote_start_in_chunk"] :][
            : len(source.raw_text)
        ]
        != source.raw_text
        or old.sha256 != case["current_inputs_sha256"]
    ):
        raise ValueError("R12 后继输入没有绑定已回读完整段落、真实 chunk 或当前前驱")
    record_path = readiness.PACKET / f"reviews/round-{round_number:03d}/review.json"
    record_sha = sha(record_path.read_bytes())
    if record_sha != case["review_record_sha256"]:
        raise ValueError("独立复核记录改变")
    period = AnalysisPeriod.model_validate(case["period"])
    payload = {
        "entity_id": old.target.snapshot.analysis.entity_id,
        "period": period,
        "rule_code": "R12",
        "source": source,
        "classification": "policy_changed",
        "material": True,
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=Disclosure.model_construct(**payload).proposition_sha256,
        actor=case["review_actor"],
        mode="human_verified",
        version=f"p5-r12-user-round{round_number:03d}-v1",
        reason=f"用户已确认完整原文一致、影响值得提醒；原始复核记录 {record_sha}",
    )
    disclosure = Disclosure(**payload, receipt=receipt)
    amounts, numbers = [], []
    target = old.target.snapshot.analysis
    for n in case["numbers"]:
        fact_id = None
        if n["candidate_kind"] == "financial":
            fact_id = uuid5(
                NAMESPACE_URL,
                f"fintrace:p5:r12-amount-v1:{case['case_id']}:{n['metric_role']}",
            )
            scale = n["scale"]
            basis = (
                "basic"
                if n["metric_role"] == "basic_eps_decrease"
                else ("diluted" if n["metric_role"] == "diluted_eps_decrease" else None)
            )
            unit = (
                "USD/share"
                if basis
                else ({1: "USD", 10**6: "million USD", 10**9: "billion USD"}[scale])
            )
            amounts.append(
                NarrativeAmount(
                    fact_id=fact_id,
                    entity_id=target.entity_id,
                    metric_code="r12_" + n["metric_role"],
                    scope=target.scope,
                    period=period,
                    value=n["raw_value"],
                    unit=unit,
                    scale=scale,
                    per_share_basis=basis,
                    source=source,
                    start=n["start"],
                    end=n["end"],
                    annotation_actor="codex",
                    annotation_version="p5-r12-exact-number-readiness-v1",
                )
            )
        numbers.append(
            TextNumber(
                source_sha256=source.raw_sha256,
                start=n["start"],
                end=n["end"],
                kind=n["candidate_kind"],
                fact_id=fact_id,
            )
        )
    data = old.model_dump(mode="json")
    data["narrative_amounts"] = [a.model_dump(mode="json") for a in amounts]
    data["text_numbers"].extend(n.model_dump(mode="json") for n in numbers)
    data["disclosures"].append(disclosure.model_dump(mode="json"))
    data["policy"]["qualification_hashes"].extend(
        [
            receipt.sha256,
            *(a.sha256 for a in amounts),
            *(n.sha256 for n in numbers),
        ]
    )
    data["policy"]["threshold_basis"] = (
        "保留前驱公式、期间及未配置业务阈值；准入已有用户复核的 R12 变更/重大性判断。"
        "段落金额由 Codex 按冻结原文定位和量级登记，与独立判断分别记录；不是新增 gold。"
    )
    added_bytes = (1 + len(amounts)) * len(source.raw_text.encode())
    data["resources"]["profile"] += "-r12-v1"
    data["resources"]["max_facts"] += len(amounts)
    data["resources"]["max_text_bytes"] += added_bytes
    data["resources"]["basis"].append(
        f"仅增加本次段落金额 {len(amounts)} 条及完整段落/金额来源 {added_bytes} UTF-8 字节。"
    )
    updated = DiligenceInputs.model_validate(data)
    if updated.target != old.target or updated.attribution or updated.retrieval_manifest_sha256:
        raise ValueError("R12 准入不得变更表格快照或开启在线出口")
    verify_text_numbers(source, updated)
    report = analyze_diligence(updated)
    verify_diligence(report, updated)
    rendered = render_diligence(report)
    before = {(r.code, r.period.sha256): r for r in old_report.rules}
    target_rule = ("R12", period.sha256)
    for rule in report.rules:
        prior = before[(rule.code, rule.period.sha256)]
        if (rule.code, rule.period.sha256) == target_rule:
            if str(prior.outcome) != "unassessed" or str(rule.outcome) != "triggered":
                raise ValueError("已复核 R12 未从未评估变为触发")
        elif (
            rule.outcome,
            rule.reason,
            rule.inputs,
            rule.measures,
            rule.qualification_hashes,
        ) != (
            prior.outcome,
            prior.reason,
            prior.inputs,
            prior.measures,
            prior.qualification_hashes,
        ):
            raise ValueError("R12 接线改变了无关规则结果")
    if rendered.unbound_occurrences:
        raise ValueError("R12 后继报告存在未绑定财务数字")
    files = {
        "inputs.json": updated.model_dump_json().encode(),
        "report.json": report.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "disclosure.json": json_bytes(disclosure.model_dump(mode="json")),
        "amounts.json": json_bytes([a.model_dump(mode="json") for a in amounts]),
    }
    for name, raw in files.items():
        write_new(OUT / key / name, raw)
    return {
        "source_id": key,
        "case_id": case["case_id"],
        "previous_input_sha256": old.sha256,
        "input_sha256": updated.sha256,
        "snapshot_sha256": updated.target.snapshot_sha256,
        "report_sha256": report.sha256,
        "review_record_sha256": record_sha,
        "admitted_receipt_sha256": receipt.sha256,
        "classified_numbers": len(numbers),
        "narrative_amounts_added": len(amounts),
        "added_text_bytes": added_bytes,
        "unbound_occurrences": rendered.unbound_occurrences,
        "outcomes": {
            o: sum(str(r.outcome) == o for r in report.rules)
            for o in ("clear", "triggered", "unassessed")
        },
        "files": {n: sha(raw) for n, raw in files.items()},
    }


def build():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("R12 离线接线禁止 TCP")):
        readiness_sha = frozen_files(readiness.OUT)
        source_sha = frozen_files(sources.OUT)
        payloads = readiness.build_payloads()
        for name, raw in payloads.items():
            if (readiness.OUT / name).read_bytes() != raw:
                raise ValueError("R12 原文准备材料改变")
        exported = {
            s["case_id"]: s for s in json.loads((sources.OUT / "sources.json").read_bytes())
        }
        results = [
            admit(c, exported[c["case_id"]], i)
            for i, c in enumerate(json.loads(payloads["cases.json"]), 1)
        ]
    summary = {
        "schema_version": "p5-r12-offline-admission-v1",
        "date_local": "2026-10-19",
        "readiness_manifest_sha256": readiness_sha,
        "source_readback_manifest_sha256": source_sha,
        "sources": results,
        "admitted_disclosures": len(results),
        "narrative_amounts_added": sum(r["narrative_amounts_added"] for r in results),
        "classified_numbers": sum(r["classified_numbers"] for r in results),
        "unbound_occurrences": 0,
        "model_send_attempts": 0,
        "independent_gold_added": 0,
        "business_thresholds_calibrated": False,
    }
    write_new(OUT / "manifest.json", json_bytes(summary))
    return {k: v for k, v in summary.items() if k != "sources"}


def verify_saved():
    summary = json.loads((OUT / "manifest.json").read_bytes())
    with patch.object(socket.socket, "connect", side_effect=AssertionError("R12 回读禁止 TCP")):
        for result in summary["sources"]:
            folder = OUT / result["source_id"]
            for name, digest in result["files"].items():
                if sha((folder / name).read_bytes()) != digest:
                    raise ValueError("R12 后继输入、金额或报告改变")
            inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
            if inputs.sha256 != result["input_sha256"] or report.sha256 != result["report_sha256"]:
                raise ValueError("R12 后继身份改变")
            verify_diligence(report, inputs)
            if render_diligence(report).markdown.encode() != (folder / "report.md").read_bytes():
                raise ValueError("R12 Markdown 不能逐字重放")
    return {
        "verified_disclosures": len(summary["sources"]),
        "narrative_amounts": summary["narrative_amounts_added"],
        "unbound_occurrences": 0,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_saved() if args.verify_only else build(), ensure_ascii=True))
