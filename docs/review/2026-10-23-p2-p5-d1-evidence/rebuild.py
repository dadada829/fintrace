"""只读重算已曝光开发材料；--check 比对已封存台账，不访问数据库或供应商。"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import socket


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BASE = "docs/evaluation/p5/development-expansion-v3/"
REVIEW = "docs/review/2026-10-18-p5-development-expansion/"
INPUTS: dict[str, dict] = {}


def deny_network(*args, **kwargs):
    raise RuntimeError("D1 离线台账禁止网络连接")


socket.socket.connect = deny_network
socket.create_connection = deny_network


def read(path: str) -> bytes:
    raw = (ROOT / path).read_bytes()
    INPUTS[path] = {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return raw


def load(path: str):
    return json.loads(read(path).decode("utf-8-sig"))


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def canonical_sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def build() -> dict[str, bytes]:
    gold = load(BASE + "reviews/supplemental/round-001/combined-development-gold.json")
    old = load(BASE + "reviews/round-012/progress.json")
    expected = load(BASE + "reviews/supplemental/round-001/threshold-readiness.json")
    supplemental = load(BASE + "reviews/supplemental/round-001/summary.json")
    candidates = [json.loads(line) for line in read(BASE + "candidates.jsonl").decode().splitlines()]
    documents = load(BASE + "batches/r11-positive-audits-v1/dataset-with-audits.json")["documents"]
    audits = load(BASE + "batches/r11-positive-audits-v1/cases.json")
    exposures = load(BASE + "batches/r11-positive-audits-v1/exposure-exclusions.json")
    web = load(BASE + "batches/r11-positive-audits-v1/web-research-exposure.json")
    events = load(BASE + "batches/r12-policy-events-v1/event-dependencies.json")
    turnover = load(BASE + "batches/r07-r08-history-v1/summary.json")
    peers = load(BASE + "peer-comparability.json")
    coverage = load(REVIEW + "r12-coverage-v1/coverage.json")
    requirements = load(OUT.relative_to(ROOT).as_posix() + "/capability-worklist.json")
    plan = "docs/implementation/2026-10-23-p2-p5-completion-plan.md"
    read(plan)

    assert len({row["case_id"] for row in gold}) == len(gold)
    doc_hashes = {row["doc_id"]: row["file_sha256"] for row in documents}
    for row in gold:
        assert type(row["triggered"]) is bool
        assert row["review_actor"] == "user" and row["review_receipt_sha256"]
        assert row["source_sha256"] == doc_hashes[row["doc_id"]]
    rules = []
    for code in [f"R{i:02}" for i in range(1, 13)]:
        positive = sum(row["rule_code"] == code and row["triggered"] for row in gold)
        negative = sum(row["rule_code"] == code and not row["triggered"] for row in gold)
        rules.append({"rule_code": code, "positive": positive, "negative": negative,
                      "positive_quota_gap": max(0, 5-positive),
                      "negative_quota_gap": max(0, 5-negative),
                      "label_quota_ready": positive >= 5 and negative >= 5})
    assert rules == expected["rules"]
    assert len(candidates) == old["candidate_cases"] == 192
    assert len(gold) == supplemental["independent_gold_cases"] == 58
    assert sum(row["triggered"] for row in gold) == 20
    assert len(audits) == len({row["event_dependency_key"] for row in audits}) == 6
    assert all(row["split"] == "dev" and row["content_exposed"] for row in documents)
    assert all(not row["additional_independent_label_if_original_event_is_reviewed"] for row in events)
    assert len(web["records"]) == exposures["new_web_records"]
    assert all(not row["business_admitted"] for row in peers)
    assert len(documents) == 41 and len({row["family"] for row in documents}) == 38
    assert sum(bool(row.get("derived_from")) for row in documents) == 2
    assert len(exposures["exposed_entity_keys"]) == 37

    source_rows = []
    for source in coverage["sources"]:
        input_raw = read(source["inputs_path"])
        report_raw = read(source["report_path"])
        inputs, report = json.loads(input_raw), json.loads(report_raw)
        # 旧覆盖清单存规范化对象摘要；input-manifest 另存文件原字节摘要。
        assert canonical_sha(inputs) == source["inputs_sha256"]
        assert canonical_sha(report) == source["report_sha256"]
        facts = inputs["target"]["snapshot"]["facts"]
        counts = Counter(row["outcome"] for row in report["rules"])
        outcomes = {key: counts[key] for key in ["clear", "triggered", "unassessed"]}
        assert len(facts) == source["table_facts"] and outcomes == source["outcomes"]
        source_rows.append({"source_id": source["source_id"],
                            "target_development_report": source["target_development_report"],
                            "table_facts": len(facts), "outcomes": outcomes,
                            "admitted_disclosures": len(inputs["disclosures"]),
                            "admitted_peers": len(inputs["peers"]),
                            "target_profile_present": inputs["target_profile"] is not None,
                            "analysis_scope": inputs["target"]["snapshot"]["analysis"],
                            "unconfigured_thresholds": [key for key in (
                                "divergence_threshold", "receivable_days_increase",
                                "inventory_days_increase", "goodwill_equity_threshold",
                                "peer_iqr_multiplier") if inputs["policy"][key] is None],
                            "unassessed_reasons": dict(Counter(row["reason"] for row in report["rules"]
                                                                if row["outcome"] == "unassessed")),
                            "gaps": report["gaps"]})
    targets = [row for row in source_rows if row["target_development_report"]]
    assert len(targets) == 3 and sum(row["table_facts"] for row in targets) == 290
    assert dict(sum((Counter(row["outcomes"]) for row in targets), Counter())) == {
        "clear": 26, "triggered": 1, "unassessed": 69}
    assert all(len(row["unconfigured_thresholds"]) == 5 for row in targets)
    supplier = load("docs/evaluation/p3/hybrid-next-step-v1/supplier-check.json")
    # 代码与历史证据摘要绑定；不把历史测试成绩改写成当前候选实跑。
    for row in requirements["execution_mapping"]:
        for path in row["source_paths"] + row["historical_evidence_paths"]:
            read(path)
    read("docs/adr/0054-p4a-metered-retrieval.md")
    read("docs/implementation/2026-10-20-p3-hybrid-next-step.md")
    for path in ["docs/evaluation/p5/development-expansion-v3/reviews/verify.py",
                 "scripts/p5_record_positive_audit_review.py"]:
        read(path)
    for name in ["rebuild.py", "original-pool-verify.log", "supplemental-verify.log"]:
        read(OUT.relative_to(ROOT).as_posix() + "/" + name)

    inventory = {
        "schema_version": "p2-p5-d1-inventory-v1", "date_local": "2026-10-23",
        "plan_sha256": INPUTS[plan]["sha256"],
        "p6_t0_commit": "680f562", "production_enabled": False,
        "labels": {"independent_gold": len(gold), "positive": 20, "negative": 38,
                   "independently_reviewed_cases": supplemental["independently_reviewed_cases"],
                   "original_pool": {key: old[key] for key in [
                       "candidate_cases", "independently_reviewed_cases", "usable_rule_gold_cases",
                       "pending_review_cases", "pending_rule_gold_cases", "reviewed_cases_without_rule_gold"]},
                   "supplemental_gold": len(audits), "rules": rules,
                   "rules_meeting_minimum_count": sum(row["label_quota_ready"] for row in rules),
                   "positive_quota_gap": sum(row["positive_quota_gap"] for row in rules),
                   "negative_quota_gap": sum(row["negative_quota_gap"] for row in rules),
                   "thresholds_calibrated": False, "final_evaluation_gold_frozen": False,
                   "new_labels_created_this_run": 0},
        "exposure": {"consumed_local_files": len(documents),
                     "annual_filings": sum(not row.get("derived_from") for row in documents),
                     "embedded_images": sum(bool(row.get("derived_from")) for row in documents),
                     "report_families": len({row["family"] for row in documents}),
                     "excluded_entity_keys_in_latest_web_ledger": len(exposures["exposed_entity_keys"]),
                     "web_record_counts_not_added_to_file_count": {key: exposures[key] for key in [
                         "new_web_records", "index_metadata_only_records", "parent_web_records"]},
                     "unresolved_entity_dependencies": exposures["unresolved_entity_dependencies"],
                     "protected_subject_overlap": exposures["protected_subject_overlap"],
                     "p3_and_p5_holdout_sets_interchangeable": False,
                     "unseen_contents_read_this_run": 0},
        "event_dependencies": events,
        "turnover_source_gaps": {key: turnover[key] for key in [
            "total_turnover_reviewed_cases", "unassessed_turnover_cases", "unassessed_reasons",
            "total_assistant_reviewed_cases", "cases_without_any_review"]},
        "peer_candidates": peers, "sources": source_rows,
        "target_totals": {"table_facts": sum(row["table_facts"] for row in targets),
                          "rule_evaluations": sum(sum(row["outcomes"].values()) for row in targets),
                          "outcomes": dict(sum((Counter(row["outcomes"]) for row in targets), Counter())),
                          "admitted_disclosures": sum(row["admitted_disclosures"] for row in targets)},
        "new_supplemental_runtime_disclosures_admitted": supplemental["runtime_disclosures_admitted"],
        "supplier_last_archived_check": {key: supplier[key] for key in [
            "checked_at_utc", "original_thread_incoming_supplier_replies", "formal_billing_bound_verified"]},
        "supplier_inbox_refreshed_this_run": False,
        "capability_worklist": requirements,
        "model_send_attempts": 0, "new_external_messages": 0,
        "database_connections": 0, "runtime_inputs_modified": 0,
    }
    table = "\n".join(f"| {r['rule_code']} | {r['positive']} | {r['negative']} | "
                      f"{r['positive_quota_gap']} | {r['negative_quota_gap']} | "
                      f"{'达到最低计数' if r['label_quota_ready'] else '开放'} |" for r in rules)
    md = f"""# D1 离线台账（2026-10-23）

