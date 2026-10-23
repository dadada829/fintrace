"""依据本轮整组实际答复保存独立开发标签；重放来源，不改旧池、阈值或运行输入。"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PACKET = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1"
BASE = ROOT / "docs/evaluation/p5/development-expansion-v3"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def deny(*args, **kwargs):
    raise RuntimeError("独立开发标签重放禁止网络连接")


socket.socket.connect = deny
socket.create_connection = deny

from app.diligence.evaluation import RuleGold


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build():
    module = runpy.run_path(str(PACKET / "prepare.py"), run_name="balance_scope_source_replay")
    generated = module["make"]()
    for name, raw in generated.items():
        if (PACKET / name).read_bytes() != raw:
            raise ValueError("本人审阅展示与实际来源重放不符：" + name)
    cases = json.loads(generated["cases.json"])
    dataset = json.loads(generated["dataset-with-scope.json"])
    by_hash = {d["file_sha256"]: d for d in dataset["documents"]}
    baseline_path = BASE / "reviews/supplemental/round-001/combined-development-gold.json"
    baseline = json.loads(baseline_path.read_bytes())
    if len(baseline) != 58:
        raise ValueError("本轮58标签基线变化，不能沿用旧整组答复范围")
    original = {c["case_id"]: c for c in map(json.loads, (BASE / "candidates.jsonl").read_bytes().splitlines())}
    old_progress = json.loads((BASE / "reviews/round-012/progress.json").read_bytes())
    reviewed_ids = set()
    for name in old_progress["included_rounds"]:
        rows = json.loads((BASE / "reviews" / name / "review.json").read_bytes())
        for row in rows if isinstance(rows, list) else [rows]:
            reviewed_ids.add(row["case_id"])

    # 用户明确在列出S1～S7的单一问题下整组回答，不推及旧批次或未展示事件。
    raw_response = {
        "question_reference": "call_09c9698429b44380a4f46b9d84140301:0",
        "exact_answer": "一致 值得提醒",
        "question_scope": "S1～S7；原文/口径及相应R09/R08/R07提醒判断",
        "displayed_case_ids": [c["case_id"] for c in cases],
        "date_local": "2026-10-23", "review_actor": "user",
        "additional_reason": None,
        "packet_cases_sha256": sha(generated["cases.json"]),
        "packet_page_sha256": sha(generated["review.html"]),
    }
    records = []
    for c in cases:
        if c["case_id"] in original and original[c["case_id"]]["source_sha256"] != c["source_sha256"]:
            raise ValueError("原池案例来源身份发生改变")
        if c["case_id"] in reviewed_ids:
            raise ValueError("本轮不得重新记录既有独立意见案例")
        doc = by_hash[c["source_sha256"]]
        # 所有用于计算的辅助文件也必须属于同一个已曝光开发登记。
        supporting_hashes = set()
        def visit(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in {"source_sha256", "file_sha256"} and isinstance(child, str):
                        if child not in by_hash:
                            raise ValueError("辅助来源未进入本轮开发消费登记")
                        supporting_hashes.add(child)
                    visit(child)
            elif isinstance(value, list):
                for child in value:
                    visit(child)
        visit(c)
        admissible_direction = not (c["rule_code"] in {"R07", "R08"} and
                                    module["Decimal"](c["days_increase"]) <= 0)
        records.append({
            "schema_version": "p5-independent-development-review-v1",
            "case_id": c["case_id"], "display_id": c["display_id"], "doc_id": doc["doc_id"],
            "source_sha256": c["source_sha256"], "rule_code": c["rule_code"], "period": c["period"],
            "annotation_actor": "codex-candidate-preparation", "review_actor": "user",
            "date_local": "2026-10-23", "responses": [raw_response],
            "source_consistency": "consistent", "period_scope_consistency": "accepted_by_user",
            "notice_judgment": "worthy_of_separate_notice", "additional_reason": None,
            "review_label": True if admissible_direction else None,
            "disposition": "independently_reviewed_development_positive" if admissible_direction
            else "notice_outside_current_r07_direction",
            "packet_case_sha256": sha(jb(c)), "packet_cases_sha256": sha(generated["cases.json"]),
            "display_page_sha256": sha(generated["review.html"]),
            "supporting_doc_ids": sorted(by_hash[h]["doc_id"] for h in supporting_hashes),
            "supporting_source_sha256": sorted(supporting_hashes),
            "original_pool_case_reference": c["case_id"] if c["case_id"] in original else None,
            "family_dependency": c["family_dependency"],
            "event_dependency_key": c["event_dependency_key"],
            "precision_limitation": c.get("precision_limitation"),
            "runtime_input_admitted": False, "thresholds_calibrated": False,
        })
    review_raw = jb(records)
    golds = [RuleGold.model_validate({
        "case_id": r["case_id"], "doc_id": r["doc_id"], "rule_code": r["rule_code"],
        "triggered": True, "source_sha256": r["source_sha256"],
        "annotation_actor": r["annotation_actor"], "review_actor": r["review_actor"],
        "review_receipt_sha256": sha(review_raw), "kind": "real_financial"
    }).model_dump(mode="json") for r in records if r["review_label"] is True]
    if len(golds) != 6 or [r["display_id"] for r in records if r["review_label"] is None] != ["S7"]:
        raise ValueError("本轮方向资格必须为六正例及一项保留意见")
    combined = [RuleGold.model_validate(row).model_dump(mode="json") for row in [*baseline, *golds]]
    if len({g["case_id"] for g in combined}) != len(combined):
        raise ValueError("同一原池/补充案例不得重复计入参考标签")
    counts = Counter((g["rule_code"], g["triggered"]) for g in combined)
    rules = [{"rule_code": f"R{i:02}", "positive": counts[(f"R{i:02}", True)],
              "negative": counts[(f"R{i:02}", False)],
              "positive_quota_gap": max(0, 5-counts[(f"R{i:02}", True)]),
              "negative_quota_gap": max(0, 5-counts[(f"R{i:02}", False)]),
              "minimum_count_ready": counts[(f"R{i:02}", True)] >= 5 and counts[(f"R{i:02}", False)] >= 5}
             for i in range(1, 13)]
    new_original = {r["case_id"] for r in records if r["case_id"] in original}
    usable_original = {g["case_id"] for g in combined if g["case_id"] in original}
    summary = {
        "date_local": "2026-10-23", "new_independent_notice_records": len(records),
        "new_positive_gold": len(golds), "new_negative_gold": 0,
        "new_reviewed_without_rule_gold": 1, "independent_gold": len(combined),
        "positive_gold": sum(g["triggered"] for g in combined),
        "negative_gold": sum(not g["triggered"] for g in combined),
        "positive_quota_gap": sum(r["positive_quota_gap"] for r in rules),
        "negative_quota_gap": sum(r["negative_quota_gap"] for r in rules),
        "rules_meeting_minimum_count": sum(r["minimum_count_ready"] for r in rules),
        "original_pool": {"cases": len(original),
                          "independently_reviewed": len(reviewed_ids | new_original),
                          "usable_rule_gold": len(usable_original),
                          "pending_independent_review": len(original)-len(reviewed_ids | new_original),
                          "pending_rule_gold": len(original)-len(usable_original)},
        "new_original_pool_gold": sum(g["case_id"] in original for g in golds),
        "new_supplemental_gold": sum(g["case_id"] not in original for g in golds),
        "original_pool_snapshot_modified": False, "runtime_inputs_modified": 0,
        "consumed_files": len(dataset["documents"]), "report_families": len({d["family"] for d in dataset["documents"]}),
        "model_sends": 0, "database_connections": 0, "unseen_contents_read": 0,
        "thresholds_calibrated": False, "final_evaluation_gold_frozen": False,
        "runtime_r07_r08_gap_cases_still_open": 17,
        "prior_d2_notice_only_cases_excluded_from_gold": 5,
    }
    assert (summary["independent_gold"], summary["positive_gold"], summary["negative_gold"]) == (64, 26, 38)
    assert (summary["positive_quota_gap"], summary["negative_quota_gap"]) == (42, 34)
    assert summary["original_pool"] == {"cases": 192, "independently_reviewed": 59,
                                       "usable_rule_gold": 54, "pending_independent_review": 133,
                                       "pending_rule_gold": 138}
    coverage_path = BASE / "batches/r07-r08-history-v1/coverage.json"
    gap_rows = []
    for row in json.loads(coverage_path.read_bytes()):
        if row["status"] != "unassessed":
            continue
        match = next((c for c in cases if c["case_id"] == row["case_id"] and c["rule_code"] == "R07"), None)
        gap_rows.append({"case_id": row["case_id"], "historical_reason": row["reason"],
                         "annotation_scope_evidence_found": match is not None,
                         "followup_display_id": match["display_id"] if match else None,
                         "current_runtime_status": "unassessed",
                         "remaining_gate": "客户应收分项已定位；仍需合格事实生产、段落金额/指标选择的显式准入，不伪造表格身份。"
                         if match else "原期间/余额资格门保持；不得年化放宽、缺失补零或改用不合格余额。"})
    assert len(gap_rows) == 17 and sum(r["annotation_scope_evidence_found"] for r in gap_rows) == 3
    table = "\n".join(f"| {r['rule_code']} | {r['positive']} | {r['negative']} | {r['positive_quota_gap']} | {r['negative_quota_gap']} |"
                      for r in rules)
    markdown = f"""# 七项余额/口径复核结果（2026-10-23）

