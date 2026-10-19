"""只读核验第一条独立开发标签及其原始答复；不运行模型或修改基线。"""

# 独立证据入口先登记仓库模块路径。
# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.evaluation import RuleGold

BASE = Path(__file__).parent
PACKET = BASE.parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线核验禁止 TCP")):
        progress = json.loads((BASE / "progress.json").read_bytes())
        for name, digest in progress["files"].items():
            if sha((BASE / name).read_bytes()) != digest:
                raise ValueError("复核原始记录或标签摘要变化")
        if (
            sha((PACKET / "manifest.json").read_bytes())
            != progress["original_packet_manifest_sha256"]
        ):
            raise ValueError("原候选包身份变化")
        record = json.loads((BASE / "review.json").read_bytes())
        gold = RuleGold.model_validate_json((BASE / "development-gold.json").read_bytes())
        candidates = [
            json.loads(line) for line in (PACKET / "candidates.jsonl").read_bytes().splitlines()
        ]
        case = next(c for c in candidates if c["case_id"] == gold.case_id)
        canonical = json.dumps(case, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if sha(canonical.encode()) != record["candidate_sha256"]:
            raise ValueError("复核未绑定当前冻结案例")
        if (
            gold.source_sha256 != case["source_sha256"]
            or str(gold.doc_id) != case["doc_id"]
            or gold.rule_code != case["rule_code"]
            or gold.annotation_actor != case["annotation_actor"]
            or gold.review_actor != record["review_actor"]
            or gold.review_receipt_sha256 != sha((BASE / "review.json").read_bytes())
        ):
            raise ValueError("标签来源、责任或复核记录未绑定")
        if (
            record["source_consistency"] != "consistent"
            or record["impact_judgment"] != "worthy_of_separate_notice"
            or not gold.triggered
            or record["review_label"] is not True
            or record["additional_reason"] is not None
        ):
            raise ValueError("本条标签必须忠实于已收到的两项答复")
        if [r["exact_answer"] for r in record["responses"]] != ["一致", "值得提醒"]:
            raise ValueError("原始答复变化")
        evidence = ROOT / "docs/review/2026-10-18-p5-development-expansion/followup-v1"
        narrative = next(
            n
            for n in json.loads((evidence / "r12-full-evidence.json").read_bytes())
            if n["case_id"] == gold.case_id
        )
        if (
            narrative["file_sha256"] != gold.source_sha256
            or narrative["block_id"] != record["reviewed_narrative_block_id"]
            or sha(narrative["full_block_text"].encode()) != record["reviewed_narrative_sha256"]
        ):
            raise ValueError("标签未绑定复核原文")
        positive, negative = int(gold.triggered), int(not gold.triggered)
        if (
            progress["candidate_cases"] != len(candidates)
            or progress["reviewed_positive_gold"] != positive
            or progress["reviewed_negative_gold"] != negative
            or progress["pending_review_cases"] != len(candidates) - 1
        ):
            raise ValueError("当前复核计数不符")
        if (
            progress["final_evaluation_gold_frozen"]
            or progress["thresholds_calibrated"]
            or progress["admitted_runtime_disclosures"]
            or record["runtime_disclosure_qualification_admitted"]
        ):
            raise ValueError("开发标注不能冒充最终冻结、阈值或运行资格")
    sys.stdout.write(
        json.dumps(
            {
                "verified_development_positive_gold": positive,
                "verified_development_negative_gold": negative,
                "pending_review_cases": len(candidates) - 1,
                "final_gold_frozen": False,
                "runtime_disclosures_admitted": 0,
                "model_send_attempts": 0,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
