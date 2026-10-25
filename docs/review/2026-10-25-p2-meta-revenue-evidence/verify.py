"""五份完整原件差异限定为 Meta 三年收入；不重写旧复核或标签。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, ROOT, encoded, sha


def build():
    binding = json.loads((BASE / "after/bindings.json").read_bytes())
    if any(sha((ROOT / p).read_bytes()) != digest for p, digest in binding.items()):
        raise ValueError("完整原件测量与当前源码不一致")
    results = []
    for case in ("N1", "N2", "N3", "N4", "N5"):
        old = json.loads((BASE / "before" / f"{case}.json").read_bytes())
        new = json.loads((BASE / "after" / f"{case}.json").read_bytes())
        source = new["source"]
        raw = (ROOT / "backend/var/p5-r09-research-20261024" / source["file"]).read_bytes()
        if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("原件变化")
        before = Counter(json.dumps(f, sort_keys=True) for f in old["facts"])
        after = Counter(json.dumps(f, sort_keys=True) for f in new["facts"])
        if before - after or new["tables"] != old["tables"] or new["blocks"] != old["blocks"]:
            raise ValueError("旧事实、表或正文块损失")
        additions = [json.loads(value) for value in (after - before).elements()]
        if case == "N4":
            observed = {(f["period_end"], f["value"], tuple(f["source_cell"])) for f in additions}
            if (
                observed
                != {
                    ("2025-12-31", "200966", (3, 4)),
                    ("2024-12-31", "164501", (3, 10)),
                    ("2023-12-31", "134902", (3, 16)),
                }
                or len(additions) != 3
            ):
                raise ValueError("Meta 三个准确年度源格不符")
            for f in additions:
                if (
                    f["metric_code"] != "total_revenue"
                    or f["source_table_ordinal"] != 26
                    or f["source_authority"] != "statement"
                    or f["scope"] != "consolidated"
                    or f["currency"] != "USD"
                    or f["scale"] != 1_000_000
                    or f["period_precision"] != "exact"
                    or f["period_start"] != f["period_end"][:4] + "-01-01"
                ):
                    raise ValueError("Meta 新增候选口径不符")
        elif additions:
            raise ValueError("对照案例不应产生额外候选")
        results.append(
            {
                "case": case,
                "tables": new["tables"],
                "old_candidates": len(old["facts"]),
                "new_candidates": len(new["facts"]),
                "added": additions,
                "removed": 0,
            }
        )
    private = ROOT / "backend/var/p2-meta-revenue-20261025"
    raw = (private / "focused-tests.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None or {
        k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
    } != {"tests": 24, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("聚焦回归报告不符")
    return {
        "baseline_commit": "c74e0e4",
        "originals": 5,
        "tables": sum(r["tables"] for r in results),
        "added_revenue_candidates": 3,
        "removed_candidates": 0,
        "unchanged_controls": 4,
        "cases": results,
        "focused_tests": dict(suite.attrib),
        "new_database_writes": 0,
        "new_gold": 0,
        "model_send_attempts": 0,
    }, raw


if __name__ == "__main__":
    result, raw = build()
    for name, value in (("summary.json", encoded(result)), ("focused-tests.xml", raw)):
        target = BASE / name
        if target.exists() and target.read_bytes() != value:
            raise ValueError("不覆盖既有最终证据")
        target.write_bytes(value)
    sys.stdout.write(encoded({"added": 3, "removed": 0, "controls": 4, "tests": 24}).decode())