绑定推进方案 SHA-256：`{inventory['plan_sha256']}`。T0 见 P6 提交 `680f562`。

当前独立标签 **58 = 20 正 + 38 负**，独立复核案例 62；原 192 池仍为 56 已独立复核、
52 有规则标签、136 待独立复核、140 待规则标签。新增计入的是既有 P1～P6 的六个 R11
本人复核正例，本轮新建标签 0。旧 14 正/38 负快照保留；六个 R11 正例只补五个配额，
当前逐规则缺 **46 正、34 负**，**1/12** 达最低计数。计数达到不等于规则或阈值通过。

| 规则 | 正例 | 负例 | 缺正 | 缺负 | 状态 |
| --- | ---: | ---: | ---: | ---: | --- |
{table}

已曝光本地文件 {len(documents)}，其中 39 年报、2 嵌入图片，38 报告家族；最新网页曝光
账本 37 个排除主体键，另保留 CytoDyn/Trilogy Metals 两项未解析依赖。网页记录与索引条目
不能相加充当年报。N1/N3 与原池同事件关联保留，O5 不自动另计。P3/P5 未见集不互换。

三份目标输入共 290 表格事实，96 次规则评估：26 clear、1 triggered、69 unassessed；
五项阈值均未配置、业务同业均未准入。六个 R11 新标签尚未准入运行输入（新增准入 0），
不把它误写成既有运行披露总数为 0。逐来源完整期间、口径、缺口见 inventory.json。

