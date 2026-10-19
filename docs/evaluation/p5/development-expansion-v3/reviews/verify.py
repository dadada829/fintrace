"""只读核验累计独立开发标签；保留原候选和历次进度快照。"""

# 独立证据入口先登记仓库模块路径。
# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_record_goodwill_review import check_record as check_goodwill_record
from scripts.p5_record_growth_review import check_record as check_growth_record

from app.diligence.evaluation import RuleGold

BASE = Path(__file__).parent
PACKET = BASE.parent
NUMERIC_BATCHES = {
    "R01": "r01-equation-v1",
    "R02": "r02-r04-v1",
    "R03": "r02-r04-v1",
    "R04": "r02-r04-v1",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_case(record_raw, record, gold, case, narratives, numeric):
    canonical = json.dumps(case, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    if sha(canonical.encode()) != record["candidate_sha256"]:
        raise ValueError("标签对应的冻结候选变化")
    if (
        gold.review_receipt_sha256 != sha(record_raw)
        or gold.case_id != record["case_id"]
        or str(gold.doc_id) != case["doc_id"]
        or gold.source_sha256 != case["source_sha256"]
        or gold.rule_code != case["rule_code"]
        or gold.annotation_actor != case["annotation_actor"]
        or gold.review_actor != record["review_actor"]
        or gold.triggered != record["review_label"]
    ):
        raise ValueError("标签来源或复核责任不一致")
    if (
        record["source_consistency"] != "consistent"
        or record["additional_reason"] is not None
        or not record["responses"]
    ):
        raise ValueError("本批已确认原文一致，未收到附加理由")
    if gold.rule_code == "R12":
        if record["impact_judgment"] != "worthy_of_separate_notice":
            raise ValueError("缺少影响判断")
        narrative = narratives[gold.case_id]
        if (
            narrative["file_sha256"] != gold.source_sha256
            or narrative["block_id"] != record["reviewed_narrative_block_id"]
            or sha(narrative["full_block_text"].encode()) != record["reviewed_narrative_sha256"]
        ):
            raise ValueError("复核原文身份变化")
    elif gold.rule_code in NUMERIC_BATCHES:
        if record["numeric_rule_judgment"] != "no_imbalance_observed" or gold.triggered:
            raise ValueError("本批未发现不平衡，不可记为正例")
        batch_name = NUMERIC_BATCHES[gold.rule_code]
        batch_dir = PACKET / "batches" / batch_name
        if (
            sha((batch_dir / "manifest.json").read_bytes())
            != record["numeric_batch_manifest_sha256"]
        ):
            raise ValueError("数值复核展示批次变化")
        selected_batch = numeric[batch_name]
        selected = selected_batch[gold.case_id]
        facts_raw = (json.dumps(selected["facts"], ensure_ascii=False, indent=2) + "\n").encode()
        if (
            sha(facts_raw) != record["numeric_source_evidence_sha256"]
            or sorted(f["fact_id"] for f in selected["facts"].values())
            != record["reviewed_fact_ids"]
            or set(record["reviewed_batch_case_ids"]) != selected_batch.keys()
            or not selected["arithmetic_balances"]
        ):
            raise ValueError("用户批次确认范围或数值来源变化")
        if gold.rule_code == "R04" and (
            record["scope_consistency"] != "consistent"
            or record["reviewed_revenue_metric"] != selected["roles"][0]
        ):
            raise ValueError("收入口径未按实际复核绑定")
    elif gold.rule_code == "R05":
        batch_dir = PACKET / "batches/r05-cash-v1"
        cash = {c["case_id"]: c for c in json.loads((batch_dir / "cases.json").read_bytes())}
        selected = cash[gold.case_id]
        values_raw = (json.dumps(selected["values"], ensure_ascii=False, indent=2) + "\n").encode()
        if (
            gold.triggered
            or record["scope_consistency"] != "consistent"
            or record["cash_components_complete"] is not True
            or record["numeric_rule_judgment"] != "no_imbalance_observed"
            or record["cash_batch_manifest_sha256"]
            != sha((batch_dir / "manifest.json").read_bytes())
            or record["cash_source_evidence_sha256"] != sha(values_raw)
            or record["reviewed_cash_scope"] != selected["cash_scope_proposal"]
            or record["reviewed_component_roles"] != list(selected["values"])
            or record["reviewed_cell_ids"]
            != sorted(v["cell"]["cell_id"] for v in selected["values"].values())
            or set(record["reviewed_batch_case_ids"]) != cash.keys()
            or not selected["arithmetic_balances"]
        ):
            raise ValueError("现金复核范围、组成项或源格身份不一致")
    elif gold.rule_code == "R06":
        batch = PACKET / "batches/r06-growth-v1"
        growth = {c["case_id"]: c for c in json.loads((batch / "cases.json").read_bytes())}
        check_growth_record(
            record, growth[gold.case_id], case, sha((batch / "manifest.json").read_bytes())
        )
        if not gold.triggered or record["review_label"] is not True:
            raise ValueError("本批可用的 R06 标签为正例")
    elif gold.rule_code == "R09":
        batch = PACKET / "batches/r09-goodwill-v1"
        goodwill = {c["case_id"]: c for c in json.loads((batch / "cases.json").read_bytes())}
        check_goodwill_record(
            record, goodwill[gold.case_id], case, sha((batch / "manifest.json").read_bytes())
        )
        if not gold.triggered:
            raise ValueError("本批已登记的 H 项为独立复核正例")
    elif gold.rule_code == "R11":
        batch_dir = PACKET / "batches/r11-audit-v1"
        audit = {c["case_id"]: c for c in json.loads((batch_dir / "cases.json").read_bytes())}
        selected = audit[gold.case_id]
        if (
            gold.triggered
            or record["audit_classification"] != "unmodified"
            or record["going_concern_alert"] is not False
            or record["audit_batch_manifest_sha256"]
            != sha((batch_dir / "manifest.json").read_bytes())
            or record["reviewed_opinion_block_id"] != selected["opinion_block_id"]
            or record["reviewed_opinion_block_sha256"] != selected["opinion_block_sha256"]
            or record["reviewed_opinion_quote_sha256"] != selected["narrative_source"]["raw_sha256"]
            or record["reviewed_context_sha256"] != selected["context_sha256"]
            or set(record["reviewed_batch_case_ids"]) != audit.keys()
        ):
            raise ValueError("审计意见复核范围、类型或原文绑定不一致")
    else:
        raise ValueError("本核验器尚未登记其他复核批次")


def verify():
    folders = sorted(p for p in BASE.glob("round-*") if p.is_dir())
    latest = json.loads((folders[-1] / "progress.json").read_bytes())
    if latest["included_rounds"] != [p.name for p in folders]:
        raise ValueError("累计进度未包含全部复核轮次")
    cases = {
        c["case_id"]: c
        for c in (
            json.loads(line) for line in (PACKET / "candidates.jsonl").read_bytes().splitlines()
        )
    }
    evidence = ROOT / "docs/review/2026-10-18-p5-development-expansion/followup-v1"
    narratives = {
        n["case_id"]: n for n in json.loads((evidence / "r12-full-evidence.json").read_bytes())
    }
    numeric = {
        name: {
            c["case_id"]: c
            for c in json.loads((PACKET / "batches" / name / "cases.json").read_bytes())
        }
        for name in set(NUMERIC_BATCHES.values())
    }
    labels = []
    reviewed = []
    for folder in folders:
        progress = json.loads((folder / "progress.json").read_bytes())
        if (
            sha((PACKET / "manifest.json").read_bytes())
            != progress["original_packet_manifest_sha256"]
        ):
            raise ValueError("原候选包变化")
        for name, expected in progress["files"].items():
            if sha((folder / name).read_bytes()) != expected:
                raise ValueError("复核文件摘要不一致")
        record_raw = (folder / "review.json").read_bytes()
        records = json.loads(record_raw)
        if not isinstance(records, list):
            records = [records]
        gold_data = json.loads((folder / "development-gold.json").read_bytes())
        if not isinstance(gold_data, list):
            gold_data = [gold_data]
        gold_by_case = {g["case_id"]: g for g in gold_data}
        if len(gold_by_case) != len(gold_data) or not gold_by_case.keys() <= {
            r["case_id"] for r in records
        }:
            raise ValueError("标签重复或缺少对应复核记录")
        for record in records:
            reviewed.append(record["case_id"])
            if record["case_id"] not in gold_by_case:
                if record["rule_code"] != "R06" or record["review_label"] is not None:
                    raise ValueError("仅登记了 G 批暂不投射为规则标签的独立提醒意见")
                batch = PACKET / "batches/r06-growth-v1"
                growth = {c["case_id"]: c for c in json.loads((batch / "cases.json").read_bytes())}
                check_growth_record(
                    record,
                    growth[record["case_id"]],
                    cases[record["case_id"]],
                    sha((batch / "manifest.json").read_bytes()),
                )
                continue
            payload = gold_by_case[record["case_id"]]
            gold = RuleGold.model_validate(payload)
            verify_case(record_raw, record, gold, cases[gold.case_id], narratives, numeric)
            labels.append(gold)
    if len({g.case_id for g in labels}) != len(labels):
        raise ValueError("重复案例不能重复计数")
    if len(set(reviewed)) != len(reviewed):
        raise ValueError("独立复核记录不得重复计数")
    positive = sum(g.triggered for g in labels)
    negative = len(labels) - positive
    if (
        latest["candidate_cases"] != len(cases)
        or latest["reviewed_positive_gold"] != positive
        or latest["reviewed_negative_gold"] != negative
        or latest["pending_review_cases"] != len(cases) - len(reviewed)
        or latest.get("pending_rule_gold_cases", len(cases) - len(labels))
        != len(cases) - len(labels)
        or latest.get("reviewed_cases_without_rule_gold", 0) != len(reviewed) - len(labels)
        or latest.get("independently_reviewed_cases", len(reviewed)) != len(reviewed)
        or latest.get("usable_rule_gold_cases", len(labels)) != len(labels)
    ):
        raise ValueError("累计计数不一致")
    for rule in latest["rules"]:
        matching = [g for g in labels if g.rule_code == rule["rule_code"]]
        if rule["reviewed_positive_gold"] != sum(g.triggered for g in matching) or rule[
            "reviewed_negative_gold"
        ] != sum(not g.triggered for g in matching):
            raise ValueError("逐规则复核计数不一致")
    if latest["final_evaluation_gold_frozen"] or latest["thresholds_calibrated"]:
        raise ValueError("开发标注不替代最终冻结和阈值校准")
    return {
        "verified_development_positive_gold": positive,
        "verified_development_negative_gold": negative,
        "independently_reviewed_cases": len(reviewed),
        "reviewed_cases_without_rule_gold": len(reviewed) - len(labels),
        "pending_review_cases": len(cases) - len(reviewed),
        "pending_rule_gold_cases": len(cases) - len(labels),
        "final_gold_frozen": False,
        "runtime_disclosures_in_label_snapshot": latest["admitted_runtime_disclosures"],
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线核验禁止 TCP")):
        result = verify()
    sys.stdout.write(json.dumps(result) + "\n")
