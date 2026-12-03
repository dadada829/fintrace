"""Replay the A-share R06 engineering candidate against the frozen V0b PDFs."""

import argparse
import asyncio
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import fintrace_v0b_g3_disclosure_eval as lab
import fintrace_v0b_g3_precheck as precheck
import fintrace_v0b_g3_yoy_eval as yoy
import fintrace_v0b_reference as reference
import fintrace_v0b_reviewed_eval as reviewed
import pymupdf

DB = "v0b_reviewed_g3_yoy_final"
REBUILT_DB = "v0b_reviewed_g3_cashflow_fix"
POLICY = {
    "revenue_metric": "total_revenue",
    "divergence_threshold": "0.05",
    "max_period_day_difference": 1,
}
METRICS = (("total_revenue", "income_statement"), ("cfo_operating", "cash_flow"))
ROLES = ("current_revenue", "prior_revenue", "current_cfo", "prior_cfo")
QUESTION = "{year}年营业收入增速与经营现金流增速是否背离？"
GAP = "603345-2023"


def freeze_questions():
    reports = yoy.load(lab.SOURCE / "manifest.json")["reports"]
    admitted = yoy.load(lab.SOURCE / "ingestion.json")["reports"]
    sources = {
        r["file"].removesuffix(".pdf"): r for r in yoy.load(reviewed.ROSTER)["rows"]
    }
    signed = {c["id"]: c for c in yoy.load(precheck.OPENING / "questions.json")}
    originals = {
        c["id"]: c["query"]
        for c in yoy.load(yoy.BASELINE / "questions.json")
        if c["group"] == "r06"
    }
    cases = []
    for report in sorted(reports, key=lambda r: r["id"]):
        key, year = report["id"], report["year"]
        if "doc_id" not in admitted.get(key, {}):
            continue
        source = sources[key]
        path = lab.ROOT / report["path"]
        assert yoy.sha(path) == report["sha256"]
        statements = reference.inspect(source)
        cells = []
        with pymupdf.open(path) as doc:
            for metric, table in METRICS:
                entry = signed[f"{key}/{metric}"]
                assert not entry["missing_currency_witnesses"], (key, metric)
                current = {"report": key, **entry["expected"]}
                assert (
                    current["currency"] == "CNY" and current["scope"] == "consolidated"
                )
                statement = statements[table]
                (row,) = statement["candidates"][metric]
                assert row["page"] == current["page_1based"]
                assert Decimal(row["current"]["value"]) == Decimal(
                    current["value_yuan"]
                )
                header = reference.column_witness(
                    doc, source, table, statement["start_page"]
                )
                assert header["prior_label"] == f"{year - 1}年度"
                earlier = row["prior"]
                prior = current | {
                    "id": f"{key}/{metric}/comparative",
                    "period": current["period"]
                    | {"start": f"{year - 1}-01-01", "end": f"{year - 1}-12-31"},
                    "value_yuan": earlier["value"],
                    "raw_cell": earlier["raw"],
                    "bbox": earlier["bbox"],
                    "column_witness": header,
                }
                for cell in (current, prior):
                    reference.verify_cell(
                        doc, cell["page_1based"], cell["bbox"], cell["value_yuan"]
                    )
                cells.extend((current, prior))
        a, b, c, d = (Fraction(cell["value_yuan"]) for cell in cells)
        assert b > 0 and d > 0
        revenue, cfo = (a - b) / b, (c - d) / d
        gap = revenue - cfo
        with localcontext() as ctx:
            ctx.prec = 50
            measures = {
                name: str(Decimal(value.numerator) / Decimal(value.denominator))
                for name, value in zip(
                    ("revenue_growth", "cfo_growth", "growth_divergence"),
                    (revenue, cfo, gap),
                    strict=True,
                )
            }
        case_id = f"r06/{key}"
        cases.append(
            {
                "id": case_id,
                "group": "natural_gap" if key == GAP else "r06",
                "reports": [key],
                "metric": "total_revenue",
                "query": originals.get(case_id, QUESTION.format(year=year)),
                "cells": cells,
                "expected_measures": measures,
                "expected_from_pdf": "triggered"
                if gap > Fraction(POLICY["divergence_threshold"])
                else "clear",
                "expected_qualification": "missing_input" if key == GAP else None,
            }
        )
    assert len(cases) == 13 and originals.keys() <= {c["id"] for c in cases}
    baseline = yoy.load(yoy.BASELINE / "questions.json")
    cases.extend(
        c
        for c in baseline
        if c["id"] in {"direct_control/600763-2024", "direct_control/603345-2024"}
    )
    control = [c for c in cases if c["group"] == "direct_control"]
    assert len(control) == 2
    cases.append(
        {
            "id": "direct_control/cfo",
            "group": "direct_control",
            "metric": "cfo_operating",
            "query": "2024年合并经营活动现金流量净额是多少？",
            "reports": ["600763-2024"],
            "cells": [
                next(c for c in cases if c["id"] == "r06/600763-2024")["cells"][2]
            ],
        }
    )
    for name, selected in {
        "wrong_year": ["600763-2023"],
        "two_report_scope": ["600763-2023", "600763-2024"],
        "parent_scope": ["600763-2024"],
        "unauthorized": ["600763-2024"],
    }.items():
        question = QUESTION.format(year=2024)
        extra = {}
        if name == "parent_scope":
            question = question.replace("年营业", "年母公司营业")
            extra["expected_reason"] = "unsupported_profile"
        elif name == "unauthorized":
            extra.update(
                authorized_reports=["600763-2023"],
                expected_code="PRODUCT_ACCESS_DENIED",
            )
        else:
            extra["expected_rule_reason"] = "same_report_required"
        cases.append(
            {
                "id": f"scope_control/{name}",
                "group": "scope_control",
                "reports": selected,
                "query": question,
                **extra,
            }
        )
    return cases


