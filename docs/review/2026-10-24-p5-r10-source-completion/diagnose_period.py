"""用 Rubrik 主表的临时单页副本定位期间精度；派生副本不作生产输入。"""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_document  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", required=True)
    parser.parse_args()
    source = next(
        s
        for s in json.loads((BASE / "sources.json").read_bytes())
        if s["source_id"] == "rbrk-annual"
    )
    _, plan = inventory()
    if any(
        d.entity_key == source["entity_key"] and plan.index()[d.document_id].split == "holdout"
        for d in plan.roster.documents
    ):
        raise ValueError("保护主体禁止读取")
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("原件变化")
    with pymupdf.open(stream=raw, filetype="pdf") as original, pymupdf.open() as temporary:
        temporary.insert_pdf(original, from_page=83, to_page=83)
        single_page = temporary.tobytes()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止网络")):
        parsed = parse_document(single_page, filename="derived-page84-diagnostic.pdf")
        facts, _ = extract_facts(parsed.tables, parsed.blocks)
    result = {
        "source_sha256": source["sha256"],
        "original_pdf_page": 84,
        "diagnostic_only": True,
        "production_input": False,
        "pymupdf_version": pymupdf.VersionBind,
        "candidates": [
            {
                "metric": f.metric_code,
                "value": str(f.value),
                "period_start": str(f.period_start) if f.period_start else None,
                "period_end": str(f.period_end) if f.period_end else None,
                "period_precision": f.period_precision,
                "source_authority": f.source_authority,
            }
            for f in facts
            if f.metric_code in {"total_revenue", "cost_of_revenue", "gross_profit"}
        ],
        "implementation_sha256": runpy.run_path(str(BASE / "probe_native.py"))["bindings"](),
        "diagnostic_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "database_writes": 0,
        "model_send_attempts": 0,
    }
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    (BASE / "period-diagnosis.json").write_bytes(data)
    sys.stdout.write(data.decode())


if __name__ == "__main__":
    main()
