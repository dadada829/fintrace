"""回放 R12 后继与其余四份现行开发报告，汇总真实覆盖而不拼接规则成绩。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import DiligenceAnalysis, render_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs
from scripts import p5_admit_reviewed_policies as admission
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import frozen_files, sha

OUT = admission.readiness.BASE / "r12-coverage-v1"
FOLDERS = {
    "aapl-2025": "period-policy-v1/aapl-2025",
    "msft-2025": "period-policy-v1/msft-2025",
    "amzn-2025": "r12-admission-v1/amzn-2025",
    "adbe-2024": "offline/adbe-2024",
    "orcl-2024": "r12-admission-v1/orcl-2024",
    "wmt-2025": "r11-admission-v1/wmt-2025",
}


def payload():
    results = []
    with patch.object(socket.socket, "connect", side_effect=AssertionError("覆盖回放禁止 TCP")):
        admission.verify_saved()
        for key, relative in FOLDERS.items():
            folder = admission.readiness.BASE / relative
            inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
            verify_diligence(report, inputs)
            rendered = render_diligence(report)
            if rendered.markdown.encode() != (folder / "report.md").read_bytes():
                raise ValueError("现行开发报告不能逐字回放")
            results.append(
                {
                    "source_id": key,
                    "inputs_path": (folder / "inputs.json").relative_to(ROOT).as_posix(),
                    "report_path": (folder / "report.json").relative_to(ROOT).as_posix(),
                    "inputs_sha256": inputs.sha256,
                    "report_sha256": report.sha256,
                    "target_development_report": key in ("aapl-2025", "msft-2025", "amzn-2025"),
                    "table_facts": len(inputs.target.snapshot.facts),
                    "narrative_amounts": len(inputs.narrative_amounts),
                    "rule_evaluations": len(report.rules),
                    "outcomes": {
                        o: sum(str(r.outcome) == o for r in report.rules)
                        for o in ("clear", "triggered", "unassessed")
                    },
                    "unbound_occurrences": rendered.unbound_occurrences,
                    "admitted_disclosures": sum(
                        inputs.admits(d.receipt) for d in inputs.disclosures
                    ),
                }
            )

    def aggregate(rows):
        return {
            "reports": len(rows),
            "table_facts": sum(r["table_facts"] for r in rows),
            "narrative_amounts": sum(r["narrative_amounts"] for r in rows),
            "rule_evaluations": sum(r["rule_evaluations"] for r in rows),
            "outcomes": {
                o: sum(r["outcomes"][o] for r in rows) for o in ("clear", "triggered", "unassessed")
            },
            "unbound_occurrences": sum(r["unbound_occurrences"] for r in rows),
            "admitted_disclosures": sum(r["admitted_disclosures"] for r in rows),
        }

    return json_bytes(
        {
            "schema_version": "p5-r12-current-development-coverage-v1",
            "date_local": "2026-10-19",
            "admission_manifest_sha256": sha((admission.OUT / "manifest.json").read_bytes()),
            "sources": results,
            "target_reports": aggregate([r for r in results if r["target_development_report"]]),
            "all_reports": aggregate(results),
            "model_send_attempts": 0,
            "formal_online_development_reports": 0,
            "formal_unseen_reports": 0,
            "independent_gold_added": 0,
            "thresholds_calibrated": False,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    raw = payload()
    if args.verify_only:
        if (OUT / "coverage.json").read_bytes() != raw:
            raise ValueError("覆盖汇总与冻结报告不一致")
    else:
        write_new(OUT / "coverage.json", raw)
    data = json.loads(raw)
    print(json.dumps({k: v for k, v in data.items() if k != "sources"}, ensure_ascii=True))
