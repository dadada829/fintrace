"""复用既有P5意见及真实来源，按新增reference类型准入完整SunPower段落。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import importlib.util
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PREVIOUS = ROOT / "docs/review/2026-10-23-p5-r11-admission-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import DiligenceInputs, Disclosure, ReviewReceipt, TextNumber
from app.diligence.narrative import NUMBER
from app.grounding.text import reference_number_spans, verify_text_numbers


def legacy():
    spec = importlib.util.spec_from_file_location("previous_r11", PREVIOUS / "admit.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def load():
    previous = legacy()
    cases = previous.registration.reviewed_cases()
    case = next(row for row in cases if row["display_id"] == "P5")
    record = next(
        row
        for row in json.loads((PREVIOUS / "sources.json").read_bytes())
        if row["case_id"] == case["case_id"]
    )
    specs = json.loads((previous.registration.PREPARATION.OUT / "sources.json").read_bytes())
    spec = next(row for row in specs if row["source_id"] == case["source_id"])
    raw = previous.registration.PREPARATION.read_source(
        spec, previous.registration.PREPARATION.protected_entities()
    )
    if len(raw) != record["original_bytes"] or previous.sha(raw) != record["source_sha256"]:
        raise ValueError("完整原件与归档运行来源不符")
    source = previous.checked_source(record, case)
    return previous, case, record, source


def numbers_for(source):
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(source.raw_text)}
    if not actual or actual != reference_number_spans(source.raw_text):
        raise ValueError("本批完整段落只能包含逐字合格的引用编号；金额或其他数字拒绝")
    return tuple(
        TextNumber(source_sha256=source.raw_sha256, start=start, end=end, kind="reference")
        for start, end in sorted(actual)
    )


def prepare():
    previous, case, record, source = load()
    template = DiligenceInputs.model_validate_json(
        (PREVIOUS / "ffie-2023/before-inputs.json").read_bytes()
    )
    snapshot = template.target.snapshot.model_dump(mode="json")
    snapshot["analysis"].update(
        entity_id=record["entity_id"],
        periods=[record["period"]],
        documents=[
            {
                **snapshot["analysis"]["documents"][0],
                "doc_id": str(source.doc_id),
                "file_sha256": source.file_sha256,
                "original_bytes": record["original_bytes"],
            }
        ],
    )
    target = FactsSnapshot.model_validate(snapshot)
    data = template.model_dump(mode="json")
    data["target"] = SnapshotArtifact(snapshot_sha256=target.sha256, snapshot=target).model_dump(
        mode="json"
    )
    data["resources"].update(
        profile="p5-r11-sunpower-reference-successor-v1",
        max_original_bytes=record["original_bytes"],
        max_text_bytes=len(source.raw_text.encode()),
        basis=[
            "复用既有真实摄取的单份SunPower原件及完整审计段落；无新摄取和财务事实。",
            "文本额度取完整段落实测UTF-8长度，其他工程资源界沿用前驱。",
        ],
    )
    before = DiligenceInputs.model_validate(data)
    review = previous.registration.reviewed.OUT / "review.json"
    payload = {
        "entity_id": target.analysis.entity_id,
        "period": target.analysis.periods[0],
        "rule_code": "R11",
        "source": source,
        "classification": "going_concern",
        "material": None,
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=Disclosure.model_construct(**payload).proposition_sha256,
        actor="user",
        mode="human_verified",
        version="p5-positive-audits-supplemental-round001-sunpower-reference-v1",
        reason=(
            "沿用既有P1～P6答复“一致 需要单独提醒”，仅绑定同一P5完整审计段落；"
            f"原记录SHA {previous.sha(review.read_bytes())}。"
            "附注编号由助手技术分类，非新增本人意见。"
        ),
    )
    disclosure = Disclosure(**payload, receipt=receipt)
    numbers = numbers_for(source)
    data["disclosures"] = [disclosure.model_dump(mode="json")]
    data["text_numbers"] = [number.model_dump(mode="json") for number in numbers]
    data["policy"]["qualification_hashes"] = [receipt.sha256, *(n.sha256 for n in numbers)]
    data["policy"]["threshold_basis"] = (
        "沿用P5既有持续经营复核；完整原段落内两处Note 1按reference分类，"
        "没有新增财务金额、业务阈值或人工意见。"
    )
    after = DiligenceInputs.model_validate(data)
    verify_text_numbers(source, after)
    return before, after, case, record


def build():
    before, after, case, record = prepare()
    reports = [analyze_diligence(value) for value in (before, after)]
    files = {}
    for name, inputs, report in zip(("before", "after"), (before, after), reports, strict=True):
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
        files[name + "-inputs.json"] = inputs.model_dump_json(indent=2).encode()
        files[name + "-report.json"] = report.model_dump_json(indent=2).encode()
        files[name + "-report.md"] = rendered.markdown.encode()
        files[name + "-grounding.json"] = rendered.model_dump_json(
            indent=2, exclude={"markdown"}
        ).encode()
    summary = {
        "case_id": case["case_id"],
        "source_sha256": record["source_sha256"],
        "actual_doc_id": record["store"]["doc_id"],
        "source_scope": "archived_runtime_source_not_current_database_readback",
        "source_text_preserved": after.disclosures[0].source.raw_text
        == record["source"]["raw_text"],
        "reference_occurrences": len(after.text_numbers),
        "outcomes": {},
        "database_writes": 0,
        "new_gold": 0,
        "new_human_decisions": 0,
        "model_calls": 0,
        "new_financial_facts": 0,
        "m4_m5_passed": False,
    }
    for name, report in zip(("before", "after"), reports, strict=True):
        summary["outcomes"][name] = {
            status: sum(str(row.outcome) == status for row in report.rules)
            for status in ("triggered", "clear", "unassessed", "not_applicable")
        }
    files["summary.json"] = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode()
    return files


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本批禁止联网")):
        files = build()
    for name, raw in files.items():
        target = BASE / name
        if "--verify" in sys.argv:
            if target.read_bytes() != raw:
                raise ValueError("后继输入或报告无法逐字复放")
        else:
            with target.open("xb") as stream:
                stream.write(raw)
    print(files["summary.json"].decode())
