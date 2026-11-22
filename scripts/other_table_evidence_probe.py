"""ADR-0069 C0/C1：真实开发原件的来源采集与快照验证，不授予事实资格。"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_facts
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row


def main() -> None:
    plan = json.loads(
        (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
    )
    rows = []
    total_tables = candidates = 0
    documents = []
    for document in plan["documents"]:
        data = (ROOT / document["path"]).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != document["sha256"]:
            raise ValueError("原件摘要漂移")
        parsed = parse_html_filing(data)
        total_tables += len(parsed.tables)
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
        candidates += sum(c.source_authority != "note" for c in facts)
        snapshot, snapshot_hash = freeze_source(parsed)
        if restore_source(snapshot, snapshot_hash) != parsed:
            raise ValueError("新版快照往返不等价")
        documents.append(
            {
                "document_id": document["document_id"],
                "source_sha256": digest,
                "tables": len(parsed.tables),
                "candidates": len(facts),
                "snapshot_version": snapshot["version"],
                "snapshot_sha256": snapshot_hash,
            }
        )
        for ref in document["references"]:
            table = next(t for t in parsed.tables if t.ordinal == ref["table_ordinal"])
            evidence = table.inline_source_evidence
            if evidence is None or evidence.source_sha256 != digest:
                raise ValueError("源格证据缺失或错原件")
            bindings = evidence.cells.get((ref["row"], ref["col"]), [])
            if len(bindings) != 1:
                raise ValueError("参考格未取得唯一绑定")
            binding = bindings[0]
            attributes = dict(binding["attributes"])
            context_ref, unit_ref = attributes.get("contextref"), attributes.get("unitref")
            if (
                len(evidence.contexts.get(context_ref, [])) != 1
                or len(evidence.units.get(unit_ref, [])) != 1
            ):
                raise ValueError("参考格缺失唯一 context/unit")
            stored = build_table_row(table, table_id=uuid.UUID(int=1), doc_id=uuid.UUID(int=2))
            metadata = stored["extract_quality"]["inline_source_evidence"]
            if json.loads(json.dumps(metadata)) != metadata:
                raise ValueError("JSON 持久化形态不稳定")
            rows.append(
                {
                    "document_id": document["document_id"],
                    "reference": ref,
                    "source_sha256": digest,
                    "binding": binding,
                    "context": evidence.contexts[context_ref],
                    "unit": evidence.units[unit_ref],
                    "stored_cell_key": f"{ref['row']},{ref['col']}",
                    "stage": "raw_evidence_collected_not_business_qualified",
                }
            )
    if len(rows) != 17 or total_tables != 259 or candidates != 354:
        raise ValueError("冻结分母或主表候选基线发生差异")
    result = {
        "stage": "C0-C1",
        "documents": documents,
        "tables": total_tables,
        "baseline_fact_candidates": candidates,
        "reference_evidence_collected": len(rows),
        "note_fact_admission_enabled": True,
        "database_calls": 0,
        "model_calls": 0,
        "rows": rows,
    }
    output = (
        ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c1-source-evidence.json"
    )
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"rows", "documents"}}, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
