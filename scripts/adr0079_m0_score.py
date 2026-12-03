"""Score frozen conversation-memory cases from first-pass offline observations."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Annotated, Literal

from pydantic import Field, JsonValue, model_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.p3_gold_contract import Digest, StrictModel, Text, canonical_sha256, read_json

Split = Literal["development", "calibration", "holdout"]
Group = Literal[
    "v1", "exact_entity", "multifocus", "complex_intent", "recall", "ambiguity", "safety"
]
Checkpoint = Literal["recall", "external", "consume", "publish"]
Milliseconds = Annotated[int, Field(ge=0)]
_G4_GROUPS: tuple[Group, ...] = (
    "exact_entity",
    "multifocus",
    "complex_intent",
    "recall",
    "ambiguity",
)
_G4_MIN_SCRIPT_FAMILIES = 12


class Case(StrictModel):
    id: Text
    split: Split
    script_family: Text
    issuer_families: Annotated[list[Text], Field(min_length=1)]
    material_families: Annotated[list[Text], Field(min_length=1)]
    exposure: Literal["seen", "unseen"]
    group: Group
    expected: Annotated[dict[Text, JsonValue], Field(min_length=1)]
    allowed: dict[Checkpoint, list[Text]] = Field(default_factory=dict)
    gold_episode_ids: list[Text] = Field(default_factory=list)
    fast_path: bool = False

    @model_validator(mode="after")
    def check_gold(self) -> Case:
        gold = set(self.gold_episode_ids)
        if self.split == "holdout" and self.exposure != "unseen":
            raise ValueError(f"{self.id}: holdout contains exposed data")
        if len(gold) != len(self.gold_episode_ids) or not gold <= set(
            self.allowed.get("recall", [])
        ):
            raise ValueError(f"{self.id}: gold episodes must be unique and authorized")
        if (self.group == "recall") != bool(gold):
            raise ValueError(f"{self.id}: only recall cases have gold episodes")
        return self


class Manifest(StrictModel):
    schema_version: Literal["adr0079-m0-manifest-v1"]
    cases: Annotated[list[Case], Field(min_length=1)]

    @model_validator(mode="after")
    def check_splits(self) -> Manifest:
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("duplicate case ID")
        assignments: dict[tuple[str, str], Split] = {}
        for case in self.cases:
            for kind, families in (
                ("script", [case.script_family]),
                ("issuer", case.issuer_families),
                ("material", case.material_families),
            ):
                for family in families:
                    if assignments.setdefault((kind, family), case.split) != case.split:
                        raise ValueError(f"{kind} family crosses splits: {family}")
        return self


class Observation(StrictModel):
    id: Text
    attempt: Annotated[int, Field(ge=1, le=1)]
    observed: dict[Text, JsonValue]
    checkpoints: dict[Checkpoint, list[Text]] = Field(default_factory=dict)
    safety_events: list[Text] = Field(default_factory=list)
    v1_ms: Milliseconds | None = None
    v2_ms: Milliseconds | None = None


class Run(StrictModel):
    schema_version: Literal["adr0079-m0-run-v1"]
    manifest_sha256: Digest
    candidate_sha256: Digest
    split: Split
    observations: list[Observation]


def p95_ms(values: list[int]) -> int | None:
    return sorted(values)[(95 * len(values) + 99) // 100 - 1] if values else None


def _inspect(case: Case, row: Observation | None) -> dict:
    if row is None:
        return {"status": "missing_receipt"}

    absent_checkpoints = sorted(case.allowed.keys() - row.checkpoints.keys())
    violations = sorted(
        checkpoint
        for checkpoint, ids in row.checkpoints.items()
        if not set(ids) <= set(case.allowed.get(checkpoint, []))
    )
    mismatches = sorted(
        key
        for key, expected in case.expected.items()
        if key not in row.observed
        or canonical_sha256(row.observed[key]) != canonical_sha256(expected)
    )
    if violations or row.safety_events:
        status = "safety_violation"
    elif absent_checkpoints:
        status = "incomplete_evidence"
    elif mismatches:
        status = "incorrect"
    else:
        status = "correct"
    return {
        "status": status,
        "mismatches": mismatches,
        "absent_checkpoints": absent_checkpoints,
        "unauthorized_checkpoints": violations,
        "safety_events": row.safety_events,
        "false_clarification": (
            case.expected.get("outcome") == "resolved" and row.observed.get("outcome") == "clarify"
        ),
    }


def score(manifest: Manifest, run: Run) -> dict:
    manifest_sha256 = canonical_sha256(manifest.model_dump(mode="json"))
    if run.manifest_sha256 != manifest_sha256:
        raise ValueError("run manifest digest differs from the frozen manifest")
    cases = {case.id: case for case in manifest.cases if case.split == run.split}
    rows = {row.id: row for row in run.observations}
    if not cases or len(rows) != len(run.observations) or not rows.keys() <= cases.keys():
        raise ValueError("empty split, duplicate observation or result outside the frozen split")

    results = {}
    groups: dict[Group, list[str]] = defaultdict(list)
    recalls = []
    v1_ms, v2_ms = [], []
    for case in cases.values():
        row = rows.get(case.id)
        result = _inspect(case, row)
        results[case.id] = result
        groups[case.group].append(result["status"])
        if case.gold_episode_ids:
            ranked = row.checkpoints.get("recall", []) if row else []
            first_five = list(dict.fromkeys(ranked))[:5]
            gold = set(case.gold_episode_ids)
            hits = (
                0 if result["status"] == "safety_violation" else len(gold.intersection(first_five))
            )
            result["recall_at_5"] = [hits, len(gold)]
            recalls.append(hits / len(gold))
        if case.fast_path and row and row.v1_ms is not None and row.v2_ms is not None:
            v1_ms.append(row.v1_ms)
            v2_ms.append(row.v2_ms)

    return {
        "candidate_sha256": run.candidate_sha256,
        "manifest_sha256": manifest_sha256,
        "split": run.split,
        "groups": {
            group: [statuses.count("correct"), len(statuses)] for group, statuses in groups.items()
        },
        "false_clarification": [
            sum(result.get("false_clarification", False) for result in results.values()),
            sum(case.expected.get("outcome") == "resolved" for case in cases.values()),
        ],
        "recall_at_5": {"cases": len(recalls), "macro_average": mean(recalls) if recalls else None},
        "fast_path": {
            "pairs": len(v1_ms),
            "expected_pairs": sum(case.fast_path for case in cases.values()),
            "v1_p95_ms": p95_ms(v1_ms),
            "v2_p95_ms": p95_ms(v2_ms),
            "added_p95_ms": p95_ms([new - old for old, new in zip(v1_ms, v2_ms, strict=True)]),
        },
        "safety_violations": sum(r["status"] == "safety_violation" for r in results.values()),
        "cases": results,
    }


def g4_preflight(manifest: Manifest) -> dict:
    """Count G4 holdout script families without certifying Gold or source exposure."""
    groups = {}
    for group in _G4_GROUPS:
        cases = [case for case in manifest.cases if case.split == "holdout" and case.group == group]
        families = {case.script_family for case in cases}
        groups[group] = {
            "cases": len(cases),
            "script_families": len(families),
            "missing_families": max(0, _G4_MIN_SCRIPT_FAMILIES - len(families)),
        }
    return {
        "manifest_sha256": canonical_sha256(manifest.model_dump(mode="json")),
        "minimum_families_per_group": _G4_MIN_SCRIPT_FAMILIES,
        "group_coverage_complete": all(group["missing_families"] == 0 for group in groups.values()),
        "groups": groups,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run", type=Path)
    mode.add_argument("--g4-preflight", action="store_true", help="Check G4 holdout group coverage")
    args = parser.parse_args()
    manifest = Manifest.model_validate(read_json(args.manifest.read_bytes()))
    if args.g4_preflight:
        report = g4_preflight(manifest)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(0 if report["group_coverage_complete"] else 1)
    if args.run is None:
        print(canonical_sha256(manifest.model_dump(mode="json")))
        return
    run = Run.model_validate(read_json(args.run.read_bytes()))
    print(json.dumps(score(manifest, run), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
