#!/usr/bin/env python
"""P3 HTML 源锚点验证探针（2026-10-05）：ADR-0029 §3 / F-05 的回归探针。

2026-10-05 首轮为可行性原型（子类插桩）；锚点逻辑已进生产
`HtmlBlockCollector`（完整元素链 + 链内发射序号）。本探针改为**验证
生产路径**：对 11 份真实 SEC 样本断言四件事——

1. 每个块的 `source_anchor` 非空；
2. 文档内锚点唯一；
3. 两遍解析逐字一致（可重放）；
4. 锚点与块文本同序同构（order_index 与锚点按同一构造顺序一一对应）。

只读：解析本地样本，不连库、不落数据。复跑：

    cd backend
    .venv/Scripts/python.exe ../scripts/p3_html_anchor_probe.py
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ingest.layout import html_blocks
from app.ingest.models import BlockKind
from app.ingest.normalize import normalize_text

SAMPLES = [
    BACKEND / "var/samples/html",
    BACKEND / "var/samples/html-new",
]


def _collect(html: str) -> list:
    return html_blocks(html)


def _quote_hash(text: str) -> str:
    import hashlib

    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()[:16]


def _show(title: str) -> None:
    print(f"\n== {title} ==")


def main() -> None:
    print(f"探针时间（UTC）：{datetime.now(UTC).isoformat(timespec='seconds')}")
    all_ok = True
    for directory in SAMPLES:
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.htm")):
            html = path.read_text(encoding="utf-8", errors="replace")
            blocks = _collect(html)
            replay = _collect(html)
            anchors = [block.source_anchor for block in blocks]

            # ① 非空
            empty = [i for i, a in enumerate(anchors) if not a]
            # ② 文档内唯一
            counts = Counter(anchors)
            duplicates = [a for a, c in counts.items() if c > 1]
            # ③ 可重放
            replayable = [b.source_anchor for b in replay] == anchors
            # ④ 与文本同序同构
            same_text = all(b.text == r.text for b, r in zip(blocks, replay, strict=True))
            same_order = [b.order_index for b in blocks] == list(range(len(blocks)))

            narrative = sum(
                1
                for b in blocks
                if b.block_type in (BlockKind.PARA, BlockKind.TITLE, BlockKind.FIGURE)
            )
            table_blocks = sum(1 for b in blocks if b.block_type is BlockKind.TABLE)
            _show(path.name)
            print(
                f"  bytes={len(html)} blocks={len(blocks)} narrative={narrative} "
                f"table={table_blocks}"
            )
            print(
                f"  空锚点={len(empty)} 唯一锚点={len(counts)}/{len(anchors)} "
                f"重复={len(duplicates)}"
            )
            print(f"  可重放={replayable} 文本一致={same_text} 同构={same_order}")
            for block in blocks[:2]:
                if block.text:
                    print(f"    {block.source_anchor} -> quote={_quote_hash(block.text)}")
            ok = not empty and not duplicates and replayable and same_text and same_order
            all_ok = all_ok and ok
            print(f"  结论：{'通过' if ok else '未通过'}")
    print("\n== 总结 ==")
    print("全部样本通过" if all_ok else "存在未通过样本（见上）")


if __name__ == "__main__":
    main()
