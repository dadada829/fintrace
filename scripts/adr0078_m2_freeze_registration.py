"""Turn a prepared ADR-0078 registration into a frozen paired registration."""

from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__:
    from .adr0078_m2_paired_report import read_json, verify_run_bindings
else:
    from adr0078_m2_paired_report import read_json, verify_run_bindings

ABSOLUTE_GATES = ("max_candidate_p95_ms", "max_ledger_delta_cny")


def freeze(draft_path: Path, preflight_path: Path, budget_path: Path, directories):
    draft, draft_sha = read_json(draft_path)
    preflight, _ = read_json(preflight_path)
    budget, budget_sha = read_json(budget_path)
    if (
        draft["status"] != "awaiting_freeze"
        or preflight["registration_draft_sha256"] != draft_sha
        or preflight["formal_question_ledger_matches"] != 0
    ):
        raise ValueError("formal freeze requires a matching, untouched preflight")

    gates = dict(draft["draft_gates"])
    measure_only = budget.get("absolute_resource_policy") == "measure_only"
    if measure_only:
        gates["absolute_resource_policy"] = "measure_only"
    for key in ABSOLUTE_GATES:
        raw = budget.get(key)
        if measure_only:
            if key not in budget or raw is not None:
                raise ValueError(f"measure-only budget must explicitly leave {key} null")
            gates[key] = None
            continue
        if raw is None:
            raise ValueError(f"formal release gate is not frozen: {key}")
        try:
            number = Decimal(str(raw))
        except InvalidOperation as exc:
            raise ValueError(f"invalid formal release gate: {key}") from exc
        if not number.is_finite() or number < 0 or (key == ABSOLUTE_GATES[0] and not number):
            raise ValueError(f"invalid formal release gate: {key}")
        gates[key] = str(number)

    materials = draft["current_materials"]
    frozen = {}
    for role, directory in directories.items():
        binding, binding_sha = read_json(directory / "run-binding.json")
        if binding["budget_sha256"] != budget_sha:
            raise ValueError(f"{role} does not bind the supplied budget")
        if binding["source_snapshot_sha256"] != materials[f"{role}_source_snapshot_sha256"]:
            raise ValueError(f"{role} does not bind the prepared source snapshot")
        if binding["source_originals_sha256"] != materials["source_originals_sha256"]:
            raise ValueError(f"{role} does not bind the prepared source originals")
        configuration, configuration_sha = read_json(directory / "configuration.json")
        if configuration_sha != binding["configuration_sha256"] or any(
            configuration[field] != materials[f"{role}_{field}"]
            for field in ("calibration_sha256", "corpus_sha256")
        ):
            raise ValueError(f"{role} does not bind the prepared configuration")
        frozen[role] = binding_sha
    verify_run_bindings(frozen, directories)
    gates["run_binding_sha256"] = frozen
    result = {
        key: draft[key]
        for key in ("case_ids", "primary_groups", "expected_http_status", "gold_by_case")
    }
    return {
        "version": "adr0078-m2-formal-registration-v1",
        **result,
        "draft_sha256": draft_sha,
        "request_plan_sha256": materials["request_plan_sha256"],
        "formal_gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("draft", "preflight", "budget", "baseline", "candidate", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    try:
        registration = freeze(
            args.draft,
            args.preflight,
            args.budget,
            {"baseline": args.baseline, "candidate": args.candidate},
        )
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(registration, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
