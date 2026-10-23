"""修订依据：复现当前接线限制，核对真实重叠来源；不执行提案中的新准入。"""
# ruff: noqa: E402

from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import sys
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
OLD = ROOT / "docs/review/2026-10-23-p5-r07-proposal-evidence"
PACKET = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.analysis import assemble_report, prepare_draft
from app.diligence.contracts import FormulaInput
from app.diligence.evidence import apply_evidence_revision
from app.diligence.inputs import DiligenceInputs
from app.diligence.protocol import ResourceLimitError
from app.rules.catalog import RULES
from app.rules.engine import InputUnavailableError, Measure, RuleResult, evaluate_rules


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_old_evidence():
    for name, expected in json.loads((OLD / "SHA256SUMS.json").read_bytes()).items():
        if digest((OLD / name).read_bytes()) != expected:
            raise ValueError("原提案证据变化：" + name)
    return json.loads((OLD / "table-census.json").read_bytes())


def engine_boundaries():
    path = (
        ROOT
        / "docs/review/2026-10-18-p5-development-expansion"
        / "r12-admission-v1/amzn-2025/inputs.json"
    )
    inputs = DiligenceInputs.model_validate_json(path.read_bytes())
    results = evaluate_rules(inputs, codes=("R07",))
    if not results or any(
        r.reason != "policy_unconfigured" or r.inputs or r.measures for r in results
    ):
        raise ValueError("原阈值先行路径已变化，须重新审查")
    amount = inputs.narrative_amounts[0]
    role = FormulaInput(role="probe_actual_narrative_amount", fact_id=amount.fact_id)
    # 仅注入下层接线探针，使用已合格 R12 原金额；不是 R07 公式、执行结果或新输入。
    result = RuleResult(
        code="R07",
        period=amount.period,
        input_sha256=inputs.sha256,
        policy_sha256=inputs.policy.sha256,
        outcome="unassessed",
        reason="proposal_probe",
        explanation="只检查段落金额与派生引用接线；未作业务判断",
        inputs=(role,),
        measures=(
            Measure(
                name="probe_amount",
                value=amount.value * amount.scale,
                unit="currency",
                inputs=(role,),
            ),
        ),
    )
    draft = prepare_draft(inputs, (result,))
    claim = next(c for c in draft.claims if c.source_kind == "calculation")
    before = [c for c in draft.citations if claim.claim_id in c.claim_ids]
    report = assemble_report(inputs, draft, apply_evidence_revision(inputs, (), 0))
    after = [c for c in report.citations if claim.claim_id in c.claim_ids]
    if len(before) != 1 or after:
        raise ValueError("段落派生引用覆盖行为已变化，须重新审查")
    try:
        inputs.resources.check("facts", inputs.resources.max_facts + 1)
    except ResourceLimitError as exc:
        resource_gap = isinstance(exc, InputUnavailableError)
    else:
        raise ValueError("资源超限没有被拒绝")
    if resource_gap:
        raise ValueError("工程资源失败被错误降为业务缺口")
    return {
        "input_sha256": inputs.sha256,
        "threshold_first_results": len(results),
        "threshold_first_measures": sum(len(r.measures) for r in results),
        "citation_probe_is_business_result": False,
        "actual_narrative_fact_id": str(amount.fact_id),
        "calculation_citations_before_assembly": len(before),
        "calculation_citations_after_assembly": len(after),
        "resource_limit_is_business_gap": resource_gap,
        "rule_result_version": result.version,
        "derived_formula_version": claim.formula_version,
    }


def overlaps(rows):
    groups = {}
    for row in rows:
        text = row["paragraph"]["text"]
        years = re.search(r"As of December 31, (20\d\d) and (20\d\d)", text)
        if years is None:
            raise ValueError("实际并列日期已变化")
        for match in re.finditer(
            r"(?P<category>customer|vendor|seller|other) receivables, net, were "
            r"\$ (?P<a>\d+\.\d+) billion and \$ (?P<b>\d+\.\d+) billion",
            text,
        ):
            for n, name in ((1, "a"), (2, "b")):
                key = f"{match['category']}:{years[n]}-12-31"
                groups.setdefault(key, []).append(
                    {
                        "source_id": row["source_id"],
                        "value": match[name],
                        "scale": 10**9,
                        "amount_span": match.span(name),
                        "source_text_sha256": digest(text.encode()),
                    }
                )
    conflicts = {k: v for k, v in groups.items() if len({Decimal(x["value"]) for x in v}) > 1}
    customer = {k: v for k, v in groups.items() if k.startswith("customer:") and len(v) > 1}
    if "other:2023-12-31" not in conflicts or any(k.startswith("customer:") for k in conflicts):
        raise ValueError("真实分项重叠形态已变化")
    canonical = [
        m
        for m in json.loads((OLD / "customer-date-map.json").read_bytes())
        if m["canonical_in_existing_packet"]
    ]
    return {
        "customer_overlap_groups": customer,
        "other_component_differences": conflicts,
        "canonical_source_year_after_balance_year": [
            m for m in canonical if int(m["source_id"][-4:]) > int(m["period_end"][:4])
        ],
        "historical_availability_proven": False,
    }


