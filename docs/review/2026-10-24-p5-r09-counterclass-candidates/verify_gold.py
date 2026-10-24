"""核对本人判断、助手实际核对范围和五份原件的来源级参考标签。"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from verify import BASE, ORIGINALS, ROOT, build, encoded

sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.datasets import DatasetManifest
from app.diligence.evaluation import RuleGold

CONTEXT = {
    "N1": {
        "anchors": (
            "Goodwill impairments were no t material for the periods presented.",
            "Note 9. Goodwill Changes in the carrying amount of goodwill",
        ),
        "assistant_reason": (
            "商誉为 33,380 百万美元、相当于权益 8.04%，附注合计与主表相符，值得让使用者查看这一资产敞口；"
            "原件称所列期间商誉减值并不重大，不能写成已经发生重大减值。"
        ),
    },
    "N2": {
        "anchors": (
            "The company tested this goodwill for impairment during 2025, and no impairment was required.",
        ),
        "assistant_reason": (
            "合并商誉为 4,568 百万美元、相当于含非控股权益总权益 2.38%；可单列敞口供判断。"
            "原件称本年测试后无需减值，且低比例本身不能证明集中度偏高；正向提醒是本人意见而非算式推论。"
        ),
    },
    "N3": {
        "anchors": (
            "Goodwill increased by $ 15.6 billion in fiscal year 2026",
            "goodwill was no t impaired.",
        ),
        "assistant_reason": (
            "商誉为 20,832 百万美元、相当于权益 13.24%，附注说明本财年增加约 156 亿美元，"
            "增加与未来减值敞口值得提醒；原件同时称年度测试未发现减值。"
        ),
    },
    "N4": {
        "anchors": (
            "As of December 31, 2025, no impairment of goodwill has been identified.",
            "including $ 3.88 billion and $ 664 million allocated to goodwill and intangible assets, respectively.",
        ),
        "assistant_reason": (
            "商誉为 24,534 百万美元、相当于权益 11.29%，附注合计相符；本年收购价格中约 38.8 亿美元分配给商誉，"
            "值得提示收购形成的商誉敞口；原件称截至期末未识别减值。"
        ),
    },
    "N5": {
        "anchors": (
            "Net of accumulated goodwill impairments of $ 13.0 billion as of December 31, 2025",
        ),
        "assistant_reason": (
            "商誉为 83,074 百万美元、相当于含非控股权益总权益 11.54%，两板块主表金额与附注合计相符；"
            "附注列示期末累计商誉减值 130 亿美元，提醒时须区分累计余额与本期损失。"
        ),
    },
}


def visible_document(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(
        r"<(script|style|ix:hidden)\b[^>]*>.*?</\1>",
        " ",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def expected() -> list[dict]:
    response_raw = (BASE / "review-response.json").read_bytes()
    response = json.loads(response_raw)
    if (
        response["response_exact"] != "一致 值得提醒"
        or response["reason_followup_exact"] != "你自己填理由"
        or response["source_verification_authorization_exact"]
        != "你自己核对范围 可以写成gold的"
        or response["case_ids_in_question"] != list(CONTEXT)
    ):
        raise ValueError("用户判断、核对授权或五案范围变化")
    cases = build()
    if cases != json.loads((BASE / "cases.json").read_bytes()):
        raise ValueError("来源候选与原件不一致")
    records = []
    for case in cases:
        case_id = case["display_id"]
        context = CONTEXT[case_id]
        source = ORIGINALS / next(
            s["file"]
            for s in json.loads((BASE / "sources.json").read_bytes())
            if s["id"] == case_id
        )
        text = visible_document(source)
        anchors = []
        for phrase in context["anchors"]:
            if text.count(phrase) != 1:
                raise ValueError(f"{case_id} 定性附注锚点缺失或重复")
            anchors.append(
                {"phrase": phrase, "normalized_text_offset": text.index(phrase)}
            )
        candidate_raw = json.dumps(
            case, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        records.append(
            {
                "schema_version": "p5-source-reference-gold-v1",
                "case_id": f"dev:sec-{case['cik']}-fy{case['fiscal_year']}:R09:{case['period_end']}",
                "display_id": case_id,
                "source_sha256": case["source_sha256"],
                "candidate_sha256": hashlib.sha256(candidate_raw).hexdigest(),
                "review_response_sha256": hashlib.sha256(response_raw).hexdigest(),
                "rule_code": "R09",
                "period_end": case["period_end"],
                "source_consistency_judgment": "consistent",
                "triggered": True,
                "review_actor": "user",
                "review_exact": response["response_exact"],
                "source_verification_actor": "codex",
                "source_verification_scope": [
                    "原始 SEC 10-K 文件 SHA-256 与字节数",
                    "合并资产负债表商誉和权益行、XBRL 时点及美元倍率",
                    "商誉附注及本案列示的收购或减值语境锚点",
                ],
                "context_anchors": anchors,
                "assistant_reason": context["assistant_reason"],
                "assistant_reason_is_user_quote": False,
                "source_level_reference_gold": True,
                "runtime_development_admitted": False,
                "business_threshold": None,
            }
        )
    return records


def payloads() -> dict[str, bytes]:
    references = expected()
    response_sha = hashlib.sha256(
        (BASE / "review-response.json").read_bytes()
    ).hexdigest()
    sources = {s["id"]: s for s in json.loads((BASE / "sources.json").read_bytes())}
    added = []
    documents = []
    for record in references:
        source = sources[record["display_id"]]
        # 来源登记身份沿用现有补充 Gold 约定，未来实际落库 UUID 用映射另记。
        doc_id = uuid5(NAMESPACE_URL, source["url"] + "#sha256=" + source["sha256"])
        added.append(
            RuleGold(
                case_id=record["case_id"],
                doc_id=doc_id,
                rule_code="R09",
                triggered=True,
                source_sha256=source["sha256"],
                annotation_actor="codex-candidate-preparation",
                review_actor="user",
                review_receipt_sha256=response_sha,
                kind="real_financial",
            ).model_dump(mode="json")
        )
        documents.append(
            {
                "doc_id": str(doc_id),
                "file_sha256": source["sha256"],
                "family": f"SEC-{source['cik']}-fy{source['fiscal_year']}",
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": source["url"],
                "license_basis": "SEC 公开申报，仅本地开发核对。",
                "dependency_keys": [
                    f"SEC-{source['cik']}-fy{source['fiscal_year']}",
                    f"entity:{source['cik']}:development-consumed",
                ],
            }
        )
    prior_gold_path = (
        ROOT
        / "docs/review/2026-10-23-p5-balance-scope-evidence/combined-development-gold.json"
    )
    prior_dataset_path = (
        ROOT
        / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1/dataset-with-scope.json"
    )
    prior_gold = json.loads(prior_gold_path.read_bytes())
    if len(prior_gold) != 64 or sum(g["triggered"] for g in prior_gold) != 26:
        raise ValueError("既有 64 条开发标签基线变化")
    combined = prior_gold + added
    if len({g["case_id"] for g in combined}) != len(combined):
        raise ValueError("累计标签重复")
    for gold in combined:
        RuleGold.model_validate(gold)
    dataset = json.loads(prior_dataset_path.read_bytes())
    dataset["documents"].extend(documents)
    dataset = DatasetManifest.model_validate(dataset)
    indexed = {str(d.doc_id): d for d in dataset.documents}
    for gold in combined:
        if indexed[gold["doc_id"]].file_sha256 != gold["source_sha256"]:
            raise ValueError("累计标签来源未进入曝光清单")
    readiness = []
    for index in range(1, 13):
        code = f"R{index:02}"
        selected = [g for g in combined if g["rule_code"] == code]
        positive = sum(g["triggered"] for g in selected)
        negative = len(selected) - positive
        readiness.append(
            {
                "rule_code": code,
                "positive": positive,
                "negative": negative,
                "positive_quota_gap": max(0, 5 - positive),
                "negative_quota_gap": max(0, 5 - negative),
                "minimum_count_ready": positive >= 5 and negative >= 5,
            }
        )
    summary = {
        "new_development_gold": len(added),
        "independent_development_gold": len(combined),
        "positive": sum(g["triggered"] for g in combined),
        "negative": sum(not g["triggered"] for g in combined),
        "positive_quota_gap": sum(r["positive_quota_gap"] for r in readiness),
        "negative_quota_gap": sum(r["negative_quota_gap"] for r in readiness),
        "rules_meeting_minimum_count": sum(r["minimum_count_ready"] for r in readiness),
        "consumed_files": len(dataset.documents),
        "report_families": len({d.family for d in dataset.documents}),
        "new_runtime_input_admissions": 0,
        "thresholds_calibrated": False,
        "final_evaluation_gold_frozen": False,
        "baseline_gold_sha256": hashlib.sha256(
            prior_gold_path.read_bytes()
        ).hexdigest(),
        "baseline_dataset_sha256": hashlib.sha256(
            prior_dataset_path.read_bytes()
        ).hexdigest(),
    }
    return {
        name: encoded(value)
        for name, value in {
            "reference-gold.json": references,
            "development-gold.json": added,
            "combined-development-gold.json": combined,
            "dataset-with-r09.json": dataset.model_dump(mode="json"),
            "threshold-readiness.json": {
                "rules": readiness,
                "minimum_count_is_not_acceptance": True,
            },
            "label-summary.json": summary,
        }.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write == args.check:
        parser.error("选择 --write 或 --check")
    for name, data in payloads().items():
        if args.write:
            (BASE / name).write_bytes(data)
        elif (BASE / name).read_bytes() != data:
            raise ValueError(f"Gold 与原件、上下文或用户意见不一致：{name}")
    print(
        "R09 gold: 5 new positives; cumulative 69 (31 positive/38 negative); replay passed"
    )


if __name__ == "__main__":
    main()
