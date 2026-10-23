"""从实际只读快照重放四案算式及限定开发报告；阈值保持未配置。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from datetime import timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, ROLE_METRIC, ROOT, json_bytes, load, verify_implementation, write_new

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.inventory import inspect_snapshot
from app.diligence.protocol import ResourcePolicy
from app.rules.engine import Selection, _turnover
from app.rules.equations import decimal_context


def source_fact(inputs, case, role):
    cell = case["source_cells"][role]
    matches = [
        f
        for f in inputs.target.snapshot.facts
        if f.metric_code == ROLE_METRIC[role] and f.period.model_dump(mode="json") == cell["period"]
    ]
    if len(matches) != 1:
        raise ValueError("所需来源事实缺失或歧义")
    fact = matches[0]
    source = fact.source
    if (
        (source.file_sha256, source.table_ordinal, source.row, source.col, source.raw_text)
        != (
            cell["source_sha256"],
            cell["table_ordinal"],
            cell["row"],
            cell["col"],
            cell["raw_text"],
        )
        or fact.currency != "USD"
        or fact.scale != 1000000
        or fact.unit != "million"
    ):
        raise ValueError("快照指标没有绑定已复核的同一格或倍率")
    expected = Decimal(cell.get("display_value", cell["value"]))
    if fact.value != expected:
        raise ValueError("快照原值与已复核显示值不同")
    return fact


def calculation(inputs, case):
    roles = (
        ("goodwill", "total_equity")
        if case["rule_code"] == "R09"
        else (
            "prior_opening",
            "shared_balance",
            "current_closing",
            "prior_amount",
            "current_amount",
        )
    )
    facts = {role: source_fact(inputs, case, role) for role in roles}
    bindings = {role: str(f.fact_id) for role, f in facts.items()}
    with localcontext(decimal_context(inputs.policy.equations.decimal)):
        if case["rule_code"] == "R09":
            equity = facts["total_equity"].value
            source_equity = case["source_cells"]
            if (
                equity
                != Decimal(source_equity["parent_equity"]["value"])
                + Decimal(source_equity["noncontrolling_equity"]["value"])
                or equity <= 0
            ):
                raise ValueError("R09 分母未与归母及非控股权益组件勾稽")
            value = facts["goodwill"].value / equity
            independent = Fraction(facts["goodwill"].value) / Fraction(equity)
            values = {"goodwill_equity_ratio": str(value)}
            if value != Decimal(case["goodwill_equity_ratio"]):
                raise ValueError("R09 比率与实际本人展示不符")
        else:
            current_period = next(
                p
                for p in inputs.target.snapshot.analysis.periods
                if p.model_dump(mode="json") == case["period"]
            )
            prior_period = next(
                p
                for p in inputs.target.snapshot.analysis.periods
                if p.model_dump(mode="json") == case["prior_period"]
            )
            lengths = [(p.end - p.start).days + 1 for p in (prior_period, current_period)]
            if prior_period.end != current_period.start - timedelta(days=1) or lengths != [
                364,
                364,
            ]:
                raise ValueError("本批库存两期不是已复核的连续364天年度")
            selection = Selection(inputs, current_period, [])
            current = _turnover(
                selection,
                current_period,
                balance="inventories",
                denominator="cost_of_revenue",
                prefix="current",
            )
            prior = _turnover(
                selection,
                prior_period,
                balance="inventories",
                denominator="cost_of_revenue",
                prefix="prior",
            )
            value = current - prior
            f = {k: Fraction(v.value) for k, v in facts.items()}
            independent = (f["shared_balance"] + f["current_closing"]) / 2 / f[
                "current_amount"
            ] * 364 - (f["prior_opening"] + f["shared_balance"]) / 2 / f["prior_amount"] * 364
            values = {
                "prior_turnover_days": str(prior),
                "current_turnover_days": str(current),
                "days_increase": str(value),
                "actual_period_days": lengths,
            }
            for name in ("prior_turnover_days", "current_turnover_days", "days_increase"):
                if Decimal(values[name]) != Decimal(case[name]):
                    raise ValueError("库存算式与已复核展示不一致")
        independent_decimal = Decimal(independent.numerator) / Decimal(independent.denominator)
        if abs(value - independent_decimal) > Decimal("0.000000000000000000000001"):
            raise ValueError("生产算式与独立有理数核对不一致")
    return {
        "case_id": case["case_id"],
        "display_id": case["display_id"],
        "rule_code": case["rule_code"],
        "input_fact_ids": bindings,
        "values": values,
        "independent_fraction": str(independent),
        "calculation_ready": True,
        "threshold_selected": False,
        "rule_result": "unassessed",
    }


def build():
    verify_implementation()
    cases, _, gold = load()
    files, calculations, outcomes, identities = {}, [], [], []
    for key in ("tsla-2024", "tgt-2022", "kss-2022"):
        artifact = SnapshotArtifact.model_validate_json((OUT / key / "snapshot.json").read_bytes())
        resources = ResourcePolicy.model_validate_json((OUT / key / "resources.json").read_bytes())
        policy_data = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
        policy_data.update(
            revenue_metric=None,
            information_cutoff="2026-10-23",
            threshold_basis=(
                "已复核开发格子经原生摄取、P2 Committer及只读快照资格核验；"
                "本批仅补商誉/库存计算输入，不选择阈值或改变规则政策"
            ),
        )
        inputs = DiligenceInputs(
            target=artifact, policy=BusinessPolicy.model_validate(policy_data), resources=resources
        )
        before_data = inputs.model_dump(mode="json")
        before_data["target"]["snapshot"]["facts"] = []

        empty = FactsSnapshot.model_validate(before_data["target"]["snapshot"])
        before_data["target"]["snapshot_sha256"] = empty.sha256
        before = DiligenceInputs.model_validate(before_data)
        report = analyze_diligence(inputs)
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
        if (
            any(str(r.outcome) != "unassessed" for r in report.rules)
            or rendered.unbound_occurrences
        ):
            raise ValueError("无阈值的限定输入不应产生业务通过或触发")
        before_report = analyze_diligence(before)
        for name, obj in {
            "inputs.json": inputs,
            "before-inputs.json": before,
            "report.json": report,
            "before-report.json": before_report,
        }.items():
            files[key + "/" + name] = json_bytes(obj.model_dump(mode="json"))
        files[key + "/report.md"] = rendered.markdown.encode()
        files[key + "/coverage.json"] = json_bytes(
            [r.model_dump(mode="json") for r in inspect_snapshot(artifact.snapshot)]
        )
        outcomes.append(
            {
                "source_id": key,
                "qualified_facts": len(artifact.snapshot.facts),
                "rules": len(report.rules),
                "unassessed": len(report.rules),
                "unbound_occurrences": rendered.unbound_occurrences,
                "snapshot_sha256": artifact.snapshot_sha256,
                "input_sha256": inputs.sha256,
                "report_sha256": report.sha256,
            }
        )
        for case in [c for c in cases if c["source_id"] == key]:
            calc = calculation(inputs, case)
            result = next(
                r
                for r in report.rules
                if r.code == case["rule_code"]
                and r.period.model_dump(mode="json") == case["period"]
            )
            if result.reason != "policy_unconfigured":
                raise ValueError("目标规则没有保留阈值缺口")
            calculations.append(calc)
            digest = case["source_sha256"]
            doc = next(d for d in artifact.snapshot.analysis.documents if d.file_sha256 == digest)
            identities.append(
                {
                    "case_id": case["case_id"],
                    "annotation_doc_id": str(gold[case["case_id"]].doc_id),
                    "runtime_doc_id": str(doc.doc_id),
                    "source_sha256": digest,
                    "review_receipt_sha256": gold[case["case_id"]].review_receipt_sha256,
                }
            )
    files["calculations.json"] = json_bytes(calculations)
    files["identity-map.json"] = json_bytes(identities)
    files["summary.json"] = json_bytes(
        {
            "qualified_table_facts": sum(r["qualified_facts"] for r in outcomes),
            "source_documents": 5,
            "development_snapshots": len(outcomes),
            "calculation_ready_cases": len(calculations),
            "independent_fraction_checks": len(calculations),
            "rules": sum(r["rules"] for r in outcomes),
            "unassessed": sum(r["unassessed"] for r in outcomes),
            "new_independent_labels": 0,
            "model_send_attempts": 0,
            "unseen_reads": 0,
            "thresholds_selected": False,
            "results": outcomes,
        }
    )
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线重放禁止 TCP")):
        files = build()
    for name, raw in files.items():
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("后继输入、计算或报告无法逐字回放：" + name)
        else:
            write_new(OUT / name, raw)
    sys.stdout.write(
        json.dumps({k: v for k, v in json.loads(files["summary.json"]).items() if k != "results"})
        + "\n"
    )


if __name__ == "__main__":
    main()
