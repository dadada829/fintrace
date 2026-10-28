"""登记完整等价日期候选，显式对齐本批真实收入角色。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.inputs import DiligenceInputs
from scripts.p5_register_publication_candidate import run

PARENT = ROOT / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence"
BASE = PARENT / "registered-candidate"


def prepare():
    data = json.loads((PARENT / "inputs.json").read_bytes())
    snapshots = [data["target"], *[p["snapshot"] for p in data["peers"]]]
    roles = []
    for artifact in snapshots:
        for period in artifact["snapshot"]["analysis"]["periods"]:
            facts = [
                f
                for f in artifact["snapshot"]["facts"]
                if f["period"] == period and f["metric_code"] == "total_revenue"
            ]
            if len(facts) != 1:
                raise ValueError("合并收入角色不是唯一真实事实")
            roles.append(
                {
                    "entity_id": artifact["snapshot"]["analysis"]["entity_id"],
                    "fact_id": facts[0]["fact_id"],
                    "source_file_sha256": facts[0]["source"]["file_sha256"],
                    "metric": "total_revenue",
                }
            )
    old = data["policy"]["revenue_metric"]
    data["policy"]["revenue_metric"] = "total_revenue"
    value = DiligenceInputs.model_validate(data)
    role_binding = {
        "previous_fixture_role": old,
        "native_role": "total_revenue",
        "facts": roles,
        "scope": "source_role_alignment_no_financial_value_or_statistics_change",
    }
    summary = {
        "input_sha256": value.sha256,
        "known_primary_dates": 4,
        "runtime_profile_gaps": len(value.profile_gaps()),
        "crwd_complete_review_preserved": True,
        "okta_complete_review_created": False,
        "registered": False,
        "new_gold": 0,
        "model_calls": 0,
    }
    BASE.mkdir(exist_ok=True)
    evidence = json.loads((PARENT / "evidence-content.json").read_bytes())
    for name, content in (
        ("inputs.json", value.model_dump(mode="json")),
        ("evidence-content.json", evidence),
        ("summary.json", summary),
        ("revenue-role-binding.json", role_binding),
    ):
        raw = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        path = BASE / name
        if path.exists() and path.read_text(encoding="utf-8") != raw:
            raise ValueError("不得覆盖收入角色后继候选")
        path.write_text(raw, encoding="utf-8")
    print(json.dumps(summary))
    return value.target_profile.receipt.sha256


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", action="store_true")
    options = parser.parse_args()
    receipt = prepare()
    if options.register:
        asyncio.run(run(base=BASE, approved_review_hashes=frozenset((receipt,))))
