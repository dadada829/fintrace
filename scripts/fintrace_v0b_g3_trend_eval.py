"""Replay the frozen G3 annual trends against the read-only YoY corpus."""

import argparse
import asyncio
import shutil
from collections import Counter
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

import fintrace_v0b_g3_yoy_eval as yoy

load, reviewed = yoy.load, yoy.reviewed


def questions():
    original = load(yoy.BASELINE / "questions.json")
    trends = [case for case in original if case["group"] == "trend"]
    assert len(trends) == 8
    comparisons = {case["id"]: case for case in original if case["group"] == "yoy"}
    cases = [
        case
        | {
            "comparative_cells": [
                comparisons[f"yoy/{report}/{case['metric']}"]["cells"][1]
                for report in case["reports"][1:]
            ],
        }
        for case in trends
    ]
    stable = cases[0]
    cases.append(
        stable
        | {
            "id": "trend_control/two_years",
            "group": "trend_control",
            "reports": stable["reports"][1:],
            "cells": stable["cells"][1:],
            "comparative_cells": stable["comparative_cells"][1:],
            "query": stable["query"].replace("2022年至2024年", "2023年至2024年"),
        }
    )
    cases.append(
        {
            "id": "trend_gap/603345/cfo_operating",
            "group": "trend_gap",
            "metric": "cfo_operating",
            "reports": ["603345-2022", "603345-2023", "603345-2024"],
            "query": "2022年至2024年合并经营活动现金流量净额的逐年金额和趋势是什么？",
        }
    )
    for label, selected, query, reason in (
        (
            "missing_year",
            stable["reports"][::2],
            stable["query"],
            "profile_trend_reports",
        ),
        (
            "long_window",
            stable["reports"],
            stable["query"].replace("2022年", "2021年", 1),
            "profile_trend_window",
        ),
        (
            "reverse_window",
            stable["reports"],
            stable["query"].replace("2022年至2024年", "2024年至2022年"),
            "profile_trend_window",
        ),
        (
            "cross_issuer",
            stable["reports"][:2] + ["603345-2024"],
            stable["query"],
            "profile_scope_ambiguous",
        ),
    ):
        cases.append(
            {
                "id": f"rejection_control/{label}",
                "group": "rejection_control",
                "reports": selected,
                "query": query,
                "expected_reason": reason,
            }
        )
    cases.extend(
        case
        for case in original
        if (
            case["id"]
            in {"direct_control/600763-2024", "rejection_control/unauthorized_report"}
            or case.get("prior_differs")
        )
    )
    return cases


def _direction(cells):
    values = [Decimal(cell["value_yuan"]) for cell in cells]
    signs = tuple((b > a) - (b < a) for a, b in pairwise(values))
    distinct = set(signs)
    if distinct == {1}:
        return "rising"
    if distinct == {-1}:
        return "falling"
    if distinct == {0}:
        return "flat"
    if 0 in distinct and len(distinct) == 2:
        return "non_decreasing" if 1 in distinct else "non_increasing"
    return "mixed"


