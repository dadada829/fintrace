"""复用已签收Lottery后继原件，冻结实际解析区段；不创建运行Doc ID。"""

import gzip
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ingest.parser import parse_document

BASE = ROOT / "docs/review/2026-10-29-p5-r11-lottery-fy2023-review"
SOURCE = ROOT / "docs/review/2026-10-28-p5-r11-lottery-source-evidence"


def main():
    decision = json.loads((BASE / "user-decision.json").read_bytes())
    if (
        hashlib.sha256((BASE / "review.md").read_bytes()).hexdigest()
        != decision["review_card_sha256"]
    ):
        raise ValueError("已签收复核卡字节变化")
    raw = gzip.decompress((SOURCE / "annual-fy2023.html.gz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != decision["source_sha256"]:
        raise ValueError("正式原件身份变化")
    parsed = parse_document(raw, filename="lottery-fy2023.html")
    blocks = parsed.blocks
    start = 798
    end = 814
    if blocks[start].text != "Report of Independent Registered Public Accounting Firm":
        raise ValueError("完整报告起点变化")
    if (
        blocks[end].text != "LOTTERY.COM INC."
        or blocks[end + 1].text != "CONSOLIDATED BALANCE SHEETS"
    ):
        raise ValueError("完整报告下一边界变化")
    report = "\n".join(b.text or "" for b in blocks[start:end])
    if "except for the effects" not in report or "Going Concern" not in report:
        raise ValueError("意见或完整上下文丢失")
    ordinals = {b.source_table_ordinal for b in blocks[start:end]}
    tables = [
        {"ordinal": t.ordinal, "grid": t.grid, "title": t.title}
        for t in parsed.tables
        if t.ordinal in ordinals
    ]
    value = {
        "source_sha256": decision["source_sha256"],
        "review_card_sha256": decision["review_card_sha256"],
        "decision_sha256": hashlib.sha256((BASE / "user-decision.json").read_bytes()).hexdigest(),
        "start_block": start,
        "end_exclusive": end,
        "blocks": [asdict(b) for b in blocks[start:end]],
        "layout_tables": tables,
        "parsed_blocks": len(blocks),
        "parsed_tables": len(parsed.tables),
        "runtime_registered": False,
        "new_gold": 0,
    }
    encoded = (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    path = BASE / "runtime-preparation.json"
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError("不能覆盖冻结解析候选")
    path.write_bytes(encoded)
    print(
        json.dumps(
            {
                "blocks": len(blocks),
                "tables": len(parsed.tables),
                "report_blocks": end - start,
                "report_layout_tables": len(tables),
                "runtime_registered": False,
            }
        )
    )


if __name__ == "__main__":
    main()
