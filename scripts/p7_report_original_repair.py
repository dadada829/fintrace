"""Diagnose and prepare local-only drafts from the settled Flyco writer response."""

import argparse
import hashlib
import json
import re
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

from p7_report_direction_replay import RUN_ID, load_case
from p7_report_publication_check import ROOT, evidence_digest, save

ORIGINAL = "original-replay"
REPAIRED = "repaired-replay"
UNKNOWN = "unknown-hypothesis"
UNBOUND = "unbound-rule-value"
WRONG_RULE_STATE = "r04-unassessed-as-clear"
REPAIR_CASES = {
    ORIGINAL: "正文引用了不存在的事项引用",
    UNKNOWN: "正文引用了不存在的事项引用",
    UNBOUND: "正文包含未登记或未计算的数字",
    WRONG_RULE_STATE: "正文规则状态与证据不符：R04 未评估，不能写成未触发",
    REPAIRED: None,
}


def encode(draft):
    return json.dumps({"sections": list(draft.values())}, ensure_ascii=False)


def parse(raw):
    from app.diligence.report_writing import _strip_fences

    return {
        section["key"]: section
        for section in json.loads(_strip_fences(raw))["sections"]
    }


def paragraph_errors(sections, baseline, report, inputs):
    from app.diligence.report_writing import _resolve_sections

    errors = []
    for key, section in sections.items():
        for index, paragraph in enumerate(section["paragraphs"], start=1):
            control = deepcopy(baseline)
            control[key]["paragraphs"].append(paragraph)
            try:
                _resolve_sections(encode(control), report=report, inputs=inputs)
            except ValueError as exc:
                errors.append(
                    {
                        "section": key,
                        "paragraph": index,
                        "error": str(exc),
                        "hypothesis_refs": paragraph.get("hypothesis_refs", []),
                        "clause": next(
                            (
                                sentence
                                for sentence in re.split(r"(?<=。)", paragraph["text"])
                                if "背离" in sentence
                            ),
                            paragraph["text"],
                        ),
                    }
                )
    return errors