def independent_calculations():
    cases = json.loads((PACKET / "cases.json").read_bytes())[4:]
    output = []
    for case in cases:
        balances = {
            k: Fraction(Decimal(v["reported_value"])) * v["scale"]
            for k, v in case["customer_receivables"].items()
        }
        days = {}
        for prefix, a, b in (
            ("prior", "prior_opening", "shared_balance"),
            ("current", "shared_balance", "current_closing"),
        ):
            period = case["prior_period"] if prefix == "prior" else case["period"]
            length = (
                date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])
            ).days + 1
            cell = case["source_cells"][prefix + "_amount"]
            revenue = Fraction(Decimal(cell["value"])) * cell["scale"]
            days[prefix] = (balances[a] + balances[b]) / 2 / revenue * length
        values = {
            "prior_turnover_days": days["prior"],
            "current_turnover_days": days["current"],
            "days_increase": days["current"] - days["prior"],
        }
        balance_refs = {
            k: (v["source"]["source_sha256"], v["number_start"], v["number_end"])
            for k, v in case["customer_receivables"].items()
        }
        revenue_refs = {
            k: (v["source_sha256"], v["table_ordinal"], v["row"], v["col"])
            for k, v in case["source_cells"].items()
        }
        prior_refs = [
            balance_refs["prior_opening"],
            balance_refs["shared_balance"],
            revenue_refs["prior_amount"],
        ]
        current_refs = [
            balance_refs["shared_balance"],
            balance_refs["current_closing"],
            revenue_refs["current_amount"],
        ]
        with localcontext() as context:
            context.prec = 80
            for key, value in values.items():
                if abs(
                    Decimal(value.numerator) / Decimal(value.denominator) - Decimal(case[key])
                ) > Decimal("1e-24"):
                    raise ValueError("独立有理数计算与原资料不符")
        output.append(
            {
                "case_id": case["case_id"],
                "fractions": {
                    k: {"numerator": v.numerator, "denominator": v.denominator}
                    for k, v in values.items()
                },
                "difference_sign": "positive" if values["days_increase"] > 0 else "negative",
                "measure_dependency_counts": [
                    len(current_refs),
                    len(prior_refs),
                    len(current_refs + prior_refs),
                ],
                "unique_monetary_inputs": len(set(current_refs + prior_refs)),
                "business_threshold_used": False,
            }
        )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本修订探针禁止网络")):
        rows = check_old_evidence()
        boundaries = engine_boundaries()
        overlap = overlaps(rows)
        calculations = independent_calculations()
    # 对提案明确的五个时点和四个年度，按真实规则目录推导全分母，不执行新政策。
    point_codes = {"R01", "R02", "R03", "R09"}
    denominator = sum(5 if r.code in point_codes else 4 for r in RULES)
    paths = [
        "backend/app/rules/engine.py",
        "backend/app/diligence/inputs.py",
        "backend/app/diligence/analysis.py",
        "backend/app/diligence/protocol.py",
        "backend/app/grounding/text.py",
        "backend/app/diligence/contracts.py",
    ]
    record = {
        "engine_boundaries": boundaries,
        "overlaps": overlap,
        "independent_calculations": calculations,
        "proposed_scope_rule_denominator": denominator,
        "product_source_sha256": {p: digest((ROOT / p).read_bytes()) for p in paths},
        "input_files_sha256": {
            str(p.relative_to(ROOT)).replace("\\", "/"): digest(p.read_bytes())
            for p in [PACKET / "cases.json", OLD / "SHA256SUMS.json"]
        },
        "model_send_attempts": 0,
        "database_connections": 0,
        "new_runtime_admissions": 0,
    }
    raw = json_bytes(record)
    if args.check:
        if (OUT / "evidence.json").read_bytes() != raw:
            raise ValueError("修订依据无法逐字重放")
    else:
        write_new(OUT / "evidence.json", raw)
    sys.stdout.write(
        json.dumps(
            {
                "contract_boundaries_reproduced": 3,
                "customer_overlap_groups": len(overlap["customer_overlap_groups"]),
                "noncustomer_difference_groups": len(overlap["other_component_differences"]),
                "independent_calculations": len(calculations),
                "proposed_scope_rule_denominator": denominator,
                "model_send_attempts": 0,
                "database_connections": 0,
                "new_runtime_admissions": 0,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
