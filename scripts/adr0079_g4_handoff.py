"""Prepare G4 independent review forms and verify the returned freeze receipt."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.adr0079_m0_score import Manifest, g4_preflight
from scripts.p3_gold_contract import (
    Digest,
    StrictModel,
    Text,
    canonical_sha256,
    content_sha256,
    read_json,
)

DOCS = ROOT / "docs/evaluation/answer/memory-v2"
WORKSHEET = DOCS / "g4-independent-review-draft-v1.json"
SOURCES = DOCS / "g4-independent-source-roster-v1.json"
GROUPS = ("exact_entity", "multifocus", "complex_intent", "recall", "ambiguity")


class Approval(StrictModel):
    person_id: Text
    signed_on: str

    @field_validator("signed_on")
    @classmethod
    def iso_date(cls, value: str) -> str:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError("签收日期使用 YYYY-MM-DD")
        return value


class Custodian(Approval):
    exposure_checked_scope: Text
    eligible_report_ids: Annotated[list[Text], Field(min_length=1)]


class IndependentApproval(Approval):
    independent_of_candidate_changes: Literal[True]


class ReviewReceipt(StrictModel):
    schema_version: Literal["fintrace-g4-independent-return-v1"]
    worksheet_sha256: Digest
    source_roster_sha256: Digest
    custodian: Custodian
    annotator: IndependentApproval
    reviewer: IndependentApproval
    gold_location: Text
    gold_sha256: Digest
    scoring_manifest_sha256: Digest
    approved_case_ids: Annotated[list[Text], Field(min_length=1)]
    excluded_cases: dict[Text, Text]
    disagreements: Text


def load_inputs(worksheet_path: Path, roster_path: Path) -> tuple[dict, dict, dict]:
    worksheet_bytes, roster_bytes = worksheet_path.read_bytes(), roster_path.read_bytes()
    worksheets, roster = read_json(worksheet_bytes), read_json(roster_bytes)
    binding = {
        "worksheet_sha256": content_sha256(worksheet_bytes),
        "source_roster_sha256": content_sha256(roster_bytes),
    }
    if (
        not isinstance(worksheets, dict)
        or worksheets.get("schema_version") != "fintrace-g4-independent-review-workbook-v1"
        or not isinstance(roster, dict)
        or roster.get("schema_version") != "fintrace-g4-source-review-v1"
    ):
        raise ValueError("题册或来源清单格式无效")
    if worksheets["source_roster_sha256"] != binding["source_roster_sha256"]:
        raise ValueError("来源清单摘要与题册绑定不一致")
    source_rows = [
        (
            report["report_id"],
            {
                "issuer_code": issuer["code"],
                "year": report["report_year"],
                "sha256": report["sha256"],
            },
        )
        for issuer in roster["issuers"]
        if issuer["role"] == "candidate"
        for report in issuer["reports"]
    ]
    reports = dict(source_rows)
    cases = {case["id"]: case for case in worksheets["cases"]}
    if (
        len(reports) != len(source_rows)
        or len(cases) != len(worksheets["cases"])
        or any(
            not set(case["initial_authorized_reports"]) <= reports.keys() for case in cases.values()
        )
    ):
        raise ValueError("题册有重复编号或使用了未登记原件")
    return binding, cases, reports


def _source_families(case: dict, reports: dict) -> tuple[list[str], list[str]]:
    sources = [reports[report_id] for report_id in case["initial_authorized_reports"]]
    return (
        sorted({source["issuer_code"] for source in sources}),
        sorted({f"{source['issuer_code']}-{source['year']}" for source in sources}),
    )


def prepare_forms(binding: dict, cases: dict, reports: dict) -> tuple[dict, dict, dict]:
    gold_form = {
        "schema_version": "fintrace-g4-independent-gold-form-v1",
        **binding,
        "cases": [
            {
                "id": case_id,
                "score_step": case["score_step"],
                "report_ids": case["initial_authorized_reports"],
                "steps": [
                    {"step": step["step"], "expected": None, "source_cells": [], "notes": None}
                    for step in case["steps"]
                ],
                "allowed": None,
                "gold_episode_ids": [],
                "case_notes": None,
            }
            for case_id, case in cases.items()
        ],
    }
    scoring_cases = []
    for case_id, case in cases.items():
        issuers, materials = _source_families(case, reports)
        scoring_cases.append(
            {
                "id": case_id,
                "split": "holdout",
                "script_family": case["script_family"],
                "issuer_families": issuers,
                "material_families": materials,
                "exposure": None,
                "group": case["group"],
                "expected": None,
                "allowed": None,
                "gold_episode_ids": [],
                "fast_path": case["fast_path_pair_candidate"],
            }
        )
    manifest = {"schema_version": "adr0079-m0-manifest-v1", "cases": scoring_cases}
    receipt = {
        "schema_version": "fintrace-g4-independent-return-v1",
        **binding,
        "custodian": {
            "person_id": None,
            "signed_on": None,
            "exposure_checked_scope": None,
            "eligible_report_ids": list(reports),
        },
        "annotator": {
            "person_id": None,
            "signed_on": None,
            "independent_of_candidate_changes": None,
        },
        "reviewer": {
            "person_id": None,
            "signed_on": None,
            "independent_of_candidate_changes": None,
        },
        "gold_location": None,
        "gold_sha256": None,
        "scoring_manifest_sha256": None,
        "approved_case_ids": [],
        "excluded_cases": {},
        "disagreements": None,
    }
    return gold_form, manifest, receipt


def verify_return(binding: dict, cases: dict, reports: dict, receipt: ReviewReceipt) -> dict:
    if any(getattr(receipt, key) != value for key, value in binding.items()):
        raise ValueError("签收回执与送审题册或来源清单摘要不一致")
    if (
        receipt.annotator.person_id.strip().casefold()
        == receipt.reviewer.person_id.strip().casefold()
    ):
        raise ValueError("独立标注和复核须由不同人员签收")
    if receipt.reviewer.signed_on < receipt.annotator.signed_on:
        raise ValueError("复核日期早于独立标注日期")
    approved, excluded = set(receipt.approved_case_ids), set(receipt.excluded_cases)
    if (
        len(approved) != len(receipt.approved_case_ids)
        or approved & excluded
        or approved | excluded != cases.keys()
    ):
        raise ValueError("签收和排除须逐项覆盖送审题册，且编号只能出现一次")
    eligible = set(receipt.custodian.eligible_report_ids)
    if (
        len(eligible) != len(receipt.custodian.eligible_report_ids)
        or not eligible <= reports.keys()
        or any(
            not set(cases[case_id]["initial_authorized_reports"]) <= eligible
            for case_id in approved
        )
    ):
        raise ValueError("已签题使用了未签收或未登记的年报")
    families = {
        group: len(
            {cases[key]["script_family"] for key in approved if cases[key]["group"] == group}
        )
        for group in GROUPS
    }
    return {
        **binding,
        "return_metadata_verified": True,
        "approved_cases": dict(sorted(Counter(cases[key]["group"] for key in approved).items())),
        "approved_script_families": families,
        "missing_families": {group: max(0, 12 - count) for group, count in families.items()},
        "approved_report_count": len(eligible),
        "excluded_case_ids": sorted(excluded),
        "private_payload_verified": False,
    }


def verify_private_payload(
    cases: dict, reports: dict, receipt: ReviewReceipt, gold_path: Path, manifest_path: Path
) -> dict:
    gold_bytes = gold_path.read_bytes()
    if content_sha256(gold_bytes) != receipt.gold_sha256:
        raise ValueError("标准答案文件与签收摘要不一致")
    manifest_bytes = manifest_path.read_bytes()
    if content_sha256(manifest_bytes) != receipt.scoring_manifest_sha256:
        raise ValueError("正式判分题单与签收摘要不一致")
    manifest = Manifest.model_validate(read_json(manifest_bytes))
    holdout = {entry.id: entry for entry in manifest.cases if entry.split == "holdout"}
    if holdout.keys() != set(receipt.approved_case_ids) or any(
        (entry.group, entry.script_family) != (cases[key]["group"], cases[key]["script_family"])
        or (sorted(entry.issuer_families), sorted(entry.material_families))
        != _source_families(cases[key], reports)
        for key, entry in holdout.items()
    ):
        raise ValueError("正式题单的编号、分组、脚本族或来源族偏离签收范围")
    gold = read_json(gold_bytes)
    if (
        not isinstance(gold, dict)
        or gold.get("schema_version") != "fintrace-g4-independent-gold-form-v1"
        or gold.get("worksheet_sha256") != receipt.worksheet_sha256
        or gold.get("source_roster_sha256") != receipt.source_roster_sha256
    ):
        raise ValueError("标准答案的内部绑定与签收题册不一致")
    gold_cases = {case["id"]: case for case in gold["cases"]}
    if len(gold_cases) != len(gold["cases"]) or gold_cases.keys() != cases.keys():
        raise ValueError("标准答案的题号与送审题册不一致")
    for case_id, entry in holdout.items():
        labels = gold_cases[case_id]
        original = cases[case_id]
        steps = {step["step"]: step for step in labels["steps"]}
        if (
            len(steps) != len(labels["steps"])
            or steps.keys() != {step["step"] for step in original["steps"]}
            or labels["score_step"] != original["score_step"]
        ):
            raise ValueError(f"{case_id}：标准答案步骤与送审题册不一致")
        expected = steps[original["score_step"]]["expected"]
        if (
            canonical_sha256(expected) != canonical_sha256(entry.expected)
            or labels["allowed"] != entry.allowed
            or set(labels["gold_episode_ids"]) != set(entry.gold_episode_ids)
        ):
            raise ValueError(f"{case_id}：正式判分题单与封存标准答案不一致")
    return {"private_payload_verified": True, "holdout_preflight": g4_preflight(manifest)}


def _write(path: Path, payload: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worksheet", type=Path, default=WORKSHEET)
    parser.add_argument("--sources", type=Path, default=SOURCES)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("prepare").add_argument("output", type=Path)
    verify = modes.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--gold", type=Path)
    verify.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    try:
        binding, cases, reports = load_inputs(args.worksheet, args.sources)
        if args.mode == "prepare":
            gold, manifest, receipt = prepare_forms(binding, cases, reports)
            args.output.mkdir(parents=True, exist_ok=False)
            _write(args.output / "gold-form.json", gold)
            _write(args.output / "scoring-manifest-form.json", manifest)
            _write(args.output / "return-form.json", receipt)
            print(json.dumps({**binding, "cases": len(cases), "reports": len(reports)}, indent=2))
            return
        if (args.gold is None) != (args.manifest is None):
            parser.error("--gold 与 --manifest 需要同时提供")
        receipt = ReviewReceipt.model_validate(read_json(args.receipt.read_bytes()))
        result = verify_return(binding, cases, reports, receipt)
        if args.gold is not None:
            result.update(verify_private_payload(cases, reports, receipt, args.gold, args.manifest))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
