"""完整抽取与权威排序预检；不能代替持久写入验收。"""

import json
import sys
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.authority import candidate_order_key
from app.facts.extractor import extract_facts
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing


def main():
    output = BASE / "preflight-fixed-20261101.json"
    assert not output.exists()
    code = producer_digest()
    plan = json.loads((BASE / "database-fixed-20261101/documents.json").read_bytes())
    keys = (
        "metric_code",
        "period_type",
        "period_start",
        "period_end",
        "scope",
        "unit",
        "scale",
        "currency",
    )
    checked, issues = 0, []
    for source in plan["documents"]:
        if not any(ref["expected_qualified"] for ref in source["references"]):
            continue
        parsed = parse_html_filing((ROOT / source["path"]).read_bytes())
        candidates, _ = extract_facts(parsed.tables, parsed.blocks)
        complete = [c for c in candidates if c.is_complete()]
        for ref in source["references"]:
            if not ref["expected_qualified"]:
                continue
            checked += 1
            note = next(
                (
                    c
                    for c in complete
                    if c.source_table_ordinal == ref["table_ordinal"]
                    and c.source_cell == (ref["row"], ref["col"])
                ),
                None,
            )
            if note is None:
                issues.append(
                    {
                        "source": source["document_id"],
                        "reference": ref,
                        "reason": "missing",
                    }
                )
                continue
            group = [c for c in complete if all(getattr(c, k) == getattr(note, k) for k in keys)]
            active = min(group, key=candidate_order_key)
            if active.value != Decimal(ref["value"]):
                issues.append(
                    {
                        "source": source["document_id"],
                        "reference": ref,
                        "reason": "ranked_value",
                        "actual": str(active.value),
                        "cell": [active.source_table_ordinal, *active.source_cell],
                    }
                )
    assert code == producer_digest()
    output.write_text(
        json.dumps(
            {
                "app_sha256": code,
                "checked": checked,
                "issues": issues,
                "replaces_database_gate": False,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    print({"checked": checked, "issues": len(issues)})
    assert not issues


if __name__ == "__main__":
    main()
