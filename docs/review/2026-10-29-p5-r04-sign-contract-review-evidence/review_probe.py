"""ADR-0066只读审查：真实符号、容差、旧版本基线与当前接线。"""

# ruff: noqa: E402, T201
import ast
import hashlib
import inspect
import json
import socket
import sys
from dataclasses import asdict
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from pydantic import ValidationError
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases

from app.diligence.analysis import analyze_diligence, render_diligence
from app.diligence.contracts import CellSource, SnapshotFact
from app.diligence.inputs import DiligenceInputs
from app.facts.calculations import check_equation
from app.rules.engine import RuleResult
from app.rules.equations import as_fact_view, decimal_context

SOURCE = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-evidence"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    path = BASE / name
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("禁止覆盖审查现场")
    path.write_bytes(raw)


def sign_probes():
    reviewed, _, decision_sha = reviewed_cases()
    rows = []
    for key in ("sap-2025", "sap-2024"):
        proof = json.loads((SOURCE / (key + "-source-cells.json")).read_bytes())
        old = DiligenceInputs.model_validate_json(
            (
                ROOT / f"docs/review/2026-10-29-p5-sap-r01-admission-evidence/{key}/inputs.json"
            ).read_bytes()
        )
        for case in reviewed:
            if case.get("rule") != "R04" or case["cells"][0]["source_key"] != key:
                continue
            facts = []
            for prepared, metric in zip(
                case["cells"], ("total_revenue", "cost_of_revenue", "gross_profit"), strict=True
            ):
                actual = next(
                    r
                    for r in proof["cells"]
                    if (r["source"]["row"], r["source"]["col"])
                    == (prepared["row"], prepared["col"])
                )
                source = CellSource.model_validate(actual["source"])
                if source.cell_value != Decimal(prepared["displayed_value"]):
                    raise ValueError("复核原格不一致")
                facts.append(
                    SnapshotFact(
                        fact_id=uuid5(
                            NAMESPACE_URL, "adr0066-review:" + case["case_id"] + ":" + metric
                        ),
                        entity_id=old.target.snapshot.analysis.entity_id,
                        metric_code=metric,
                        scope="consolidated",
                        period={
                            "kind": "duration",
                            "end": case["period_end_start"][0],
                            "start": case["period_end_start"][1],
                        },
                        unit="million",
                        scale=1000000,
                        currency="EUR",
                        value=source.cell_value,
                        label=prepared["row_text"][0],
                        extractor="rule",
                        confidence="1",
                        unit_source="table",
                        period_precision="exact",
                        xbrl_agreement="no_data",
                        source_authority="unknown",
                        source_format="html_table",
                        source=source,
                    )
                )
            revenue, cost, gross = facts
            altered = cost.model_dump(mode="json")
            altered["value"] = str(-cost.value)
            try:
                SnapshotFact.model_validate(altered)
            except ValidationError as exc:
                rejected = any("事实原值与源格数值不一致" in e["msg"] for e in exc.errors())
            else:
                raise ValueError("篡改成本事实未被拒绝")
            with localcontext(decimal_context(old.policy.equations.decimal)):
                r, c, g = [f.value * f.scale for f in facts]
                residual = r - (-c + g)
                tolerance = Decimal("0.000001") * max(abs(r), abs(-c + g))
                existing = check_equation(
                    "R04",
                    as_fact_view(revenue),
                    [as_fact_view(cost), as_fact_view(gross)],
                    expected_parts=2,
                )
                reversed_side = check_equation(
                    "R04",
                    as_fact_view(gross),
                    [as_fact_view(revenue), as_fact_view(cost)],
                    expected_parts=2,
                )
            if (residual, tolerance) != (
                Decimal(case["calculation"]["residual_eur"]),
                Decimal(case["calculation"]["existing_relative_tolerance_eur"]),
            ):
                raise ValueError("六视图算式与已签收准备不一致")
            rows.append(
                {
                    "case_id": case["case_id"],
                    "source_sha256": cost.source.file_sha256,
                    "cost_raw": str(cost.value),
                    "normalized_cost_eur": str(-c),
                    "positive_fact_rejected": rejected,
                    "intended_residual_eur": str(residual),
                    "intended_tolerance_eur": str(tolerance),
                    "legacy_raw_negative_equation": asdict(existing),
                    "wrong_reversed_equation": asdict(reversed_side),
                    "reversed_tolerance_differs": tolerance != reversed_side.tolerance,
                    "reversed_residual_differs": residual != reversed_side.residual,
                }
            )
    return rows, decision_sha


