"""汇总时间资格、字节差异、曝光后继及实际检查，不冒充运行准入。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import BASE, PRIVATE, ROOT, encoded, sha, write_new
from qualify import main as qualify

from app.diligence.inputs import PolicyChangeContext


def main():
    qualify()
    event = json.loads((BASE / "event-proposal.json").read_bytes())
    context = PolicyChangeContext.model_validate(
        {
            "event_key": event["event_key"],
            "timing": event["timing"],
            "effective_period": event["effective_reporting_period"],
            "impact_measurement": event["impact_measurement"],
            "disclosed_on": event["source_disclosed_on"],
            "source_start": 0,
            "source_end": len(event["source_block"]["text"]),
            "annotation_actor": "codex-source-timing-verification",
            "annotation_version": "cvx-source-date-v1",
        }
    )
    write_new(BASE / "typed-context.json", encoded(context.model_dump(mode="json")))
    raw = (PRIVATE / "tests.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None or {
        k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
    } != {"tests": 20, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("最终测试结果不符")
    write_new(BASE / "tests.xml", raw)
    parent = ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence"
    gold = (
        ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/combined-development-gold.json"
    )
    bindings = [
        parent / "candidates.json",
        parent / "review-response.json",
        parent / "notice-records.json",
        gold,
        ROOT / "backend/app/diligence/inputs.py",
        ROOT / "backend/app/diligence/contracts.py",
        ROOT / "docs/adr/0058-p5-policy-change-timing.md",
    ]
    write_new(
        BASE / "input-bindings.json",
        encoded({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in bindings}),
    )
    variant = json.loads((BASE / "variant-proof.json").read_bytes())
    exposure = json.loads((BASE / "exposure-exclusions.json").read_bytes())
    labels = json.loads(gold.read_bytes())
    if len(labels) != 74:
        raise ValueError("本批不得改变74条标签基线")
    result = {
        "baseline_commit": "ba1519b",
        "status": "source_date_and_reporting_period_verified_runtime_binding_pending",
        "source_disclosed_on": context.disclosed_on.isoformat(),
        "effective_reporting_period": context.effective_period.model_dump(mode="json"),
        "exact_issuer_adoption_date": None,
        "first_public_event_disclosure_date": None,
        "static_body_equivalent": True,
        "raw_bytes_equal": variant["raw_hashes_equal"],
        "parsed_tables_equal": variant["tables"],
        "parsed_blocks_equal": variant["blocks"],
        "local_documents": exposure["local_document_count"],
        "local_report_families": exposure["local_report_families"],
        "incidental_excerpt_entities": len(exposure["new_incidental_excerpt_entity_keys"]),
        "protected_incidental_overlap": exposure["protected_incidental_overlap"],
        "new_independent_judgments": 0,
        "new_gold": 0,
        "development_gold": len(labels),
        "disclosure_issued": False,
        "review_receipt_issued": False,
        "new_runtime_admissions": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
        "tests": {k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")},
        "pending": [
            "真实来源库 Doc/Block/Chunk 身份及段落回查",
            "当前完整命题及适用实际意见的回执登记",
        ],
        "evidence_sha256": {
            p.name: sha(p.read_bytes())
            for p in sorted(BASE.iterdir())
            if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
        },
    }
    write_new(BASE / "summary.json", encoded(result))
    sys.stdout.write(
        encoded(
            {
                "source_disclosed_on": result["source_disclosed_on"],
                "tests_passed": 20,
                "new_gold": 0,
                "receipt_issued": False,
            }
        ).decode()
    )


if __name__ == "__main__":
    main()
