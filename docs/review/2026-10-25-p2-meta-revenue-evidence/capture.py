"""Meta 真实原表及五份已曝光完整 HTML 的前后重放，不修改旧批次。"""

# ruff: noqa: E402

from __future__ import annotations

import argparse
import json
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def sha(raw):
    import hashlib

    return hashlib.sha256(raw).hexdigest()


def table_record(table):
    fields = (
        "grid",
        "title",
        "ordinal",
        "extractor",
        "statement_kind",
        "header_rows",
        "unit",
        "scale",
        "currency",
        "unit_source",
        "label_column",
        "source_authority",
    )
    record = {name: getattr(table, name) for name in fields}
    record["quality"] = asdict(table.quality)
    for name in ("cell_concepts", "cell_periods", "cell_currencies"):
        record[name] = [[*at, value] for at, value in getattr(table, name).items()]
    return record


def capture(case_id, fixtures):
    registry_path = ROOT / "docs/review/2026-10-24-p5-r09-counterclass-candidates/sources.json"
    source = next(s for s in json.loads(registry_path.read_bytes()) if s["id"] == case_id)
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    if source["cik"] in protected:
        raise ValueError("保护主体不得读取正文")
    raw = (ROOT / "backend/var/p5-r09-research-20261024" / source["file"]).read_bytes()
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("既有原件变化")
    parsed = parse_document(raw, filename=source["file"])
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    if fixtures and case_id == "N4":
        target = ROOT / "backend/tests/fixtures/p2/meta-html-revenue-v1/tables.json"
        if target.exists():
            raise ValueError("不覆盖原表夹具")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(
            encoded(
                {
                    "source": source,
                    "tables": [
                        table_record(t) for t in parsed.tables if t.ordinal in {9, 10, 26, 29, 64}
                    ],
                }
            )
        )
    return {
        "source": source,
        "tables": len(parsed.tables),
        "blocks": len(parsed.blocks),
        "facts": [asdict(f) for f in facts],
        "extraction_gaps": len(gaps),
        "warnings": parsed.warnings,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["before", "after"], required=True)
    args = parser.parse_args()
    output = BASE / args.phase
    output.mkdir(exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("已有完整原件结果，不覆盖")
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线重放禁止网络")):
        for case_id in ("N1", "N2", "N3", "N4", "N5"):
            value = capture(case_id, args.phase == "before")
            (output / f"{case_id}.json").write_bytes(encoded(value))
            sys.stdout.write(
                encoded(
                    {"case": case_id, "tables": value["tables"], "facts": len(value["facts"])}
                ).decode()
            )
    files = [
        *sorted((ROOT / "backend/app/facts").glob("*.py")),
        *sorted((ROOT / "backend/app/ingest").glob("*.py")),
    ]
    (output / "bindings.json").write_bytes(
        encoded({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in files})
    )


if __name__ == "__main__":
    main()
