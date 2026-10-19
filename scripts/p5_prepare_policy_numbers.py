"""回读两条已复核 R12 披露，固定逐数字准入材料，不伪造表格事实。"""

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

from app.diligence.contracts import CellSource, SnapshotFact
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs
from app.grounding.text import NUMBER
from app.ingest.layout import html_blocks
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_admit_reviewed_audits import CALENDAR_DATE, MONTHS
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_prepare_retailer_incidents import OUT as RETAILERS
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
OUT = BASE / "r12-number-readiness-v1"
# 每项对应已冻结原文中的具体角色；不按任意相同金额猜测事实身份。
AMOUNTS = {
    "amzn-2025": (
        (
            "depreciation_expense_increase",
            r"expense of \$\s+(?P<value>1\.4) billion",
            "USD",
            10**9,
        ),
        (
            "net_income_decrease",
            r"net income of \$\s+(?P<value>1\.0) billion",
            "USD",
            10**9,
        ),
        (
            "basic_eps_decrease",
            r"or \$\s+(?P<value>0\.10) per basic share",
            "USD/share",
            1,
        ),
        (
            "diluted_eps_decrease",
            r"and \$\s+(?P<value>0\.10) per diluted share",
            "USD/share",
            1,
        ),
    ),
    "orcl-2024": (
        (
            "operating_expense_decrease",
            r"expenses by \$\s+(?P<value>434) million",
            "USD",
            10**6,
        ),
    ),
}


def classify(text, source_id):
    """只分类本批可逐字回读的金额/日期；未知数字与重复角色一律拒绝。"""
    spans = {}
    for m in CALENDAR_DATE.finditer(text):
        for group in ("year", "other"):
            if m[group] is not None:
                date(int(m[group]), MONTHS[m["month"]], int(m["day"]))
                spans[m.span(group)] = {"candidate_kind": "date"}
        spans[m.span("day")] = {"candidate_kind": "date"}
    for m in re.finditer(r"\bfiscal\s+(?P<year>20\d{2})\b", text):
        spans[m.span("year")] = {"candidate_kind": "date"}
    for role, pattern, unit, scale in AMOUNTS[source_id]:
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            raise ValueError("财务角色未与唯一的已冻结原文金额对应")
        m = matches[0]
        if m.span("value") in spans:
            raise ValueError("同一个数字不能重复分类或当作日期放行")
        spans[m.span("value")] = {
            "candidate_kind": "financial",
            "metric_role": role,
            "raw_value": m["value"],
            "unit": unit,
            "scale": scale,
            "absolute_value": str(Decimal(m["value"]) * scale),
            "fact_id": None,
            "binding_status": "missing_qualified_narrative_number_fact",
        }
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(text)}
    if set(spans) != actual:
        raise ValueError("原文数字未逐个分类，不能豁免额外金额、注号或模糊年份")
    return [
        {"start": a, "end": b, "raw_token": text[a:b], **data}
        for (a, b), data in sorted(spans.items())
    ]


