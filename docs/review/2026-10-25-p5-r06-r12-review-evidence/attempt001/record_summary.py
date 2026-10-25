"""合并真实复核、独立源金额验证及最终测试报告，不重写旧 Gold 或候选。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, ROOT, encoded, sha, write_new
from record_review import payloads
from verify import validate_cases


def main():
    for name, raw in payloads().items():
        if (BASE / name).read_bytes() != raw:
            raise ValueError("实际答复与来源标签后继不符")
    cases = json.loads((BASE / "candidates.json").read_bytes())
    verified = validate_cases(cases)
    if (BASE / "verification.json").read_bytes() != encoded(verified):
        raise ValueError("独立重放结果变化")
    private = ROOT / "backend/var/p5-r12-counterclass-20261025"
    raw = (private / "review-tests-final.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None or {
        k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
    } != {"tests": 18, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("最终测试分母或结果不符")
    write_new(BASE / "tests.xml", raw)
    old_scan = json.loads((private / "scan.json").read_bytes())
    screening = [
        {
            "ticker": row["source"]["ticker"],
            "source_sha256": row["source"]["sha256"],
            "pronouncement_views_scanned": len(row["blocks"]),
            "selected_for_r12_review": row["source"]["ticker"] == "CVX",
            "disposition": (
                "本批选取已采用且明确声明财务状况/经营结果无影响的原文，实际答复为值得提醒"
                if row["source"]["ticker"] == "CVX"
                else "扫描材料未取得本批所需的明确影响边界；不以扩展披露或尚在评估当作负例"
            ),
            "shared_standard_dependency": "ASU-2023-09",
        }
        for row in old_scan
    ]
    write_new(BASE / "r12-screening.json", encoded(screening))
    outcome = """# 本轮实际复核与投射结果

用户共同答复原文：**已核对原文 值得提醒**。本轮问题列示 C1～C4，按共同答复登记，未取得逐项理由。原答复、复核卡及各候选摘要绑定见 review-response.json。

| 编号 | 本人提醒意见 | 规则标签处置 | 运行资格 |
| --- | --- | --- | --- |
| C1 Alphabet R06 | 值得提醒，已核对原文 | 按 ADR-0056 保留意见；现金流增速更快，不投射为单向 R06 正例，也不记负例 | 四项原生主表候选；本批未入库 |
| C2 NVIDIA R06 | 值得提醒，已核对原文 | 新增来源级 R06 正例 | 四项原生主表候选；本批未入库 |
| C3 Meta R06 | 值得提醒，已核对原文 | 按 ADR-0056 保留意见；不投射为单向 R06 标签，也不记负例 | 收入只有明确 iXBRL 源格，P2 未产收入候选 |
| C4 Chevron R12 | 值得提醒，已核对原文 | 新增来源级 R12 正例；发行人无财务状况/经营结果影响的原文照录 | 未生成分类/重大性命题回执，披露日期资格仍缺；未运行准入 |

累计开发 Gold 71 条（33 正/38 负），本批新增两正/零负，仍缺 40 正/34 负。达到最低计数的规则仍为 1/12；统计计数不等于阈值或正式资格通过。

共同“值得提醒”没有替代 material=True 的运行命题批准。R12 的税务披露扩展与无财务影响声明均保留，未自动发出 Disclosure/ReviewReceipt。C1/C3 的意见不删除、不改为负例、不通过绝对差或负阈值改变规则方向。

复核卡保留准备时留空的历史视图；本页及 notice-records.json 是取得实际答复后的后继，不回写旧候选。新增来源家族、数据库写入、模型发送和阈值校准均为 0。
"""
    write_new(BASE / "review-outcome.md", outcome.encode())
    labels = json.loads((BASE / "label-summary.json").read_bytes())
    files = [
        p
        for p in sorted(BASE.iterdir())
        if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
    ]
    summary = {
        "baseline_commit": "736e2e2",
        "cases_prepared": 4,
        "source_families_selected": 4,
        "r06_complete_annual_comparisons": 3,
        "source_amounts_verified": 12,
        "native_candidate_cells": 10,
        "source_only_meta_cells": 2,
        "r12_passages_verified": 1,
        "r12_sources_screened": len(screening),
        "actual_user_notices": 4,
        "label_result": labels,
        "tests": {k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")},
        "new_runtime_admissions": 0,
        "new_database_writes": 0,
        "new_source_families": 0,
        "holdout_bodies_read": 0,
        "model_send_attempts": 0,
        "rounding_comparison": verified["rounding_comparison"],
        "files_sha256": {p.name: sha(p.read_bytes()) for p in files},
    }
    write_new(BASE / "summary.json", encoded(summary))
    sys.stdout.write(
        encoded({"gold": 71, "positive": 33, "negative": 38, "tests_passed": 18}).decode()
    )


if __name__ == "__main__":
    main()