R07/R08 既有周转核对 19 项、仍未评估 17 项：期间天数差 5、应收混合口径 3、缺余额 9；
22 项助手复核不能冒充本人标签。三组同业候选均未准入，期间、主体画像和政策门保留。

供应商归档最后检查为 {supplier['checked_at_utc']}，本轮未刷新收件箱，不能据旧快照断言今日无回复。
逐模型/端点 C1–C3、授权和现有 P4 实现映射见 capability-worklist.json；能力/费用硬界
仍未证明，最多两次接入探针也未新获付费许可。原 84 份重排的 ≤¥1 授权保留且不转用。

本轮供应商请求 0、外发消息 0、数据库连接 0、未见内容读取 0、运行输入改写 0。
既有工程矩阵只作历史证据映射，不宣称本轮重跑。阈值选择、M4/M5 和 P3/P4 整体退出均开放。

复跑：仓库根执行 `backend/.venv/Scripts/python.exe docs/review/2026-10-23-p2-p5-d1-evidence/rebuild.py --check`。
两份既有标签验证器的本轮输出见 original-pool-verify.log、supplemental-verify.log。
"""
    return {"inventory.json": encoded(inventory), "input-manifest.json": encoded({
        "files": sorted(INPUTS.values(), key=lambda row: row["path"])}), "README.md": md.encode("utf-8")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, raw in build().items():
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise SystemExit(f"台账与绑定输入不符：{name}")
        else:
            (OUT / name).write_bytes(raw)
    print("D1 台账核对通过；独立标签58（20正/38负），缺46正/34负，真实调用0。")
