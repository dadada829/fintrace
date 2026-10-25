"""从已曝光完整原件捕获三份失败主表；不接触未见集或运行数据库。"""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-25-p5-r10-comparability-evidence"
source_tools = runpy.run_path(str(PRIOR / "probe_native.py"))


def table_snapshot(table):
    return {
        "grid": table.extract(),
        "rows": [list(row.cells) for row in table.rows],
        "bbox": list(table.bbox),
    }


def capture():
    sources = json.loads((PRIOR / "sources.json").read_bytes())
    amounts = json.loads((PRIOR / "financial-source-cells.json").read_bytes())
    cases = []
    for source in sources:
        if source["ticker"] == "RBRK":
            continue
        with pymupdf.open(stream=source_tools["read_source"](source), filetype="pdf") as doc:
            page = doc[source["statement_page"] - 1]
            strategies = {}
            for name, parameters in (
                ("lines", {"strategy": "lines"}),
                ("text", {"strategy": "text"}),
                ("aligned_text", {"strategy": "text", "min_words_vertical": 5}),
            ):
                finder = page.find_tables(**parameters)
                strategies[name] = [table_snapshot(t) for t in finder.tables]
            financial = next(a for a in amounts if a["ticker"] == source["ticker"])
            case = {
                "source": source,
                "page_dict": page.get_text("dict"),
                "words": page.get_text("words"),
                "page_text": page.get_text(),
                "strategies": strategies,
                "expected": financial["metrics"],
                "expected_scale": source["statement_scale"],
                "pymupdf_version": pymupdf.VersionBind,
            }
            if source["ticker"] == "OKTA":
                following = doc[source["statement_page"]]
                strategies = {}
                for name, parameters in (
                    ("lines", {"strategy": "lines"}),
                    ("text", {"strategy": "text"}),
                ):
                    finder = following.find_tables(**parameters)
                    strategies[name] = [table_snapshot(t) for t in finder.tables]
                case["following_page"] = {
                    "source": {**source, "statement_page": source["statement_page"] + 1},
                    "page_dict": following.get_text("dict"),
                    "words": following.get_text("words"),
                    "strategies": strategies,
                }
            cases.append(case)
    return cases


if __name__ == "__main__":
    output = ROOT / "backend/tests/fixtures/p2/pdf-text-alignment.json"
    output.write_bytes(source_tools["encoded"](capture()))