def legacy_baselines():
    paths = (
        "docs/review/2026-10-18-p5-development-expansion/offline/adbe-2024/inputs.json",
        "docs/review/2026-10-29-p5-sap-reviewed-cash-admission-evidence/sap-2025/inputs.json",
        "docs/review/2026-10-29-p5-r10-signed-profile-workflow-evidence/inputs.json",
    )
    baselines = []
    for index, path in enumerate(paths, 1):
        raw = (ROOT / path).read_bytes()
        value = DiligenceInputs.model_validate_json(raw)
        report = analyze_diligence(value)
        rendered = render_diligence(report).markdown.encode()
        serialized = report.model_dump_json().encode()
        prefix = f"legacy-v{index}"
        for name, data in (
            (prefix + "-report.json", serialized),
            (prefix + "-report.md", rendered),
        ):
            target = BASE / name
            if target.exists() and target.read_bytes() != data:
                raise ValueError("旧版本基线变化")
            target.write_bytes(data)
        baselines.append(
            {
                "input_path": path,
                "schema_version": value.schema_version,
                "input_bytes_sha256": sha(raw),
                "input_sha256": value.sha256,
                "policy_sha256": value.policy.sha256,
                "canonical_input_sha256": sha(value.model_dump_json().encode()),
                "replayed_report_bytes_sha256": sha(serialized),
                "replayed_markdown_bytes_sha256": sha(rendered),
            }
        )
    sample = DiligenceInputs.model_validate_json((ROOT / paths[1]).read_bytes())
    old_rule = next(r for r in analyze_diligence(sample).rules if r.code == "R04")
    data = old_rule.model_dump(mode="json")
    data["version"] = "4"
    try:
        RuleResult.model_validate(data)
    except ValidationError:
        version_four_requires_contract_change = True
    else:
        raise ValueError("当前规则版本界限与审查假设不同")
    return baselines, version_four_requires_contract_change


def current_wiring():
    files = {}
    for name in ("store.py", "analysis.py", "inputs.py"):
        path = ROOT / "backend/app/diligence" / name
        files[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    tree = ast.parse((ROOT / "backend/app/diligence/store.py").read_text(encoding="utf-8"))
    register = next(
        n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "register_inputs"
    )
    import app.diligence.analysis as analysis

    prepare = inspect.getsource(analysis.prepare_draft)
    render = inspect.getsource(analysis.render_diligence)
    narrative_call = "verify_text_numbers(qualification.source, inputs)"
    return {
        "source_files": files,
        "register_inputs_keyword_contexts": [arg.arg for arg in register.args.kwonlyargs],
        "qualification_renderer_uses_narrative_source": narrative_call in prepare,
        "markdown_financial_numbers_require_bound_claims": 'raise ValueError("报告包含未绑定数字")'
        in render,
    }


def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("审查禁止联网")):
        rows, decision_sha = sign_probes()
        baselines, new_version = legacy_baselines()
    result = {
        "reviewed_adr_sha256": sha((BASE / "adr-before.md").read_bytes()),
        "review_decision_sha256": decision_sha,
        "source_sign_probes": rows,
        "legacy_baselines": baselines,
        "current_wiring": current_wiring(),
        "positive_fact_rejections": sum(r["positive_fact_rejected"] for r in rows),
        "reversed_tolerance_changes": sum(r["reversed_tolerance_differs"] for r in rows),
        "reversed_residual_changes": sum(r["reversed_residual_differs"] for r in rows),
        "new_rule_version_requires_contract_update": new_version,
        "database_writes": 0,
        "model_calls": 0,
        "product_code_changes": 0,
    }
    save("result.json", result)
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if k not in ("source_sign_probes", "legacy_baselines", "current_wiring")
            }
        )
    )


if __name__ == "__main__":
    main()
