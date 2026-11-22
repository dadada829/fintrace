"""复算总方案的引用和标签计数；不调用供应商或数据库。"""

import hashlib
import json
import re
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLAN = ROOT / "docs/plans/2026-10-30-project-integrated-implementation-plan.md"
COUNTS = ROOT / (
    ".worktrees/p5-independent-20261029/docs/review/"
    "2026-10-29-p5-r09-zero-goodwill-labels-evidence/label-counts.json"
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = PLAN.read_text(encoding="utf-8")
    counts = json.loads(COUNTS.read_text(encoding="utf-8"))
    failures = []
    fields = ["positive", "negative", "positive_record_gap", "negative_record_gap"]
    totals = {field: sum(row[field] for row in counts) for field in fields}
    if len(counts) != 12 or len({row["rule"] for row in counts}) != 12:
        failures.append("归档规则数量或唯一性不符")
    for row in counts:
        match = re.search(
            rf"^\| {row['rule']} \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|",
            plan,
            re.MULTILINE,
        )
        if not match or list(map(int, match.groups())) != [row[f] for f in fields]:
            failures.append(f"标签表不符：{row['rule']}")
    expected_total = "| **合计** | " + " | ".join(
        f"**{totals[f]}**" for f in fields
    ) + " |"
    if expected_total not in plan:
        failures.append("标签合计不符")

    # Check every new-plan link and links added to existing navigation documents.
    texts = [(PLAN, plan)]
    current = None
    for line in (HERE / "own-changes.patch").read_text(encoding="utf-8").splitlines():
        if line.startswith("+++ after/"):
            current = ROOT / line[len("+++ after/"):]
        elif line.startswith("+") and not line.startswith("+++") and current:
            texts.append((current, line[1:]))
    links = set()
    output = HERE / "verification.json"
    for source, text in texts:
        for destination in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = destination.split("#", 1)[0]
            if not target or re.match(r"[a-zA-Z]+://", target):
                continue
            resolved = (source.parent / target).resolve()
            links.add((str(source.relative_to(ROOT)), destination))
            if resolved != output and not resolved.exists():
                failures.append(f"缺失链接：{source.relative_to(ROOT)} -> {destination}")

    changes = json.loads((HERE / "changes.json").read_text(encoding="utf-8"))
    for item in changes["files"]:
        path = ROOT / item["path"]
        if sha(path) != item["after_sha256"]:
            failures.append(f"变更清单摘要已过期：{item['path']}")
        if b"\r\r\n" in path.read_bytes():
            failures.append(f"重复回车：{item['path']}")
    result = {
        "date": "2026-10-30",
        "scope": "documentation_only; historical counts recomputed, no product tests",
        "plan_sha256": sha(PLAN),
        "label_source": str(COUNTS.relative_to(ROOT)).replace("\\", "/"),
        "label_source_sha256": sha(COUNTS),
        "rule_rows_checked": len(counts),
        "record_totals": totals,
        "development_records": totals["positive"] + totals["negative"],
        "independent_group_qualification_inferred": False,
        "local_link_pairs_checked": len(links),
        "document_hashes_checked": len(changes["files"]),
        "database_calls": 0,
        "model_calls": 0,
        "product_tests_run": False,
        "failures": failures,
        "passed": not failures,
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
