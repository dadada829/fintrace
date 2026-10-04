"""从已消费 SEC 原文封存 F-01 的标题、元数据与未经改写的表格片段。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.html_pass import extract_tables_and_blocks
from app.ingest.parser import _decode_html
from scripts.p2_gold_contract import load_manifest


class TableSlices(HTMLParser):
    """按生产解析器的 table ordinal 保留原始 HTML，不重建表格。"""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.offsets = [0]
        for line in html.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.stack: list[tuple[int, int]] = []
        self.spans: dict[int, tuple[int, int]] = {}
        self.ordinal = 0
        self.feed(html)
        self.close()

    def source_offset(self) -> int:
        line, col = self.getpos()
        return self.offsets[line - 1] + col

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.stack.append((self.ordinal, self.source_offset()))
            self.ordinal += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self.stack:
            ordinal, start = self.stack.pop()
            self.spans[ordinal] = start, self.source_offset() + len("</table>")


def segment(text: str) -> dict[str, str]:
    return {"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--consumed-run",
        type=Path,
        default=ROOT / "backend/var/p2-eval/p2-gold-v3-formal-acceptance-2/details.json",
    )
    args = parser.parse_args()
    manifest, digest = load_manifest(ROOT / "docs/reviews/p2-core-labels-v3/manifest.json")
    consumed = {
        d["document_id"]: d["sha256"]
        for d in json.loads(args.consumed_run.read_bytes())["documents"]
    }
    selected = {
        "jpm-2025": [(456, False), (328, True)],
        "tsla-2024": [(51, False)],
        "wmt-2025": [(81, False)],
        "jnj-2024": [],
    }
    cases = []
    for doc in manifest.documents:
        if doc.document_id not in selected:
            continue
        if consumed.get(doc.document_id) != doc.artifact.sha256:
            raise ValueError("只允许已封存生产运行消费过的原报告")
        html, _ = _decode_html(doc.artifact.read(ROOT))
        tables, blocks = extract_tables_and_blocks(html)
        slices = TableSlices(html)
        specs = selected[doc.document_id]
        if doc.document_id == "jnj-2024":
            title_index = next(
                i
                for i, b in enumerate(blocks)
                if (b.text or "").startswith(
                    "Johnson & Johnson and subsidiaries consolidated statements of earnings"
                )
            )
            ordinal = next(
                b.source_table_ordinal
                for b in blocks[title_index + 1 :]
                if b.source_table_ordinal is not None
            )
            specs = [(ordinal, True)]
        for ordinal, is_statement in specs:
            table = next(t for t in tables if t.ordinal == ordinal)
            block_index = next(i for i, b in enumerate(blocks) if b.source_table_ordinal == ordinal)
            title = blocks[block_index - 1].text
            start, end = slices.spans[ordinal]
            metadata = [
                m.group(0)
                for m in re.finditer(
                    r"<ix:nonNumeric\b[^>]*>.*?</ix:nonNumeric>", html, re.I | re.S
                )
                if "EntityRegistrantName" in m.group(0).split(">", 1)[0]
            ]
            references = {
                "unit": set(table.cell_unit_refs.values()),
                "context": set(table.cell_context_refs.values()),
            }
            for kind, identifiers in references.items():
                metadata.extend(
                    m.group(0)
                    for m in re.finditer(
                        rf'<xbrli:{kind}\s+id="([^"]+)"[^>]*>.*?</xbrli:{kind}>', html, re.I | re.S
                    )
                    if m[1] in identifiers
                )
            cases.append(
                {
                    "document_id": doc.document_id,
                    "artifact": doc.artifact.model_dump(),
                    "original_table_ordinal": ordinal,
                    "is_statement": is_statement,
                    "title": title,
                    "metadata": [segment(text) for text in metadata],
                    "table_html": segment(html[start:end]),
                }
            )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(
            json.dumps({"manifest_sha256": digest, "cases": cases}, ensure_ascii=False, indent=2)
            + "\n"
        )
    print(json.dumps({"captured": len(cases), "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
