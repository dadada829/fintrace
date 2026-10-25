"""只读重放 Chevron/Berkshire 既有原件，冻结新版本的原生候选与阻断现场。"""

# 固定仓库路径后导入项目模块。
# ruff: noqa: E402

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = ROOT / "docs/review/2026-10-24-p5-r09-counterclass-candidates"
ORIGINALS = ROOT / "backend/var/p5-r09-research-20261024"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def capture(case_id):
    source = next(
        s for s in json.loads((PRIOR / "sources.json").read_bytes()) if s["id"] == case_id
    )
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    if source["cik"] in protected:
        raise ValueError("来源主体受保护，不得读取正文")
    raw = (ORIGINALS / source["file"]).read_bytes()
    if len(raw) != source["bytes"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("既有原件字节或摘要变化")
    parsed = parse_document(raw, filename=source["file"])
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    selected = [
        f
        for f in facts
        if f.metric_code in {"goodwill", "total_equity"}
        and str(f.period_end) == source["period_end"]
    ]
    relevant = {f.source_table_ordinal for f in selected}
    relevant.update(
        table.ordinal
        for table in parsed.tables
        if any(name == "Goodwill" for name in table.cell_concepts.values())
    )
    tables = []
    for table in parsed.tables:
        if table.ordinal not in relevant:
            continue
        index = next(
            (i for i, b in enumerate(parsed.blocks) if b.source_table_ordinal == table.ordinal),
            None,
        )
        tables.append(
            {
                "ordinal": table.ordinal,
                "title": table.title,
                "statement_kind": table.statement_kind,
                "authority": table.source_authority,
                "quality": asdict(table.quality),
                "header_rows": table.header_rows,
                "grid": table.grid,
                "cell_concepts": [[*at, concept] for at, concept in table.cell_concepts.items()],
                "nearby_blocks": [asdict(b) for b in parsed.blocks[max(0, index - 5) : index + 2]]
                if index is not None
                else [],
            }
        )
    return {
        "source": source,
        "tables": len(parsed.tables),
        "blocks": len(parsed.blocks),
        "fact_candidates": len(facts),
        "extraction_gaps": len(gaps),
        "current_r09_candidates": [asdict(f) for f in selected],
        "relevant_tables": tables,
        "warnings": parsed.warnings,
    }


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--phase", choices=["before", "after", "final", "controls"])
    modes.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures:
        target = ROOT / "backend/tests/fixtures/p2/r09-html-input-v1"
        target.mkdir(parents=True, exist_ok=True)
        for case_id, ordinals in (("N2", {156, 198}), ("N5", {34, 113})):
            native = json.loads((BASE / "before" / f"{case_id}.json").read_bytes())
            value = {
                "source": native["source"],
                "tables": [t for t in native["relevant_tables"] if t["ordinal"] in ordinals],
            }
            path = target / f"{case_id}.json"
            if path.exists():
                raise ValueError("已有夹具，不覆盖原现场")
            path.write_bytes(encoded(value))
        return
    output = BASE / args.phase
    output.mkdir(exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("已有现场证据，不覆盖")
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本轮仅限离线")):
        for case_id in ("N1", "N3", "N4") if args.phase == "controls" else ("N2", "N5"):
            value = capture(case_id)
            (output / f"{case_id}.json").write_bytes(encoded(value))
            sys.stdout.write(
                encoded(
                    {
                        "case_id": case_id,
                        "tables": value["tables"],
                        "candidates": [
                            (
                                f["metric_code"],
                                f["value"],
                                f["source_authority"],
                                f["source_table_ordinal"],
                            )
                            for f in value["current_r09_candidates"]
                        ],
                    }
                ).decode()
            )
    runtime = [
        *sorted((ROOT / "backend/app/ingest").glob("*.py")),
        *sorted((ROOT / "backend/app/facts").glob("*.py")),
    ]
    (output / "bindings.json").write_bytes(
        encoded(
            {
                p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in runtime
            }
        )
    )


if __name__ == "__main__":
    main()
