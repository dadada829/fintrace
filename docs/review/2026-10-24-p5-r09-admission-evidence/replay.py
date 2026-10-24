"""只从实际只读快照重放三案 R09 算式及限定开发报告，业务阈值保持未配。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.inventory import inspect_snapshot
from app.diligence.protocol import ResourcePolicy
from source import OUT, PACKET, ROOT, json_bytes, load, verify_implementation, write_new


def build():
    verify_implementation()
    preflight, _, gold = load()
    cases = {
        c["display_id"]: c for c in json.loads((PACKET / "cases.json").read_bytes())
    }
    results, identities, files = [], [], {}
    for key in ("N1", "N3", "N4"):
        artifact = SnapshotArtifact.model_validate_json(
            (OUT / key / "snapshot.json").read_bytes()
        )
        resources = ResourcePolicy.model_validate_json(
            (OUT / key / "resources.json").read_bytes()
        )
        candidates = next(c for c in preflight if c["display_id"] == key)[
            "current_r09_candidates"
        ]
        if len(artifact.snapshot.facts) != 2 or artifact.snapshot.gaps:
            raise ValueError("本批必须有且仅有两个合格源格事实")
        values, fact_ids = {}, {}
        for expected in candidates:
            selected = [
                f
                for f in artifact.snapshot.facts
                if f.metric_code == expected["metric_code"]
            ]
            if len(selected) != 1:
                raise ValueError("指标缺失或歧义")
            fact = selected[0]
            if (
                fact.value != Decimal(expected["value"])
                or fact.scale != 1_000_000
                or fact.currency != "USD"
                or fact.source_authority != "statement"
                or fact.source.file_sha256 != cases[key]["source_sha256"]
                or fact.source.table_ordinal != expected["source_table_ordinal"]
                or [fact.source.row, fact.source.col] != expected["source_cell"]
                or str(fact.period.end) != cases[key]["period_end"]
            ):
                raise ValueError("快照不是已核对的同一时点、同一格或倍率")
            values[fact.metric_code] = fact.value * fact.scale
            fact_ids[fact.metric_code] = str(fact.fact_id)
        with localcontext() as context:
            context.prec = 28
            ratio = values["goodwill"] / values["total_equity"]
            independent = Fraction(values["goodwill"]) / Fraction(
                values["total_equity"]
            )
            if ratio != Decimal(cases[key]["goodwill_to_equity"]) or ratio != (
                Decimal(independent.numerator) / Decimal(independent.denominator)
            ):
                raise ValueError("原始展示、源格快照和独立有理数不一致")
        policy = json.loads(
            (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
        )
        policy.update(
            revenue_metric=None,
            information_cutoff="2026-10-24",
            threshold_basis="只准入原生 P2 合并主表事实；R09 缺负例，不选择业务阈值。",
        )
        inputs = DiligenceInputs(
            target=artifact,
            policy=BusinessPolicy.model_validate(policy),
            resources=resources,
        )
        before_data = artifact.snapshot.model_dump(mode="python") | {"facts": ()}
        before_snapshot = FactsSnapshot.model_validate(before_data)
        before = DiligenceInputs(
            target=SnapshotArtifact(
                snapshot=before_snapshot, snapshot_sha256=before_snapshot.sha256
            ),
            policy=inputs.policy,
            resources=resources,
        )
        report = analyze_diligence(inputs)
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
        if (
            any(str(r.outcome) != "unassessed" for r in report.rules)
            or rendered.unbound_occurrences
        ):
            raise ValueError("无阈值、无其他输入的报告不应产生业务触发或未绑定数字")
        for name, obj in {
            "inputs.json": inputs,
            "before-inputs.json": before,
            "report.json": report,
            "before-report.json": analyze_diligence(before),
        }.items():
            files[f"{key}/{name}"] = json_bytes(obj.model_dump(mode="json"))
        files[f"{key}/report.md"] = rendered.markdown.encode("utf-8")
        files[f"{key}/coverage.json"] = json_bytes(
            [r.model_dump(mode="json") for r in inspect_snapshot(artifact.snapshot)]
        )
        record = {
            "display_id": key,
            "qualified_facts": 2,
            "goodwill_equity_ratio": str(ratio),
            "independent_fraction": str(independent),
            "source_fact_ids": fact_ids,
            "rules": len(report.rules),
            "unassessed": len(report.rules),
            "unbound_occurrences": rendered.unbound_occurrences,
            "snapshot_sha256": artifact.snapshot_sha256,
            "input_sha256": inputs.sha256,
            "report_sha256": report.sha256,
        }
        files[f"{key}/calculation.json"] = json_bytes(record)
        results.append(record)
        original_gold = next(
            g for g in gold.values() if g.source_sha256 == cases[key]["source_sha256"]
        )
        identities.append(
            {
                "case_id": original_gold.case_id,
                "source_sha256": original_gold.source_sha256,
                "annotation_doc_id": str(original_gold.doc_id),
                "actual_ingested_doc_id": str(
                    artifact.snapshot.analysis.documents[0].doc_id
                ),
                "runtime_input_admitted": True,
                "new_gold_added_by_ingestion": 0,
            }
        )
    files["identity-map.json"] = json_bytes(identities)
    files["summary.json"] = json_bytes(
        {
            "source_files_ingested": 3,
            "qualified_facts": 6,
            "runtime_input_cases_admitted": 3,
            "calculations_independently_verified": 3,
            "rules": sum(r["rules"] for r in results),
            "unassessed": sum(r["unassessed"] for r in results),
            "unbound_occurrences": 0,
            "case_results": results,
            "remaining_source_only_gold": ["N2", "N5"],
            "cumulative_development_gold": 69,
            "new_gold_added_by_ingestion": 0,
            "thresholds_calibrated": False,
            "model_send_attempts": 0,
            "holdout_bodies_read": 0,
            "production_enabled": False,
        }
    )
    return files


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(
        socket.socket, "connect", side_effect=AssertionError("离线重放禁止网络")
    ):
        payloads = build()
    for name, raw in payloads.items():
        if args.write:
            write_new(OUT / name, raw)
        elif (OUT / name).read_bytes() != raw:
            raise ValueError(f"实际开发快照、报告或算式变化：{name}")
    print(
        "R09 admission replay: 3 snapshots, 6 qualified facts, 3 exact ratios; passed"
    )


if __name__ == "__main__":
    main()
