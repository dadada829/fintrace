"""Freeze the signed engineering batch for the shared G1/G2 runner."""

from __future__ import annotations

import argparse
import shutil
from collections import Counter
from pathlib import Path

from fintrace_v0b_reviewed_eval import ROOT, freeze_runtime, load, save, sha


def freeze(source: Path, signoff: Path, out: Path) -> None:
    reference = source / "reference.json"
    roster = source / "handoff.json"
    packet, handoff, review = load(reference), load(roster), load(signoff)
    if (
        review["status"] != "owner_review_passed"
        or review["reference_sha256"] != sha(reference)
        or packet["handoff_sha256"] != sha(roster)
    ):
        raise ValueError("The review does not bind the current reference and source roster")
    registered = {
        (issuer["code"], report["year"]): (issuer, report)
        for issuer in handoff["issuers"]
        if issuer["role"] == "proposed_primary"
        for report in issuer["reports"]
    }
    accepted = {(report["issuer_code"], report["report_year"]) for report in packet["reports"]}
    if accepted != set(registered) or len(accepted) != len(packet["reports"]):
        raise ValueError("The signed reference does not cover exactly the primary reports")

    reports, cases = [], []
    for report in packet["reports"]:
        code, year = report["issuer_code"], report["report_year"]
        issuer, original = registered[code, year]
        path = (source / original["file"]).resolve()
        if (
            not path.is_relative_to(source.resolve())
            or sha(path) != original["sha256"]
            or original["sha256"] != report["pdf_sha256"]
        ):
            raise ValueError(f"Source PDF does not match the reviewed reference: {code}-{year}")
        report_id = f"{code}-{year}"
        reports.append(
            {
                "id": report_id,
                "path": path.relative_to(ROOT).as_posix(),
                "sha256": original["sha256"],
                "issuer": code,
                "name": issuer["name"],
                "year": year,
                "namespace": {"SZSE": "cn-szse", "SSE": "cn-sse"}[issuer["exchange"]],
                "authority": original["url"],
            }
        )
        available = report["direct"] | report["opening_witnesses"]
        for group in ("direct", "derived"):
            for metric, answer in report[group].items():
                inputs = (
                    [answer]
                    if group == "direct"
                    else [available[item["key"]] for item in answer["inputs"]]
                )
                cases.append(
                    {
                        "id": f"{report_id}/{metric}",
                        "report": report_id,
                        "group": group,
                        "metric": metric,
                        "query": f"{year}年合并口径{answer['label']}是多少？",
                        "missing_currency_witnesses": [
                            cell["id"] for cell in inputs if cell["currency"] != "CNY"
                        ],
                        "expected": answer,
                        "input_cells": inputs,
                    }
                )
    counts = Counter((case["group"], bool(case["missing_currency_witnesses"])) for case in cases)
    if counts != Counter(
        {
            ("direct", False): 280,
            ("direct", True): 40,
            ("derived", False): 112,
            ("derived", True): 16,
        }
    ):
        raise ValueError(f"Unexpected frozen denominator: {counts}")

    evidence = out / "review"
    evidence.mkdir(parents=True)
    for path in (reference, source / "reference.md", roster, signoff):
        shutil.copy2(path, evidence / path.name)
    shutil.copy2(__file__, evidence / "freeze.py")
    save(out / "questions.json", cases)
    save(
        out / "currency-review.json",
        {
            "policy": (
                "Only explicit CNY presentation evidence in the original reference is eligible."
            ),
            "missing_currency_cases": {
                case["id"]: case["missing_currency_witnesses"]
                for case in cases
                if case["missing_currency_witnesses"]
            },
        },
    )
    save(
        out / "manifest.json",
        freeze_runtime(out)
        | {
            "batch": "fintrace-v1-20261206-reviewed-engineering",
            "reports": reports,
            "review_files": {path.name: sha(path) for path in sorted(evidence.iterdir())},
            "questions_sha256": sha(out / "questions.json"),
            "currency_review_sha256": sha(out / "currency-review.json"),
            "counts": {
                group: {
                    "eligible": counts[group, False],
                    "missing_evidence": counts[group, True],
                }
                for group in ("direct", "derived")
            },
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("signoff", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    freeze(args.source, args.signoff, args.out)