def prepare_repair(fixture):
    from app.diligence.report_writing import (
        _ref_maps,
        _resolve_sections,
        build_writing_prompt,
    )

    raw, baseline_raw, report, inputs, old_pack, archived_evidence = load_case(fixture)
    original, baseline = parse(raw), parse(baseline_raw)
    refs = _ref_maps(report, inputs)
    (hypothesis,) = report.hypotheses
    alias = refs["hypotheses"][hypothesis.hypothesis_id]
    old_ref = str(hypothesis.hypothesis_id)
    assert hypothesis.kind == "observation" and hypothesis.status.value == "confirmed"
    assert hypothesis.evidence and hypothesis.statement.startswith("R06")
    assert any(
        finding.hypothesis_id == hypothesis.hypothesis_id and finding.verified
        for finding in report.findings
    )
    (r06,) = (
        row
        for row in old_pack["rules"]
        if row["code"] == "R06" and row["outcome"] == "triggered"
    )
    assert all(
        row["outcome"] == "unassessed"
        for row in old_pack["rules"]
        if row["code"] == "R04"
    )
    diagnostic = {
        "historical_run_id": RUN_ID,
        "source_response_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "historical_evidence_sha256": archived_evidence,
        "paragraph_count": sum(
            len(section["paragraphs"]) for section in original.values()
        ),
        "initial_errors": paragraph_errors(original, baseline, report, inputs),
        "hypothesis_evidence": {
            "original_ref": old_ref,
            "accepted_ref": alias,
            "kind": hypothesis.kind,
            "status": hypothesis.status.value,
            "statement": hypothesis.statement,
            "decision": "The settled finding uses the same hypothesis; expose its reader alias in the writer evidence.",
        },
        "rule_evidence": {
            "rule": "R06",
            "period": r06["period"],
            "measures": r06["measures"],
            "policy_threshold_ratio": str(inputs.policy.divergence_threshold),
            "displayed_without_reference": ["-18.03%", "-77.40%", "59.37个百分点"],
            "decision": "Rule calculations and the distinct policy threshold have no reader numeric reference. Keep the qualitative result and the registered statement values.",
        },
        "semantic_corrections": [
            {
                "section": "checks_and_findings",
                "paragraph": 1,
                "rule": "R04",
                "original_status": "未触发",
                "evidence_status": "未评估",
                "decision": "Describe the missing gross-profit input, without a negative finding.",
            }
        ],
    }
    revised = deepcopy(original)
    for section in revised.values():
        for paragraph in section["paragraphs"]:
            if paragraph.get("hypothesis_refs") == [old_ref]:
                assert "R06" in paragraph["rule_codes"] and "背离" in paragraph["text"]
                paragraph["hypothesis_refs"] = [alias]
    diagnostic["errors_after_alias_only"] = paragraph_errors(
        revised, baseline, report, inputs
    )
    assert (
        len(diagnostic["initial_errors"]) == 5
        and len(diagnostic["errors_after_alias_only"]) == 4
        and sum(
            item["error"] == REPAIR_CASES[WRONG_RULE_STATE]
            for item in diagnostic["initial_errors"]
        )
        == 1
    )

    def paragraph(key, position):
        return revised[key]["paragraphs"][position - 1]

    def cell_ref(claim_ref, page):
        (citation,) = (
            item
            for item in report.citations
            if getattr(item.source, "page", None) == page
            and any(refs["claims"][key] == claim_ref for key in item.claim_ids)
        )
        return refs["citations"][citation.citation_id]

    revenue_cell, cash_cell = cell_ref("c024", 64), cell_ref("c005", 67)
    paragraph("executive_summary", 1)["citation_refs"] = [revenue_cell, cash_cell]
    paragraph("executive_summary", 2)["text"] = (
        "本期资产负债权益、资产组成和负债组成勾稽在现有证据范围内未触发。"
        "营收与经营现金流跨期背离检查形成了有证据支持的观察，成因仍待核实。"
        "部分勾稽、异动、同业和治理披露检查仍缺输入、判断标准或合格核验证据。"
    )
    cash = paragraph("financial_analysis", 2)
    cash["text"] = (
        cash["text"].split("。", 1)[0]
        + "。本期营收与经营现金流的跨期变化存在背离，原因仍待核实。"
    )
    cash["citation_refs"] = [cash_cell, cell_ref("c001", 67)]
    paragraph("checks_and_findings", 1)["text"] = (
        "资产负债权益、资产组成和负债组成勾稽在现有证据范围内未触发。"
        "收入成本毛利勾稽缺少毛利数据，尚未评估。现金变动及其完整组成项勾稽缺少合格核验记录，尚不能判断。"
    )
    paragraph("checks_and_findings", 2)["text"] = (
        "本期营收与经营现金流跨期背离检查触发了异常观察。相关观察有已登记的证据支持，成因仍需单独核验。"
    )
    paragraph("methodology", 2)["text"] = (
        "输入质量、勾稽、异动、同业和治理披露仍有覆盖缺口。"
        "部分规则缺少输入、判断标准或合格核验证据，报告按各规则和期间列明结果及未评估事项。"
    )

    repaired = encode(revised)
    sections, _ = _resolve_sections(repaired, report=report, inputs=inputs)
    assert len(sections) == len(original) == 6
    diagnostic["final_errors"] = paragraph_errors(revised, baseline, report, inputs)
    assert not diagnostic["final_errors"]
    unknown = deepcopy(revised)
    unknown["unresolved"]["paragraphs"][2]["hypothesis_refs"] = ["h999"]
    unbound = deepcopy(revised)
    unbound["checks_and_findings"]["paragraphs"][1]["text"] += (
        "规则计算的背离为59.37个百分点。"
    )
    wrong_rule_state = deepcopy(revised)
    rule_text = wrong_rule_state["checks_and_findings"]["paragraphs"][0]
    old_clause = "收入成本毛利勾稽缺少毛利数据，尚未评估。"
    assert rule_text["text"].count(old_clause) == 1
    rule_text["text"] = rule_text["text"].replace(
        old_clause, old_clause.replace("尚未评估", "未触发"), 1
    )
    drafts = {
        ORIGINAL: raw,
        UNKNOWN: encode(unknown),
        UNBOUND: encode(unbound),
        WRONG_RULE_STATE: encode(wrong_rule_state),
        REPAIRED: repaired,
    }
    for case in (ORIGINAL, UNKNOWN, UNBOUND, WRONG_RULE_STATE):
        try:
            _resolve_sections(drafts[case], report=report, inputs=inputs)
        except ValueError as exc:
            assert str(exc) == REPAIR_CASES[case]
        else:
            raise AssertionError(f"Expected rejection for {case}")

    system, user = build_writing_prompt(report, inputs)
    pack = json.loads(user)
    assert [item["ref"] for item in pack["hypotheses"]] == [
        alias
    ] and old_ref not in user
    assert all("measures" not in row for row in pack["rules"])
    cash_value = next(
        row["value"] for row in old_pack["claims"] if row["ref"] == "c005"
    )
    return diagnostic, {
        "drafts": drafts,
        "evidence_sha256": evidence_digest(
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ]
            }
        ),
        "cash_reference": {"page": 67, "amount": f"{Decimal(cash_value):,.2f}"},
        "input_sha256": inputs.sha256,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reviewed", type=Path, default=ROOT / "tmp/fintrace-v1-reviewed-flyco-2024-02"
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    diagnostic, _ = prepare_repair(args.reviewed)
    save(args.out, diagnostic)
