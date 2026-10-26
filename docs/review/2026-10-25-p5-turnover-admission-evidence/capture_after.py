"""完整十原件对照：只允许 Oracle 真实收入主表来源等级恢复，不补候选。"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native import BASE, PRIVATE, ROOT, encoded, sha, write_new

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document


def main():
    before = json.loads((BASE / "native-preflight.json").read_bytes())
    changes, documents = [], []
    for record in before["documents"]:
        source = record["source"]
        raw = (ROOT / source["local_path"]).read_bytes()
        if sha(raw) != source["source_sha256"] or len(raw) != source["bytes"]:
            raise ValueError("原件摘要变化")
        parsed = parse_document(raw, filename=source["source_id"] + ".htm")
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
        after = json.loads(encoded([asdict(f) for f in facts]))
        old = json.loads((PRIVATE / "native" / (source["source_id"] + ".json")).read_bytes())
        if (
            len(old) != len(after)
            or len(parsed.tables) != record["tables"]
            or len(parsed.blocks) != record["blocks"]
        ):
            raise ValueError("候选或表格、块分母改变")
        for left, right in zip(old, after, strict=True):
            if left == right:
                continue
            if (
                (left | {"source_authority": right["source_authority"]}) != right
                or (left["source_authority"], right["source_authority"]) != ("unknown", "statement")
                or source["source_id"] not in {"orcl-2023", "orcl-2024"}
            ):
                raise ValueError("出现来源等级以外的候选变化")
            changes.append(
                {
                    "source_id": source["source_id"],
                    "table": right["source_table_ordinal"],
                    "metric": right["metric_code"],
                    "period_end": right["period_end"],
                    "cell": right["source_cell"],
                    "old": left["source_authority"],
                    "new": right["source_authority"],
                }
            )
        refs = []
        for ref in record["references"]:
            cell = ref["expected_cell"]
            eligible = [
                f
                for f in after
                if f["metric_code"] == ref["metric_code"]
                and f["source_table_ordinal"] == cell["table_ordinal"]
                and f["source_cell"] == [cell["row"], cell["col"]]
                and f["value"] == cell["value"]
                and f["period_start"] == cell["period"]["start"]
                and f["period_end"] == cell["period"]["end"]
                and f["currency"] == "USD"
                and f["scale"] == 1_000_000
                and f["scope"] == "consolidated"
                and f["source_authority"] == "statement"
                and f["period_precision"] == "exact"
            ]
            if len(eligible) != 1:
                raise ValueError("准入前完整源格候选仍不唯一")
            refs.append(
                {
                    k: v
                    for k, v in ref.items()
                    if k not in {"qualified", "candidates_at_coordinate", "candidate"}
                }
                | {"candidate": eligible[0]}
            )
        documents.append(
            {
                "source": source,
                "tables": len(parsed.tables),
                "candidate_count": len(after),
                "references": refs,
            }
        )
        write_new(PRIVATE / "after" / (source["source_id"] + ".json"), encoded(after))
    write_new(
        BASE / "oracle-after.json",
        encoded(
            {
                "baseline_commit": "47db30a",
                "originals": len(documents),
                "tables": sum(d["tables"] for d in documents),
                "reference_occurrences": sum(len(d["references"]) for d in documents),
                "qualified_occurrences": 26,
                "new_candidates": 0,
                "removed_candidates": 0,
                "authority_changes": changes,
                "documents": documents,
                "database_writes": 0,
                "model_send_attempts": 0,
            }
        ),
    )
    write_new(
        BASE / "oracle-product-binding.json",
        encoded(
            {
                "backend/app/facts/authority.py": sha(
                    (ROOT / "backend/app/facts/authority.py").read_bytes()
                )
            }
        ),
    )
    sys.stdout.write(
        encoded(
            {"qualified": 26, "originals": len(documents), "authority_changes": len(changes)}
        ).decode()
    )


if __name__ == "__main__":
    main()