本人在明确列出 S1～S7 的问题下整组回答“**一致 值得提醒**”。原话、原展示摘要和全部
辅助来源已逐案绑定；未提供逐项理由，reason 保持为空。S1～S6 新增 **6 个独立开发正例**：
R09 两个、R08 两个、R07 两个；S7 天数下降，保留本人提醒意见，不投射为当前单向 R07 正例。

累计可用独立规则标签 **64 = 26 正 + 38 负**。逐规则缺 **42 正、34 负**，**1/12** 达最低计数。
R09 新正例不抵扣其负例缺口；最低计数不等于阈值或质量验收通过。

| 规则 | 正例 | 负例 | 缺正 | 缺负 |
| --- | ---: | ---: | ---: | ---: |
{table}

原192池后继统计为 **59** 项已独立复核、**54** 项可用规则标签，**133** 项待独立复核、
**138** 项待规则标签。本轮三项R07仍使用原case_id及主文档身份，并保存附注辅助文件完整依赖，
不新增三个独立案例。旧56/52及D1的58标签快照保持原样。
本轮另四条补充Gold为两个Tesla时点和两个库存候选；同源/相邻期间依赖保留。

来源消费后继为 **42 文件、39 家族**；新增P5登记的Tesla原件原属已曝光P3 Train，
不变更P3 split、不充未见集。本人意见和Gold不自动准入运行输入：Amazon客户应收来自
段落而非表格，保留0.1十亿美元精度；17项R07/R08运行缺口仍开放。
新增运行输入、模型发送、数据库连接、未见读取均为 **0**。阈值未选，正式Gold未冻结。

