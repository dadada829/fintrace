#!/usr/bin/env python
"""P2-5 A 股复测探针：3 份真实 A 股年报（沪/深/保险）走生产代码路径。

回答 TODO 5.1 / P2-5 的三个问题：

1. **三大表识别**：A 股的三栏式资产负债表（左侧资产、右侧负债+权益）与
   美股不同 —— `statement_kind` 判定、期间列、`header_path` 分别是什么水平；
2. **单位句式**：`单位：人民币千元` / `人民币千元` 等中文单位声明能不能被
   `detect_unit_declaration` 的闸门 A 引导词接住（5.6 那轮补的中文引导词
   **从未在真实 A 股样本上验证过**）；
3. **通道 A 抽取**：中文科目别名（`资产总计` / `营业收入` /
   `归属于母公司股东的净利润` / `经营活动产生的现金流量净额`）能不能抽出
   事实，冲突身份（同名不同数）是什么构成。

只读样本、不碰库。样本用 `scripts/p2_fetch_a_share.py` 抓（巨潮资讯 API）。

复跑：

    cd backend
    .venv/Scripts/python.exe ../scripts/p2_a_share_probe.py
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples" / "a-share"

sys.path.insert(0, str(BACKEND))

from app.facts.extractor import extract_table  # noqa: E402
from app.ingest.models import StatementKind  # noqa: E402
from app.ingest.normalize import detect_unit_declaration  # noqa: E402
from app.ingest.parser import parse_pdf  # noqa: E402


def _unit_line_candidates(result) -> list[str]:
    """文档里的文本块里出现中文单位句式的那些（闸门 A 要接住的形态）。"""
    hits = []
    for block in result.blocks:
        text = (block.text or "").strip()
        if not text or len(text) > 120:
            continue
        if "单位" in text or "人民币" in text or "美元" in text or "千元" in text:
            hits.append(text)
    return hits


def probe(path: Path) -> None:
    print(f"\n=== {path.stem}（{path.stat().st_size / 1024 / 1024:.1f} MB）===")
    result = parse_pdf(path.read_bytes(), filename=path.name)

    kind_counts: Counter[str] = Counter(t.statement_kind.value for t in result.tables)
    print(f"表 {len(result.tables)} 张，kind 分布：{dict(kind_counts)}")
    print(f"解析告警 {len(result.warnings or [])} 条：{list((result.warnings or [])[:3])}")

    # ① 单位句式：块里的中文单位声明 + detect_unit_declaration 的判定
    lines = _unit_line_candidates(result)
    print(f"\n中文单位句式块 {len(lines)} 条（前 5）：")
    for text in lines[:5]:
        detected = detect_unit_declaration(text)
        print(f"    {text[:50]!r:54s} → {detected}")

    # ② 三大表：找 kind 为三大表的表，看期间列与单位
    for want in (
        StatementKind.BALANCE_SHEET,
        StatementKind.INCOME_STATEMENT,
        StatementKind.CASH_FLOW,
    ):
        tables = [t for t in result.tables if t.statement_kind is want]
        print(f"\n{want.value} 表 {len(tables)} 张：", end="")
        for t in tables[:4]:
            print(
                f" [ordinal={t.ordinal} {len(t.grid)}行×{max(len(r) for r in t.grid)}列 "
                f"unit={t.unit}/{t.scale} currency={t.currency}]",
                end="",
            )
        print()
        # 抽第一张看候选（走 P2-4 之后的 extract_table）
        if tables:
            tr = extract_table(tables[0])
            by_metric: dict[str, int] = Counter(c.metric_code for c in tr.candidates)
            print(f"    表{tables[0].ordinal} 候选 {len(tr.candidates)} 条：{dict(by_metric)}")
            if tr.candidates:
                c = tr.candidates[0]
                print(
                    f"    首条：{c.metric_code} {c.value} 标签={c.label!r} 期间={c.period_end} "
                    f"scope={c.scope} unit={c.unit}/{c.scale}"
                )
            if tr.gaps:
                reasons: Counter[str] = Counter(g.reason.split("：")[0] for g in tr.gaps)
                print(f"    gaps {len(tr.gaps)} 条：{dict(reasons)}")

    # ③ 跨表汇总：通道 A 全量候选 + 中文科目覆盖
    all_candidates = []
    for table in result.tables:
        all_candidates.extend(extract_table(table).candidates)
    codes = Counter(c.metric_code for c in all_candidates)
    print(f"\n通道 A 候选合计 {len(all_candidates)} 条，指标 {len(codes)} 种：{dict(codes)}")

    # 同名不同数的身份组（同指标同期间同口径多值）
    groups: dict[tuple, set] = defaultdict(set)
    for c in all_candidates:
        groups[
            (
                c.metric_code,
                c.period_end,
                c.scope.value if c.scope else "<未解析>",
                c.unit or "",
                c.scale or 0,
            )
        ].add(c.value)
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    print(f"身份组 {len(groups)} 个，其中多值（同名不同数）{len(multi)} 个")
    for key, values in list(multi.items())[:5]:
        print(f"    {key[0]} {key[1]} {key[2]} → {sorted(values, key=str)[:4]}")

    # 中文别名在表里的原始形态（前 12 个不同标签里匹配到中文指标的）
    zh_hits = [
        (row[0] or "").strip()
        for t in result.tables
        for row in t.grid[:60]
        if row and row[0] and any("一" <= ch <= "鿿" for ch in (row[0] or ""))
    ][:12]
    print(f"\n中文行标签样例（前 12）：{zh_hits}")


def main() -> None:
    paths = sorted(SAMPLES.glob("*.pdf"))
    if not paths:
        print(f"没有样本：先跑 scripts/p2_fetch_a_share.py（巨潮 API）→ {SAMPLES}")
        return 1
    print(f"A 股样本 {len(paths)} 份：{[p.name for p in paths]}")
    for path in paths:
        try:
            probe(path)
        except Exception as exc:
            print(f"\n=== {path.stem} 失败：{type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
