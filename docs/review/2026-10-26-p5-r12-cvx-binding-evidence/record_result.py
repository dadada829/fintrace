"""核对本批冻结结果并生成阶段汇总；不写业务库或运行资格白名单。"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from bind import BASE, ROOT, bind, load, save, sha

if __name__ == "__main__":
    disclosure = bind()
    provenance = load(BASE / "receipt-provenance.json")
    for relative, digest in provenance["evidence_sha256"].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError(f"回执依据变化：{relative}")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib
    if tests["tests"] != "16" or any(
        tests[k] != "0" for k in ("failures", "errors", "skipped")
    ):
        raise ValueError("16 项检查未全部通过")
    gold_path = (
        ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    )
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线发生变化，不能沿用本批结论")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "c5af7c9",
            "status": "actual_source_and_prior_human_receipt_bound_service_registration_pending",
            "source_blocks_verified": 3,
            "distinct_covering_chunks": len(
                {
                    r["chunk_id"]
                    for r in load(BASE / "owner-readback.json")["source_records"]
                }
            ),
            "actual_windows_reviewers": 2,
            "readonly_environment_checks": 4,
            "disclosures_bound": 1,
            "review_receipts_bound": 1,
            "disclosure_sha256": disclosure.sha256,
            "review_receipt_sha256": disclosure.receipt.sha256,
            "human_actor": disclosure.receipt.actor,
            "technical_annotation_actor": disclosure.change_context.annotation_actor,
            "new_metadata_human_verified": False,
            "tests": {
                k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")
            },
            "development_gold": gold["development_gold"],
            "positive": gold["positive"],
            "negative": gold["negative"],
            "new_independent_judgments": 0,
            "new_gold": 0,
            "new_source_families": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "service_qualification_registered": False,
            "runtime_admitted": False,
            "pending": [
                "实际服务端资格白名单及完整 R12 冻结输入登记",
                "原生 R12 定向执行及输出证据验收",
            ],
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "evidence_sha256": {
                str(p.relative_to(BASE)).replace("\\", "/"): sha(p.read_bytes())
                for p in sorted(BASE.rglob("*"))
                if p.is_file()
                and p.suffix in {".py", ".json", ".xml", ".ps1"}
                and p.name != "summary.json"
            },
        },
    )
    print("16 项通过；3 原块、2 覆盖切片、1 披露及 1 回执绑定完成；Gold 74 不变")