证据：review.json 为逐案实际意见，development-gold.json 为本轮六条，
combined-development-gold.json 为64条后继；不改旧池或旧报告。全部Gold经既有RuleGold契约验证。

复跑：仓库根 `backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-balance-scope-evidence/record.py --check`。
"""
    return {"review.json": review_raw, "development-gold.json": jb(golds),
            "combined-development-gold.json": jb(combined),
            "threshold-readiness.json": jb({"rules": rules, "minimum_count_is_not_acceptance": True}),
            "summary.json": jb(summary), "README.md": markdown.encode("utf-8"),
            "gap-disposition.json": jb({"historical_coverage_sha256": sha(coverage_path.read_bytes()),
                                        "source_scope_evidence_found": 3, "runtime_gaps_still_open": 17,
                                        "cases": gap_rows}),
            "receipt-binding.json": jb({"baseline_path": baseline_path.relative_to(ROOT).as_posix(),
                                         "baseline_sha256": sha(baseline_path.read_bytes()),
                                         "packet_files": {n: sha(raw) for n, raw in generated.items()},
                                         "record_script_sha256": sha(Path(__file__).read_bytes())})}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    for name, raw in build().items():
        path = OUT / name
        if args.check:
            if path.read_bytes() != raw:
                raise ValueError("独立意见/标签/来源与封存不符：" + name)
        else:
            if path.exists() and path.read_bytes() != raw:
                raise ValueError("禁止覆盖不同意见快照：" + name)
            path.write_bytes(raw)
    print("来源与本人意见重放通过：新增六个正例，累计64=26正/38负，缺42正/34负；运行输入改写0。")
