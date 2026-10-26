"""检查固定周转案例的真实原生候选；不构造候选、不改原生字段。"""

# ruff: noqa: E402
from __future__ import annotations

import hashlib
import json
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-turnover-admission-20261025"
PRIOR = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结证据变化，禁止覆盖")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def main():
    frozen = json.loads((PRIOR / "input-manifest.json").read_bytes())
    summary = json.loads((PRIOR / "summary.json").read_bytes())
    for name, digest in summary["files_sha256"].items():
        if sha((PRIOR / name).read_bytes()) != digest:
            raise ValueError("前批复核证据摘要不符")
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    cases = json.loads((PRIOR / "candidates.json").read_bytes())
    references = []
    for case in cases:
        for role, cell in case["source_cells"].items():
            references.append(
                {
                    "case_id": case["case_id"],
                    "display_id": case["display_id"],
                    "role": role,
                    "metric_code": case["denominator_metric"]
                    if role.endswith("amount")
                    else "inventories"
                    if case["rule_code"] == "R08"
                    else "accounts_receivable_net",
                    "cell": cell,
                }
            )
    bindings = {
        p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
        for p in [
            *sorted((ROOT / "backend/app/ingest").glob("*.py")),
            *sorted((ROOT / "backend/app/facts").glob("*.py")),
        ]
    }
    write_new(BASE / "bindings.json", encoded(bindings))
    documents = []
    for source in frozen["sources"]:
        if source["entity_key"] in protected:
            raise ValueError("保护主体重合，不读取正文")
        raw = (ROOT / source["local_path"]).read_bytes()
        if len(raw) != source["bytes"] or sha(raw) != source["source_sha256"]:
            raise ValueError("原件变化")
        parsed = parse_document(raw, filename=source["source_id"] + ".htm")
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
        records = []
        for ref in references:
            cell = ref["cell"]
            if cell["source_sha256"] != source["source_sha256"]:
                continue
            at_cell = [
                f
                for f in facts
                if f.source_table_ordinal == cell["table_ordinal"]
                and tuple(f.source_cell or ()) == (cell["row"], cell["col"])
            ]
            exact = [
                f
                for f in at_cell
                if f.metric_code == ref["metric_code"]
                and str(f.value) == cell["value"]
                and f.source_authority == "statement"
                and str(f.scope) == "consolidated"
                and str(f.period_end) == cell["period"]["end"]
                and (str(f.period_start) if f.period_start else None) == cell["period"]["start"]
                and f.currency == "USD"
                and f.scale == 1_000_000
                and f.is_complete()
            ]
            records.append(
                {k: v for k, v in ref.items() if k != "cell"}
                | {
                    "expected_cell": cell,
                    "qualified": len(exact) == 1,
                    "candidates_at_coordinate": [asdict(f) for f in at_cell],
                    "candidate": asdict(exact[0]) if len(exact) == 1 else None,
                }
            )
        entry = {
            "source": source,
            "tables": len(parsed.tables),
            "blocks": len(parsed.blocks),
            "references": records,
        }
        documents.append(entry)
        write_new(
            PRIVATE / "native" / (source["source_id"] + ".json"),
            encoded([asdict(f) for f in facts]),
        )
    output = {
        "baseline_commit": "47db30a",
        "documents": documents,
        "originals": len(documents),
        "tables": sum(d["tables"] for d in documents),
        "reference_occurrences": sum(len(d["references"]) for d in documents),
        "qualified_occurrences": sum(r["qualified"] for d in documents for r in d["references"]),
        "protected_overlap": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
    }
    write_new(BASE / "native-preflight.json", encoded(output))
    sys.stdout.write(encoded({k: v for k, v in output.items() if k != "documents"}).decode())
    for document in documents:
        for ref in document["references"]:
            if not ref["qualified"]:
                sys.stdout.write(
                    encoded(
                        {
                            "missing": document["source"]["source_id"],
                            "case": ref["display_id"],
                            "role": ref["role"],
                            "at_cell": ref["candidates_at_coordinate"],
                        }
                    ).decode()
                )


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=ValueError("原生预检禁止网络")):
        main()