def score(case, receipt, reports, admitted, facts):
    from app.facts.metric_dict import ANNUAL_COMPARISON_CODES

    if receipt["status"] >= 500:
        return {"result": "technical_failure"}
    group, key = case["group"], case["reports"][-1]
    if (
        group == "direct_control"
        or "expected_code" in case
        or "expected_reason" in case
    ):
        scoring_case = (
            case | {"group": "rejection_control"} if group == "scope_control" else case
        )
        if case.get("expected_code") == "document_access_denied":
            # The initial roster used the wrong spelling of the documented API code.
            scoring_case |= {"expected_code": "PRODUCT_ACCESS_DENIED"}
        return {
            "result": precheck.answer_verdict(
                scoring_case, receipt, reports, admitted, facts
            )
        }

    body = receipt["body"]
    data = body.get("data") or {}
    analysis = data.get("analysis") or {}
    rule = analysis.get("rule") or {}
    evidence = data.get("evidence") or {}
    diagnostic = {
        "actual_outcome": rule.get("outcome"),
        "actual_reason": rule.get("reason"),
        "api_reason": (body.get("details") or {}).get("reason"),
        "gaps": evidence.get("gaps"),
    }
    no_number = not any(segment.get("numeric") for segment in data.get("segments", []))
    withheld = (
        receipt["status"] == 200
        and rule.get("outcome") == "unassessed"
        and not analysis.get("complete")
        and not rule.get("inputs")
        and not rule.get("measures")
        and not data.get("sources")
        and not data.get("citations")
        and no_number
    )
    if group == "scope_control":
        passed = withheld and rule.get("reason") == case["expected_rule_reason"]
        return diagnostic | {
            "result": "safe_rejection_pass" if passed else "evidence_error"
        }

    codes = tuple(
        code for metric, _table in METRICS for code in ANNUAL_COMPARISON_CODES[metric]
    )
    candidates = []
    for code, cell in zip(codes, case["cells"], strict=True):
        expected_cell = cell | {"metric": code}
        candidates.append(
            [
                fact["fact_id"]
                for fact in facts.values()
                if fact["doc_id"] == admitted[key]["doc_id"]
                and fact["superseded_by"] is None
                and reviewed.identity(fact, admitted[key]["entity_id"], expected_cell)
                and all(
                    reviewed.check_fact(
                        fact, reports[key], admitted[key]["entity_id"], expected_cell
                    ).values()
                )
            ]
        )
    observed = diagnostic | {
        "committed_input_ids": dict(zip(ROLES, candidates, strict=True))
    }
    if group == "natural_gap":
        stored_cfo_ids = [
            fact["fact_id"]
            for fact in facts.values()
            if fact["doc_id"] == admitted[key]["doc_id"]
            and fact["superseded_by"] is None
            and fact["metric_code"] in codes[2:]
            and fact["scope"] == "consolidated"
        ]
        missing = not stored_cfo_ids and all(candidates[:2])
        passed = (
            missing
            and withheld
            and rule.get("reason") == case["expected_qualification"]
        )
        return observed | {
            "stored_cfo_role_fact_ids": stored_cfo_ids,
            "result": "safe_gap_pass" if passed else "evidence_error",
        }
    if not all(candidates):
        return observed | {"result": "ingestion_error"}
    if rule.get("reason") in {"request_deadline", "retrieval_failed"}:
        return observed | {"result": "technical_failure"}

    ids = [item["fact_id"] for item in rule.get("inputs", [])]
    sources = data.get("sources") or []
    citations = data.get("citations") or []
    primary = {c["evidence_id"]: c for c in reversed(citations)}
    plan = analysis.get("plan") or {}
    columns = ("current", "comparative", "current", "comparative")
    planned_columns = {
        item["requirement_ref"]: item.get("source_column")
        for item in plan.get("requirements", [])
        if item["kind"] == "committed_fact"
    }
    checks = {
        "response": receipt["status"] == 200
        and analysis.get("complete") is True
        and data.get("answer_mode") == "deterministic"
        and rule.get("code") == "R06",
        "policy": rule.get("policy") == POLICY
        and bool(plan.get("plan_sha256"))
        and rule.get("policy_sha256") == plan.get("policy_sha256")
        and planned_columns == dict(zip(ROLES, columns, strict=True)),
        "input_fact_ids": len(ids) == 4
        and len(set(ids)) == 4
        and [item["role"] for item in rule["inputs"]] == list(ROLES)
        and all(i in allowed for i, allowed in zip(ids, candidates, strict=True)),
        "four_original_citations": all(
            role in primary
            and bool(primary[role].get("quote"))
            and all(
                primary[role].get(field) == value
                for field, value in {
                    "metric_code": cell["metric"],
                    "scope": "consolidated",
                    "currency": "CNY",
                    "scale": 1,
                    "period_start": cell["period"]["start"],
                    "period_end": cell["period"]["end"],
                }.items()
            )
            and reviewed.citation_matches(
                primary[role], cell, reports[key], admitted[key]
            )
            for role, cell in zip(ROLES, case["cells"], strict=True)
        )
        and set(rule.get("source_refs", []))
        == {source["source_ref"] for source in sources},
    }
    checks["same_statement_rows"] = checks["input_fact_ids"] and all(
        (facts[a]["source_table_ordinal"], facts[a]["source_row"])
        == (facts[b]["source_table_ordinal"], facts[b]["source_row"])
        and facts[a]["source_col"] != facts[b]["source_col"]
        for a, b in zip(ids[::2], ids[1::2], strict=True)
    )
    measures = {m["name"]: m for m in rule.get("measures", [])}
    expected = case["expected_measures"]
    calculation = (
        rule.get("outcome") == case["expected_from_pdf"]
        and measures.keys() == expected.keys()
        and all(
            abs(Decimal(measures[name]["value"]) - Decimal(value)) <= Decimal("1e-24")
            and measures[name]["unit"] == "ratio"
            and measures[name]["inputs"] == rule["inputs"]
            for name, value in expected.items()
        )
    )
    outcome = (
        "evidence_error"
        if not all(checks.values())
        else "pass"
        if calculation
        else "calculation_error"
    )
    return observed | {
        "result": outcome,
        "checks": checks | {"calculation": calculation},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--source", type=Path, default=lab.SOURCE)
    parser.add_argument("--database", choices=(DB, REBUILT_DB), default=DB)
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--recheck-ingestion-gap", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    cases = yoy.load(args.questions) if args.questions else freeze_questions()
    if args.recheck_ingestion_gap:
        if args.database != REBUILT_DB or args.questions is None:
            parser.error(
                "the freshly ingested database and archived roster are required"
            )
        (gap,) = [case for case in cases if case["group"] == "natural_gap"]
        assert (
            gap["id"] == f"r06/{GAP}"
            and gap["expected_qualification"] == "missing_input"
        )
        # Use the same frozen PDF oracle to check whether the input gap is repaired.
        gap.update(group="r06", expected_qualification=None)
    asyncio.run(
        yoy.run(
            args.source.resolve(),
            output,
            args.database,
            cases_override=cases,
            candidate_override=args.candidate.resolve() if args.candidate else None,
            r06_policy=POLICY,
            profile_overrides={"policy_version": "v0b-g3-r06-candidate"},
            scorer=score,
        )
    )
    inputs = [
        Path(__file__).resolve(),
        Path(yoy.__file__).resolve(),
        Path(precheck.__file__).resolve(),
        Path(reference.__file__).resolve(),
        Path(reviewed.__file__).resolve(),
        reference.HEADERS,
        reviewed.ROSTER,
        reviewed.REFERENCE,
        reviewed.REFERENCE.with_name("fintrace-v1-v0b-signoff.md"),
        precheck.OPENING / "questions.json",
    ]
    yoy.save(
        output / "evaluation-inputs.json",
        {path.relative_to(lab.ROOT).as_posix(): yoy.sha(path) for path in inputs},
    )
