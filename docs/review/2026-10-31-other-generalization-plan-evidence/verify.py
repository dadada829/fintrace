"""核对方案引用、原稿完整性和历史分母；不执行产品验收。"""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
manifest = json.loads((HERE / "before-manifest.json").read_bytes())


def links(text):
    return {
        item for item in re.findall(r"\]\(([^)]+)\)", text)
        if not item.startswith("#") and "://" not in item
    }


checked = []
documents = []
for entry in manifest:
    relative = entry["path"]
    target = ROOT / relative
    before = HERE / "before" / relative
    assert hashlib.sha256(before.read_bytes()).hexdigest() == entry["sha256"], relative
    current = target.read_text(encoding="utf-8")
    assert sum(line.startswith("```") for line in current.splitlines()) % 2 == 0, relative
    assert all(line == line.rstrip() for line in current.splitlines()), relative
    # 核心方案全量检查；大型进度索引只检查本次新增引用。
    selected = links(current)
    if relative in {"TODO.md", "docs/adr/README.md", "docs/implementation/README.md", "docs/review/README.md"}:
        selected -= links(before.read_text(encoding="utf-8"))
    for link in sorted(selected):
        destination = target.parent / unquote(link.split("#")[0])
        assert destination.exists(), (relative, link)
        checked.append({"document": relative, "link": link})
    documents.append({"path": relative, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})

inventory = json.loads((ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes())
counts = Counter(row["metric_code"] for doc in inventory["documents"] for row in doc["references"])
assert counts == {"property_plant_equipment": 6, "income_tax_expense": 9, "inventories": 2}
evidence = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence"
c4 = json.loads((evidence / "c4/summary.json").read_bytes())
apple = json.loads((evidence / "wf2/result.json").read_bytes())
assert c4["app_sha256"] == apple["app_sha256"]
assert c4["reference_qualified"] == 17 and c4["reference_duplicates"] == 17
assert c4["natural_new_active_from_notes"] == 0
assert (apple["qualified"], apple["expected_reference_cells"], apple["missing"]) == (0, 5, 5)
assert not apple["inventory_coverage"]
result = {
    "kind": "documentation_verification_not_product_acceptance",
    "documents": documents,
    "preserved_snapshots": len(manifest),
    "checked_links": len(checked),
    "links": checked,
    "historical_development_references": dict(counts),
    "historical_apple_qualified": apple["qualified"],
    "historical_apple_expected": apple["expected_reference_cells"],
    "historical_app_sha256": c4["app_sha256"],
    "product_tests_run": False,
    "database_calls": 0,
    "model_calls": 0,
}
(HERE / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k not in {"documents", "links"}}, ensure_ascii=False))