def verify_review(case, review, candidate):
    canonical = json.dumps(candidate, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    if (
        review["review_actor"] != "user"
        or review["review_label"] is not True
        or review["source_consistency"] != "consistent"
        or review["impact_judgment"] != "worthy_of_separate_notice"
        or review["candidate_sha256"] != sha(canonical.encode())
        or review["case_id"] != case["case_id"]
        or review["period"] != case["period"]
        or review["source_sha256"] != case["file_sha256"]
        or review["reviewed_narrative_block_id"] != case["block_id"]
        or review["reviewed_narrative_sha256"] != case["block_sha256"]
    ):
        raise ValueError("未找到对应原件、完整段落、期间和用户判断的真实复核")


def build_payloads():
    parent_sha = frozen_files(RETAILERS)
    # 本工具固定当前缺口；原生叙述数字来源实现后须另建后继材料，不能悄悄沿用结论。
    if SnapshotFact.model_fields["source"].annotation is not CellSource:
        raise ValueError("事实来源契约已变化，应重新评估 R12 准入条件")
    public, _ = inventory()
    public = {s.document.document_id: s for s in public}
    candidates = {
        c["case_id"]: c
        for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
    }
    evidence_path = BASE / "followup-v1/r12-full-evidence.json"
    evidence = json.loads(evidence_path.read_bytes())
    if [c["source_id"] for c in evidence] != list(AMOUNTS):
        raise ValueError("R12 原文清单超出本批范围")
    results = []
    for round_number, case in enumerate(evidence, 1):
        key = case["source_id"]
        review_path = PACKET / f"reviews/round-{round_number:03d}/review.json"
        review = json.loads(review_path.read_bytes())
        verify_review(case, review, candidates[case["case_id"]])
        gold = RuleGold.model_validate_json(
            (review_path.parent / "development-gold.json").read_bytes()
        )
        if (
            gold.case_id != case["case_id"]
            or gold.review_receipt_sha256 != sha(review_path.read_bytes())
            or gold.source_sha256 != case["file_sha256"]
            or str(gold.doc_id) != review["doc_id"]
            or gold.review_actor != review["review_actor"]
            or gold.rule_code != "R12"
            or gold.triggered is not True
        ):
            raise ValueError("开发 gold 与已核验的原始复核记录不一致")
        original = verified_bytes(public[key])
        if sha(original) != case["file_sha256"]:
            raise ValueError("完整年报不是已经复核的版本")
        block = html_blocks(original.decode("utf-8"))[case["order_index"]]
        if (
            sha(block.text.encode()) != case["block_sha256"]
            or block.text != case["full_block_text"]
            or block.source_anchor != case["source_anchor"]
        ):
            raise ValueError("完整披露不能逐字回读")
        folder = BASE / (
            "period-policy-v1/amzn-2025" if key == "amzn-2025" else "r11-admission-v1/orcl-2024"
        )
        inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
        if not any(
            str(d.doc_id) == review["doc_id"] and d.file_sha256 == case["file_sha256"]
            for d in inputs.target.snapshot.analysis.documents
        ):
            raise ValueError("原件不在现行离线目标快照内")
        numbers = classify(block.text, key)
        results.append(
            {
                "case_id": case["case_id"],
                "source_id": key,
                "source_url": case["source_url"],
                "file_sha256": case["file_sha256"],
                "period": case["period"],
                "doc_id": review["doc_id"],
                "block_id": case["block_id"],
                "block_ordinal": case["order_index"],
                "block_sha256": case["block_sha256"],
                "source_anchor": case["source_anchor"],
                "review_actor": review["review_actor"],
                "preparation_actor": "codex",
                "review_record_sha256": sha(review_path.read_bytes()),
                "current_inputs_sha256": inputs.sha256,
                "numbers": numbers,
                "financial_binding_gaps": sum(n["candidate_kind"] == "financial" for n in numbers),
                "runtime_disclosure_admitted": False,
                "blocker": "snapshot_fact_source_requires_table_cell_but_amounts_are_narrative",
            }
        )
    counts = {
        kind: sum(n["candidate_kind"] == kind for c in results for n in c["numbers"])
        for kind in ("financial", "date")
    }
    summary = {
        "schema_version": "p5-r12-number-readiness-v1",
        "date_local": "2026-10-19",
        "source_disclosures_read_back": len(results),
        "classified_number_occurrences": sum(counts.values()),
        "financial_number_occurrences": counts["financial"],
        "date_number_occurrences": counts["date"],
        "qualified_financial_bindings_added": 0,
        "runtime_disclosures_admitted": 0,
        "independent_gold_added": 0,
        "parent_batch_manifest_sha256": parent_sha,
        "full_evidence_sha256": sha(evidence_path.read_bytes()),
        "runtime_inputs_changed": False,
        "model_send_attempts": 0,
    }
    return {"cases.json": json_bytes(results), "summary.json": json_bytes(summary)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("R12 原文准备禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("R12 逐数字材料与当前原件、复核或输入不一致")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
