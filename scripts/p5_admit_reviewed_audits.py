"""将用户已复核的 E 批披露接入独立离线后继输入，不修改旧报告。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import sys
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import AnalysisPeriod, NarrativeSource
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs, Disclosure, ReviewReceipt, TextNumber
from app.grounding.text import NUMBER, verify_text_numbers
from scripts.p5_development_data import json_bytes, write_new

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
OUT = BASE / "r11-admission-v1"
MONTHS = {
    name: index
    for index, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        1,
    )
}
CALENDAR_DATE = re.compile(
    r"\b(?P<month>" + "|".join(MONTHS) + r")\s+(?P<day>\d{1,2}),\s+"
    r"(?P<year>(?:19|20)\d{2})(?:\s+and\s+(?P<other>(?:19|20)\d{2}))?"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def date_numbers(source: NarrativeSource) -> tuple[TextNumber, ...]:
    """只接受明确英文日历日期；任何额外数字（含金额）均拒绝。"""
    spans = set()
    for match in CALENDAR_DATE.finditer(source.raw_text):
        month, day = MONTHS[match["month"]], int(match["day"])
        for group in ("year", "other"):
            if match[group] is not None:
                date(int(match[group]), month, day)
                spans.add(match.span(group))
        spans.add(match.span("day"))
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(source.raw_text)}
    if actual != spans:
        raise ValueError("意见原文有非明确日历日期的数字，禁止自动按日期放行")
    return tuple(
        TextNumber(source_sha256=source.raw_sha256, start=a, end=b, kind="date")
        for a, b in sorted(spans)
    )


def baseline_folder(key):
    if key == "aapl-2025":
        return ROOT / "docs/review/2026-10-18-p5-completion/accepted/offline"
    return BASE / "offline" / ("wmt-2025-net-sales" if key == "wmt-2025" else key)


def reviewed_sources():
    batch = PACKET / "batches/r11-audit-v1"
    manifest = json.loads((batch / "manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if sha((batch / name).read_bytes()) != digest:
            raise ValueError("已复核展示材料变化")
    folder = PACKET / "reviews/round-005"
    raw = (folder / "review.json").read_bytes()
    records = {r["case_id"]: r for r in json.loads(raw)}
    golds = [
        RuleGold.model_validate(g)
        for g in json.loads((folder / "development-gold.json").read_bytes())
    ]
    for gold in golds:
        r = records[gold.case_id]
        if (
            gold.review_receipt_sha256 != sha(raw)
            or gold.triggered
            or r["audit_classification"] != "unmodified"
            or r["going_concern_alert"] is not False
            or r["audit_batch_manifest_sha256"] != sha((batch / "manifest.json").read_bytes())
        ):
            raise ValueError("没有针对该意见的已复核负例")
    cases = json.loads((batch / "cases.json").read_bytes())
    if len(cases) != 5 or {c["case_id"] for c in cases} != {g.case_id for g in golds}:
        raise ValueError("披露准入与用户确认的五个案例不一致")
    return cases, records, sha(raw)


def admit(case, record, review_sha):
    folder = baseline_folder(case["source_id"])
    old = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
    old_report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
    source = NarrativeSource.model_validate(case["narrative_source"])
    if (
        source.raw_sha256 != record["reviewed_opinion_quote_sha256"]
        or case["context_sha256"] != record["reviewed_context_sha256"]
        or source.file_sha256 != record["source_sha256"]
        or source.raw_text not in case["quote_chunk"]["text"]
    ):
        raise ValueError("披露原文与用户复核记录不一致")
    payload = {
        "entity_id": old.target.snapshot.analysis.entity_id,
        "period": AnalysisPeriod.model_validate(case["period"]),
        "rule_code": "R11",
        "source": source,
        "classification": "unmodified",
        "material": None,
    }
    # 中间对象仅用来计算不含回执的命题摘要，随后构造正式对象完整校验。
    proposition = Disclosure.model_construct(**payload).proposition_sha256
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=proposition,
        actor=record["review_actor"],
        version="p5-r11-user-round005-v1",
        mode="human_verified",
        reason=f"用户对新增 E 批整体答复复核通过；原记录摘要 {review_sha}",
    )
    disclosure = Disclosure(**payload, receipt=receipt)
    numbers = date_numbers(source)
    data = old.model_dump(mode="json")
    data["disclosures"].append(disclosure.model_dump(mode="json"))
    data["text_numbers"].extend(n.model_dump(mode="json") for n in numbers)
    data["policy"]["qualification_hashes"].extend([receipt.sha256, *(n.sha256 for n in numbers)])
    data["policy"]["threshold_basis"] = (
        "保留原有公式容差及未配置业务阈值；仅准入用户复核的本期间 R11 意见，"
        "日期按严格日历语法核验。R12 金额绑定及其他业务资格仍待完成。"
    )
    added_text_bytes = len(source.raw_text.encode())
    data["resources"]["profile"] += "-reviewed-r11-v1"
    data["resources"]["max_text_bytes"] += added_text_bytes
    data["resources"]["basis"].append(
        f"原冻结文本限额加本次已复核意见的实际 UTF-8 长度 {added_text_bytes} 字节；其他上界不变。"
    )
    updated = DiligenceInputs.model_validate(data)
    if (
        updated.target != old.target
        or updated.attribution is not None
        or updated.retrieval_manifest_sha256 is not None
    ):
        raise ValueError("本步骤只准入披露，不变更快照或接通在线出口")
    verify_text_numbers(source, updated)
    report = analyze_diligence(updated)
    verify_diligence(report, updated)
    rendered = render_diligence(report)
    before = {(r.code, r.period.sha256): r for r in old_report.rules}
    target = ("R11", disclosure.period.sha256)
    for result in report.rules:
        previous = before[(result.code, result.period.sha256)]
        if (result.code, result.period.sha256) == target:
            if str(previous.outcome) != "unassessed" or str(result.outcome) != "clear":
                raise ValueError("已复核 R11 未从未评估转为 clear")
        elif (result.outcome, result.reason, result.inputs, result.measures) != (
            previous.outcome,
            previous.reason,
            previous.inputs,
            previous.measures,
        ):
            raise ValueError("无关规则的结果变化")
    if rendered.unbound_occurrences:
        raise ValueError("后继报告存在未绑定财务数字")
    out = OUT / case["source_id"]
    files = {
        "inputs.json": updated.model_dump_json().encode(),
        "report.json": report.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "disclosure.json": json_bytes(disclosure.model_dump(mode="json")),
        "date-numbers.json": json_bytes([n.model_dump(mode="json") for n in numbers]),
    }
    for name, raw in files.items():
        write_new(out / name, raw)
    return {
        "source_id": case["source_id"],
        "case_id": case["case_id"],
        "previous_input_sha256": old.sha256,
        "input_sha256": updated.sha256,
        "snapshot_sha256": updated.target.snapshot_sha256,
        "report_sha256": report.sha256,
        "admitted_receipt_sha256": receipt.sha256,
        "review_record_sha256": review_sha,
        "previous_text_budget_bytes": old.resources.max_text_bytes,
        "added_quote_utf8_bytes": added_text_bytes,
        "current_text_budget_bytes": updated.resources.max_text_bytes,
        "classified_date_numbers": len(numbers),
        "r11_before": "unassessed",
        "r11_after": "clear",
        "outcomes": {
            o: sum(str(r.outcome) == o for r in report.rules)
            for o in ("clear", "triggered", "unassessed")
        },
        "unbound_occurrences": rendered.unbound_occurrences,
        "files": {n: sha(raw) for n, raw in files.items()},
    }


def build():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线准入禁止 TCP")):
        cases, records, digest = reviewed_sources()
        results = [admit(c, records[c["case_id"]], digest) for c in cases]
    manifest = {
        "schema_version": "p5-reviewed-r11-offline-admission-v1",
        "sources": results,
        "admitted_disclosures": len(results),
        "classified_date_numbers": sum(r["classified_date_numbers"] for r in results),
        "unbound_occurrences": sum(r["unbound_occurrences"] for r in results),
        "model_send_attempts": 0,
        "business_thresholds_calibrated": False,
        "formal_holdout_reports": 0,
    }
    write_new(OUT / "manifest.json", json_bytes(manifest))
    return {k: v for k, v in manifest.items() if k != "sources"}


def verify_saved():
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线回读禁止 TCP")):
        for expected in manifest["sources"]:
            folder = OUT / expected["source_id"]
            for name, digest in expected["files"].items():
                if sha((folder / name).read_bytes()) != digest:
                    raise ValueError("后继输入或报告摘要变化")
            inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
            if (
                inputs.sha256 != expected["input_sha256"]
                or report.sha256 != expected["report_sha256"]
            ):
                raise ValueError("后继输入或报告身份不符")
            disclosure = inputs.disclosures[-1]
            if not inputs.admits(disclosure.receipt) or disclosure.receipt.mode != "human_verified":
                raise ValueError("披露未实际准入")
            if date_numbers(disclosure.source) != inputs.text_numbers:
                raise ValueError("日期分类不符")
            verify_diligence(report, inputs)
            rendered = render_diligence(report)
            if (
                rendered.markdown.encode() != (folder / "report.md").read_bytes()
                or rendered.unbound_occurrences
            ):
                raise ValueError("渲染或数字绑定不符")
    return {
        "verified_admitted_disclosures": len(manifest["sources"]),
        "verified_date_numbers": manifest["classified_date_numbers"],
        "unbound_occurrences": 0,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    sys.stdout.write(json.dumps(verify_saved() if args.verify_only else build()) + "\n")