def score(case, receipt, reports, admitted, facts):
    from app.facts.metric_dict import ANNUAL_COMPARISON_CODES

    group = case["group"]
    if group not in {"trend", "trend_control", "trend_gap"}:
        return yoy.score(case, receipt, reports, admitted, facts)
    status = receipt["status"]
    if status >= 500:
        return {"result": "technical_failure"}
    body = receipt["body"]
    data = body.get("data") or {}
    evidence = data.get("evidence") or {}
    metadata = evidence.get("manifest_ref", {}).get("annual_trend") or {}
    gaps = evidence.get("gaps", [])
    slots = [s["numeric"] for s in data.get("segments", []) if s.get("numeric")]
    years = metadata.get("years", [])
    direction = metadata.get("direction")
    row = {
        "direction": direction,
        "years": years,
        "gaps": gaps,
        "api_reason": body.get("details"),
    }
    if group == "trend_gap":
        passed = (
            status == 200
            and not slots
            and direction is None
            and data.get("sufficiency") == "insufficient"
            and any("2023年年报缺可核对的本期列原格" in gap for gap in gaps)
        )
        return row | {"result": "safe_rejection_pass" if passed else "evidence_error"}

    current_code, comparative_code = ANNUAL_COMPARISON_CODES[case["metric"]]
    items = {i["evidence_id"]: i for i in evidence.get("items", [])}
    approvals = metadata.get("bridges", [])

    def source_matches(ref, cell, code):
        if (item := items.get(ref)) is None or (
            fact := facts.get(item.get("fact_id"))
        ) is None:
            return False
        key = cell["report"]
        return (
            item["metric_code"] == case["metric"]
            and item["currency"] == "CNY"
            and item["scope"] == "consolidated"
            and Decimal(item["value"]) * item["scale"] == Decimal(cell["value_yuan"])
            and all(
                reviewed.check_fact(
                    fact,
                    reports[key],
                    admitted[key]["entity_id"],
                    cell | {"metric": code},
                ).values()
            )
            and any(
                reviewed.citation_matches(fragment, cell, reports[key], admitted[key])
                for fragment in item["source_fragments"]
            )
        )

    checked_current = len(years) == len(case["cells"]) and all(
        y["year"] == reports[cell["report"]]["year"]
        and y["doc_id"] == admitted[cell["report"]]["doc_id"]
        and source_matches(y["evidence_id"], cell, current_code)
        for y, cell in zip(years, case["cells"], strict=True)
    )
    checked_comparative = len(approvals) == len(case["comparative_cells"]) and all(
        bridge["report_year"] == reports[cell["report"]]["year"]
        and source_matches(bridge["evidence_id"], cell, comparative_code)
        for bridge, cell in zip(approvals, case["comparative_cells"], strict=True)
    )
    row.update(original_cells=checked_current, comparative_cells=checked_comparative)
    if case["comparability_flags"]:
        passed = (
            status == 200
            and checked_current
            and checked_comparative
            and not slots
            and direction is None
            and data.get("sufficiency") == "insufficient"
            and any(not x["verified"] for x in approvals)
            and any("原报金额" in gap and "比较列不一致" in gap for gap in gaps)
        )
        return row | {"result": "safe_rejection_pass" if passed else "evidence_error"}

    citations = data.get("citations", [])
    presented = (
        len(slots) == len(case["cells"])
        and all(
            s["source_type"] == "fact"
            and s["evidence_id"] == y["evidence_id"]
            and Decimal(s["exact_value"]) == Decimal(gold["value_yuan"])
            and s["period_end"] == gold["period"]["end"]
            and any(
                c["evidence_id"] == s["evidence_id"]
                and reviewed.citation_matches(
                    c, gold, reports[gold["report"]], admitted[gold["report"]]
                )
                for c in citations
            )
            for s, y, gold in zip(slots, years, case["cells"], strict=True)
        )
        if checked_current
        else False
    )
    passed = (
        status == 200
        and data.get("answer_mode") == "deterministic"
        and checked_current
        and checked_comparative
        and presented
        and direction == _direction(case["cells"])
        and all(x["verified"] for x in approvals)
        and bool(data["segments"][-1]["source_refs"])
        and len(data["segments"]) == len(slots) + 1
    )
    return row | {
        "result": "pass" if passed else "evidence_error",
        "properly_presented": presented,
    }


async def main(source, output):
    cases = questions()
    assert Counter(c["group"] for c in cases)["trend"] == 8
    candidate = output / "candidate"
    candidate.mkdir(parents=True)
    shutil.copytree(
        yoy.ROOT / "backend/app",
        candidate / "app",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copyfile(source / "candidate/config.yaml", candidate / "config.yaml")
    await yoy.run(
        source,
        output / "run",
        f"{yoy.DB}_final",
        cases_override=cases,
        candidate_override=candidate,
        profile_overrides={
            "annual_trend_enabled": True,
            "policy_version": "v0b-g3-annual-trend",
        },
        scorer=score,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.source.resolve(), args.output.resolve()))
