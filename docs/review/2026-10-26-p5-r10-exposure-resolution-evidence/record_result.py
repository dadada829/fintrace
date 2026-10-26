"""汇总旁及实体解析和未见资格阻断，不改写历史密封文件。"""
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve import BASE, PARENT, ROOT, build, load, save, sha

if __name__ == "__main__":
    result, exclusions = build()
    if result != load(BASE / "resolution.json") or exclusions != load(
        BASE / "exposure-exclusions.json"
    ):
        raise ValueError("实体解析结果变化")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "5" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("5 检查未全部通过")
    dataset_path = (
        ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
    )
    documents = load(dataset_path)["documents"]
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "fbd80d8",
            "status": "incidental_entities_resolved_protected_overlap_excluded_from_future_unseen",
            "resolved_entities": len(result["resolved"]),
            "unresolved_new_names": len(result["unresolved"]),
            "new_entity_exclusions": len(
                set(exclusions["exposed_entity_keys"]) - set(load(PARENT)["exposed_entity_keys"])
            ),
            "protected_overlap_entity_keys": result["protected_overlap"],
            "protected_overlap_count": len(result["protected_overlap"]),
            "new_full_bodies_opened": 0,
            "new_downloads": 0,
            "sealed_roster_modified": False,
            "unseen_report_qualification_complete": False,
            "local_hashed_original_files": len(documents),
            "local_report_families": len({d["family"] for d in documents}),
            "dataset_sha256": sha(dataset_path.read_bytes()),
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "new_gold": 0,
            "runtime_profiles_created": 0,
            "economic_groups_verified": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "remaining": [
                "最终控制来源：四个SEC代理地址和CRWD官网PDF已各一次403，不自动重试",
                "完整画像可得性及整体复核",
                "正式未见评测角色处理保护主体曝光，旧名册不可直接视为全体未见",
            ],
            "evidence_sha256": {
                p.name: sha(p.read_bytes())
                for p in sorted(BASE.iterdir())
                if p.is_file()
                and p.suffix in {".py", ".json", ".xml", ".md"}
                and p.name != "summary.json"
            },
        },
    )
    print("10实体解析、5名称继续排除；保护交集1主体；5检查通过，无网络或保护正文访问")
