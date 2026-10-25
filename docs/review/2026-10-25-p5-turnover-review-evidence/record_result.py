"""汇总真实复核、独立金额验证和测试，并明确历史缺口的实际分母。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import BASE, PACKET, PRIVATE, ROOT, encoded, sha, walk_cells, write_new
from record_review import payloads
from verify import inputs, validate


def main():
    actual = inputs()
    verified = validate(*actual)
    if encoded(verified) != (BASE / "verification.json").read_bytes():
        raise ValueError("独立验证结果不符")
    for name, raw in payloads().items():
        if (BASE / name).read_bytes() != raw:
            raise ValueError("实际答复与标签后继不符")
    report = (PRIVATE / "tests-final.xml").read_bytes()
    suite = ElementTree.fromstring(report).find("testsuite")  # noqa: S314 -- 本机 pytest 输出
    if suite is None or {
        k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
    } != {"tests": 22, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("最终测试结果不符")
    write_new(BASE / "tests.xml", report)
    coverage_path = PACKET / "batches/r07-r08-history-v1/coverage.json"
    coverage = json.loads(coverage_path.read_bytes())
    unassessed = [c for c in coverage if c["status"] == "unassessed"]
    gap_counts = dict(Counter(c["case_id"].split(":")[1] for c in unassessed))
    gaps = {
        "historical_coverage_sha256": sha(coverage_path.read_bytes()),
        "comparisons": len(coverage),
        "issuers": len({c["case_id"].split(":")[1] for c in coverage}),
        "unassessed": len(unassessed),
        "unassessed_by_source": gap_counts,
        "m4_target_comparisons": sum(
            c["case_id"].split(":")[1] in {"aapl-2025", "msft-2025", "amzn-2025"} for c in coverage
        ),
        "m4_target_source_unassessed": sum(
            gap_counts.get(k, 0) for k in ("aapl-2025", "msft-2025", "amzn-2025")
        ),
        "runtime_gaps_closed_by_this_batch": 0,
        "interpretation": "".join(
            [
                "历史17项属于六公司36项来源比较；",
                "M4三目标子集18项中7项，不据此更改旧运行报告",
            ]
        ),
    }
    write_new(BASE / "legacy-gap-scope.json", encoded(gaps))
    bindings = [
        *BASE.glob("*.py"),
        *(ROOT / "backend/app/ingest").glob("*.py"),
        ROOT / "scripts/p5_prepare_turnover_review.py",
        ROOT / "scripts/p5_development_data.py",
        ROOT / "scripts/p3_public_corpus.py",
    ]
    write_new(
        BASE / "execution-bindings.json",
        encoded({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in sorted(bindings)}),
    )
    cells = [cell for row in actual[0] for cell in walk_cells(row)]
    value = {
        "baseline_commit": "7377273",
        "source_verification": verified,
        "source_cell_occurrences": len(cells),
        "unique_source_coordinates": len(
            {(c["source_sha256"], c["table_ordinal"], c["row"], c["col"]) for c in cells}
        ),
        "labels": json.loads((BASE / "label-summary.json").read_bytes()),
        "legacy_gap_scope": gaps,
        "tests": {k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")},
        "new_runtime_admissions": 0,
        "holdout_bodies_read": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
        "files_sha256": {
            p.name: sha(p.read_bytes())
            for p in sorted(BASE.iterdir())
            if p.is_file() and p.suffix in {".json", ".py", ".xml"} and p.name != "summary.json"
        },
    }
    write_new(BASE / "summary.json", encoded(value))
    sys.stdout.write(
        encoded({"gold": 74, "positive": 36, "negative": 38, "tests_passed": 22}).decode()
    )


if __name__ == "__main__":
    main()
