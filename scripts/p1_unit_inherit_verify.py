#!/usr/bin/env python
"""实现后验收：生产路径（parse_html_filing）上的单位覆盖，对照决策记录的实测数字。

判定标准（`docs/reviews/2026-09-22-unit-inherit-rule-decision.md` §1）：
  现状（继承前）三大表 68/102、全部表 547/1862
  实现后          三大表 102/102、全部表 1669/1862（= R1 加两道闸门）

一次性脚本，用完即删。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.ingest.parser import parse_html_filing  # noqa: E402

MAJOR = ("balance_sheet", "income_statement", "cash_flow")


def main() -> None:
    files = sorted(SAMPLES.glob("html/*.htm")) + sorted(SAMPLES.glob("html-new/*.htm"))
    own_all = own_major = 0
    after_all = after_major = 0
    n_tables = n_major = 0
    print(
        f"{'sample':12s} {'表':>6s} {'三大表':>5s} {'基线(无继承)':>12s} {'继承后':>7s} "
        f"{'基线(三)':>7s} {'继承后(三)':>8s}"
    )
    for path in files:
        # 基线：把 parser 里的继承调用换成空操作，其余路径完全一致
        import app.ingest.parser as parser_module

        original = parser_module.apply_unit_inheritance
        parser_module.apply_unit_inheritance = lambda tables, blocks: 0
        try:
            baseline = parser_module.parse_html_filing(path.read_bytes(), filename=path.name)
        finally:
            parser_module.apply_unit_inheritance = original
        after = parse_html_filing(path.read_bytes(), filename=path.name)

        tables = after.tables
        major_ids = {id(t) for t in tables if t.statement_kind.value in MAJOR}
        n_tables += len(tables)
        n_major += len(major_ids)
        own = sum(1 for t in baseline.tables if t.unit is not None)
        own_m = sum(
            1 for t in baseline.tables if t.statement_kind.value in MAJOR and t.unit is not None
        )
        hit = sum(1 for t in tables if t.unit is not None)
        hit_m = sum(1 for t in tables if t.statement_kind.value in MAJOR and t.unit is not None)
        own_all += own
        own_major += own_m
        after_all += hit
        after_major += hit_m
        print(
            f"{path.stem:12s} {len(tables):6d} {len(major_ids):5d} {own:12d} {hit:7d} "
            f"{own_m:7d} {hit_m:8d}"
        )

    print(f"\n合计：表 {n_tables} / 三大表 {n_major}")
    print(f"  基线（关掉继承）：{own_all}/{n_tables}   三大表 {own_major}/{n_major}")
    print(f"  继承后          ：{after_all}/{n_tables}   三大表 {after_major}/{n_major}")
    print("\n对照决策记录 §1：基线应为 547/1862 与 68/102；继承后应为 1669/1862 与 102/102")


if __name__ == "__main__":
    main()
