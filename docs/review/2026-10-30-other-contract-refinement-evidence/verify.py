"""核对 other 技术细化的链接、冻结分母及关键实施边界；不执行产品验收。"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TARGET = ROOT / "docs/adr/0069-first-batch-note-evidence-contract.md"
PLAN = ROOT / "docs/plans/2026-10-28-other-table-facts-repair-proposal.md"
text = TARGET.read_text(encoding="utf-8")
links = []
for path in (TARGET, PLAN):
    for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
        if "://" in link or link.startswith("#"):
            continue
        destination = path.parent / link.split("#")[0]
        assert destination.exists(), (path, link)
        links.append({"document": path.relative_to(ROOT).as_posix(), "link": link})
inventory = json.loads((ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes())
counts = Counter(r["metric_code"] for d in inventory["documents"] for r in d["references"])
assert counts == {"property_plant_equipment": 6, "income_tax_expense": 9, "inventories": 2}
boundaries = ["rule + html_table + note", "无维度不能单独证明", "同值去重前",
              "facts-source-v3", "upload-facts-v2", "file_hash 唯一约束", "C0", "C1",
              "C2", "C3", "C4", "C5", "17/17", "WF-2", "不另设重复采纳关卡"]
for boundary in boundaries:
    assert boundary in text, boundary
result = {"kind": "documentation_verification_not_product_acceptance",
          "document_sha256": hashlib.sha256(TARGET.read_bytes()).hexdigest(),
          "references": dict(counts), "reference_cells": sum(counts.values()),
          "checked_links": len(links), "links": links, "checked_boundaries": len(boundaries),
          "product_tests_run": False, "database_calls": 0, "model_calls": 0}
(Path(__file__).parent / "verification-current.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "links"}, ensure_ascii=False))
