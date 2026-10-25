"""复核五案完整原件重放绑定、主表资格及 Berkshire 未解决的合并商誉缺口。"""

# ruff: noqa: E402

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r09-input-followup-20261025"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from capture import encoded


def records():
    return {
        case: json.loads((BASE / phase / f"{case}.json").read_bytes())
        for phase, cases in (("final", ("N2", "N5")), ("controls", ("N1", "N3", "N4")))
        for case in cases
    }


def validate(values):
    if set(values) != {"N1", "N2", "N3", "N4", "N5"}:
        raise ValueError("固定五案分母不符")
    eligible = []
    for case, native in sorted(values.items()):
        source = native["source"]
        facts = native["current_r09_candidates"]
        for fact in facts:
            if (
                fact["currency"] != "USD"
                or fact["scale"] != 1_000_000
                or fact["period_end"] != source["period_end"]
                or fact["period_type"] != "point_in_time"
                or fact["period_precision"] != "exact"
                or fact["source_authority"] != "statement"
            ):
                raise ValueError("完整时点或主表金额资格变化")
        consolidated = [f for f in facts if f["scope"] == "consolidated"]
        if case == "N5":
            if [(f["metric_code"], f["value"]) for f in consolidated] != [
                ("total_equity", "719703")
            ] or [(f["value"], f["scope"]) for f in facts if f["source_table_ordinal"] == 113] != [
                ("717419", "parent")
            ]:
                raise ValueError("Berkshire 母公司口径或未准入商誉边界变化")
            continue
        wanted = {
            ("goodwill", str(source["goodwill"]["value_million_usd"])),
            ("total_equity", str(source["equity"]["value_million_usd"])),
        }
        if len(facts) != 2 or {(f["metric_code"], f["value"]) for f in consolidated} != wanted:
            raise ValueError("合并主表原值或候选身份变化")
        if len({f["source_table_ordinal"] for f in facts}) != 1:
            raise ValueError("两项输入不属于同一主表")
        eligible.append(case)
    if eligible != ["N1", "N2", "N3", "N4"]:
        raise ValueError("准入前提分母变化")
    return eligible


def main():
    for phase in ("final", "controls"):
        binding = json.loads((BASE / phase / "bindings.json").read_bytes())
        if any(
            hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h for p, h in binding.items()
        ):
            raise ValueError("完整原件测量与最终产品代码不一致")
    values = records()
    for value in values.values():
        source = value["source"]
        raw = (ROOT / "backend/var/p5-r09-research-20261024" / source["file"]).read_bytes()
        if len(raw) != source["bytes"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("原件变化")
    eligible = validate(values)
    suites = {}
    for name, count in (("final-tests", 9), ("evidence-tests", 6)):
        raw = (PRIVATE / f"{name}.xml").read_bytes()
        suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
        if suite is None or {
            k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
        } != {"tests": count, "failures": 0, "errors": 0, "skipped": 0}:
            raise ValueError("最终测试报告分母或结果不符")
        suites[name] = dict(suite.attrib)
        dest = BASE / f"{name}.xml"
        if dest.exists() and dest.read_bytes() != raw:
            raise ValueError("不覆盖已有报告")
        dest.write_bytes(raw)
    summary = {
        "baseline_commit": "be082ec",
        "fixed_cases": ["N2", "N5-parent-scope"],
        "originals_replayed": len(values),
        "tables": sum(v["tables"] for v in values.values()),
        "eligible_before": ["N1", "N3", "N4"],
        "eligible_after": eligible,
        "current_qualified_consolidated_r09_inputs": sum(
            sum(f["scope"] == "consolidated" for f in v["current_r09_candidates"])
            for v in values.values()
        ),
        "berkshire_missing_consolidated_goodwill": True,
        "berkshire_parent_equity_excluded": "717419",
        "tests": suites,
        "new_database_writes": 0,
        "new_snapshots": 0,
        "new_gold": 0,
        "model_send_attempts": 0,
        "new_source_families": 0,
        "evidence_sha256": {
            p.relative_to(BASE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in ("final", "controls")
            for p in sorted((BASE / folder).glob("*.json"))
        },
    }
    dest = BASE / "summary.json"
    raw = encoded(summary)
    if dest.exists() and dest.read_bytes() != raw:
        raise ValueError("不覆盖已有最终摘要")
    dest.write_bytes(raw)
    sys.stdout.write(
        encoded({"eligible": eligible, "blocked": ["N5"], "tests_passed": 15}).decode()
    )


if __name__ == "__main__":
    main()
