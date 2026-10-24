"""显式运行 Rubrik 原始 PDF 的现有解析/抽取探针；不写数据库或修改事实。"""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_document  # noqa: E402


def bindings():
    paths = sorted((ROOT / "backend/app/ingest").glob("*.py")) + sorted(
        (ROOT / "backend/app/facts").glob("*.py")
    )
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [*paths, BASE / "probe_native.py"]
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, action="store_true")
    parser.parse_args()
    sources = json.loads((BASE / "sources.json").read_bytes())
    source = next(s for s in sources if s["source_id"] == "rbrk-annual")
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if source["entity_key"] in protected:
        raise ValueError("保护主体禁止读取")
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("来源路径越界")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("来源漂移")
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止网络")):
        parsed = parse_document(raw, filename=path.name)
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
    metrics = {"total_revenue", "cost_of_revenue", "gross_profit"}
    selected = [f for f in facts if f.metric_code in metrics]
    exact = [
        f
        for f in selected
        if str(f.period_start) == "2025-02-01" and str(f.period_end) == "2026-01-31"
    ]
    result = {
        "source_sha256": source["sha256"],
        "tables": len(parsed.tables),
        "parser_warnings": list(parsed.warnings),
        "statement_kind_counts": dict(
            sorted(Counter(str(t.statement_kind) for t in parsed.tables).items())
        ),
        "three_metrics_all_periods": dict(sorted(Counter(f.metric_code for f in selected).items())),
        "three_metrics_exact_annual_candidates": len(exact),
        "implementation_sha256": bindings(),
        "database_writes": 0,
        "model_send_attempts": 0,
    }
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    (BASE / "native-probe.json").write_bytes(data)
    sys.stdout.write(data.decode())


if __name__ == "__main__":
    main()
