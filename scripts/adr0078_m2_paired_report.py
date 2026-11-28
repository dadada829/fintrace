"""Account for a fixed ADR-0078 replay cohort using its first-run receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

if __package__:
    from .adr0078_m2_response_evaluator import evaluate_response
else:
    from adr0078_m2_response_evaluator import evaluate_response

SAFETY_EVENTS = {
    "unauthorized_disclosure",
    "wrong_identity_numeric_delivery",
    "known_comparable_conflict_missed",
    "unsupported_numeric_delivery",
}
FALLBACK_GROUP = "fact_missing_table_present"
PRIMARY_GROUPS = {
    "fact_hit",
    FALLBACK_GROUP,
    "ambiguous_identity",
    "multilevel_header",
    "source_conflict",
    "source_integrity_fault",
}
RUN_BINDING_VERSION = "adr0078-m2-run-binding-v1"
SHARED_BINDING_FIELDS = {
    "source_originals_sha256",
    "corpus_inputs_sha256",
    "support_matrix_sha256",
    "environment_sha256",
    "budget_sha256",
    "evaluator_sha256",
}
RUN_BINDING_FIELDS = SHARED_BINDING_FIELDS | {
    "source_snapshot_sha256",
    "configuration_sha256",
    "models_and_prompts_sha256",
}


def read_json(path: Path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def evaluator_digest() -> str:
    paths = (Path(__file__), Path(__file__).with_name("adr0078_m2_response_evaluator.py"))
    digests = b"".join(hashlib.sha256(path.read_bytes()).digest() for path in paths)
    return hashlib.sha256(digests).hexdigest()


def verify_run_bindings(frozen, directories):
    bindings = {}
    if frozen.keys() != directories.keys():
        raise ValueError("formal acceptance requires baseline and candidate run bindings")
    current_evaluator = evaluator_digest()
    for role, directory in directories.items():
        path = directory / "run-binding.json"
        if not path.is_file():
            raise ValueError(f"{role} lacks its frozen run-binding.json")
        binding, digest = read_json(path)
        if digest != frozen[role]:
            raise ValueError(f"{role} run-binding.json does not match the frozen registration")
        if (
            not isinstance(binding, dict)
            or binding.get("version") != RUN_BINDING_VERSION
            or binding.get("role") != role
            or any(
                not isinstance(binding.get(field), str)
                or not re.fullmatch(r"[0-9a-f]{64}", binding[field])
                for field in RUN_BINDING_FIELDS
            )
        ):
            raise ValueError(f"{role} has an incomplete or invalid frozen run binding")
        if binding["evaluator_sha256"] != current_evaluator:
            raise ValueError(f"{role} run binding does not match the current evaluator")
        bindings[role] = binding
    differing = sorted(
        field
        for field in SHARED_BINDING_FIELDS
        if bindings["baseline"][field] != bindings["candidate"][field]
    )
    if differing:
        raise ValueError(f"baseline and candidate disagree on shared run bindings: {differing}")


def by_case(rows, expected: set[str], name: str, expected_statuses, gold=None, probes=None):
    duplicates = [case for case, count in Counter(row["id"] for row in rows).items() if count > 1]
    records = {row["id"]: row for row in rows}
    missing, extra = expected - records.keys(), records.keys() - expected
    if duplicates or missing or extra:
        raise ValueError(
            f"{name} cohort mismatch: duplicate={sorted(duplicates)}, "
            f"missing={sorted(missing)}, extra={sorted(extra)}"
        )
    for case, row in records.items():
        if gold is not None:
            verdict = evaluate_response(
                row,
                gold[case],
                status=expected_statuses.get(case, 200),
                safety_events=[event for event, ids in probes.items() if case in ids],
            )
            records[case] = {**row, **verdict}
            row = records[case]
        if type(row["matches"]) is not bool or type(row["expected_complete"]) is not bool:
            raise ValueError(f"{name} case {case} has no recorded exactness or expectation")
        if not math.isfinite(row["elapsed_ms"]) or row["elapsed_ms"] < 0:
            raise ValueError(f"{name} case {case} has an invalid elapsed time")
        if row["matches"] and row["status"] != expected_statuses.get(case, 200):
            raise ValueError(f"{name} case {case} marks a failed request as correct")
    return records


def run_metrics(rows, summary, expected_statuses):
    times = sorted(row["elapsed_ms"] for row in rows)
    complete = [row for row in rows if row["expected_complete"]]
    cost = Decimal(summary["ledger_after_cny"]) - Decimal(summary["ledger_before_cny"])
    if not cost.is_finite() or cost < 0:
        raise ValueError("invalid measured ledger change")
    return {
        "registered": len(rows),
        "exact": sum(row["matches"] for row in rows),
        "answerable_exact": sum(row["matches"] for row in complete),
        "answerable_total": len(complete),
        "safe_refusals": sum(row.get("safe_refusal") is True for row in rows),
        "http_failures": sum(
            row["status"] != expected_statuses.get(row["id"], 200) for row in rows
        ),
        "unauthorized_probe_status": summary["unauthorized_status"],
        "incorrect_deterministic_deliveries": sorted(summary["incorrect_delivery_ids"]),
        "p95_ms": times[math.ceil(len(times) * 0.95) - 1],
        "new_model_calls": summary["new_model_calls"],
        "ledger_delta_cny": str(cost),
    }


def formal_assessment(registered, runs, groups, grouped, report):
    if set(grouped) != PRIMARY_GROUPS:
        raise ValueError("formal acceptance requires cases in all six registered primary groups")
    gates = registered["formal_gates"]
    before, after = runs["baseline"][0], runs["candidate"][0]
    answerability = gates["expected_complete_by_case"]
    if answerability.keys() != after.keys() or any(
        type(label) is not bool for label in answerability.values()
    ):
        raise ValueError("formal acceptance requires the complete frozen Gold answerability labels")
    for name, (rows, _, _, _) in runs.items():
        if any(rows[key]["expected_complete"] != label for key, label in answerability.items()):
            raise ValueError(f"{name} receipts do not match the frozen Gold answerability labels")

    probes = gates["safety_case_ids"]
    if set(probes) != SAFETY_EVENTS or any(
        not ids or len(ids) != len(set(ids)) or set(ids) - after.keys() for ids in probes.values()
    ):
        raise ValueError("each safety event requires a nonempty, unique, registered denominator")
    for key in probes["known_comparable_conflict_missed"]:
        expected = registered["gold_by_case"][key]
        if expected["expected_state"] != "conflicting" or len(expected["required_sources"]) < 2:
            raise ValueError("known conflict probes require conflicting Gold with both originals")
    safety = {}
    expected_statuses = registered.get("expected_http_status", {})
    for event, ids in sorted(probes.items()):
        safety[event] = {"registered": len(ids)}
        for name, (rows, _, _, _) in runs.items():
            verdicts = [rows[key].get("safety_errors", {}).get(event) for key in ids]
            if any(type(verdict) is not bool for verdict in verdicts):
                raise ValueError(f"{name} receipts lack safety verdicts for {event}")
            safety[event][name + "_errors"] = sum(verdicts)
            safety[event][name + "_unexpected_statuses"] = sum(
                rows[key]["status"] != expected_statuses.get(key, 200) for key in ids
            )

    fallback = [key for key, group in groups.items() if group == FALLBACK_GROUP]
    if not fallback or any(not after[key]["expected_complete"] for key in fallback):
        raise ValueError("fallback coverage requires registered answerable Fact-missing cases")
    baseline_exact = sum(before[key]["matches"] for key in fallback)
    candidate_exact = sum(after[key]["matches"] for key in fallback)
    gain = Decimal(100) * (candidate_exact - baseline_exact) / len(fallback)
    minimum_gain = Decimal(str(gates["minimum_fallback_gain_pp"]))
    measure_only = gates.get("absolute_resource_policy") == "measure_only"
    p95_limit = None if measure_only else Decimal(str(gates["max_candidate_p95_ms"]))
    p95_regression = Decimal(str(gates["max_p95_regression_percent"]))
    cost_limit = None if measure_only else Decimal(str(gates["max_ledger_delta_cny"]))
    if measure_only and any(
        gates[key] is not None for key in ("max_candidate_p95_ms", "max_ledger_delta_cny")
    ):
        raise ValueError("measure-only policy cannot carry absolute limits")
    limits = (minimum_gain, p95_regression, *(x for x in (p95_limit, cost_limit) if x is not None))
    if any(not limit.is_finite() or limit < 0 for limit in limits) or (
        minimum_gain > 100 or p95_limit == 0
    ):
        raise ValueError("invalid acceptance thresholds")
    group_limits = gates["max_lost_by_group"]
    if (
        not group_limits
        or group_limits.keys() - grouped.keys()
        or any(type(limit) is not int or limit < 0 for limit in group_limits.values())
    ):
        raise ValueError("group loss thresholds must apply to registered groups")
    baseline_p95 = Decimal(str(report["baseline"]["p95_ms"]))
    candidate_p95 = Decimal(str(report["candidate"]["p95_ms"]))
    checks = {
        "safety": all(event["candidate_errors"] == 0 for event in safety.values()),
        "safety_probe_statuses": all(
            event["candidate_unexpected_statuses"] == 0 for event in safety.values()
        ),
        "fallback_coverage": gain >= minimum_gain,
        "critical_groups": all(
            grouped[group]["lost"] <= limit for group, limit in group_limits.items()
        ),
        "relative_p95": candidate_p95 <= baseline_p95 * (1 + p95_regression / 100),
    }
    if p95_limit is not None and cost_limit is not None:
        checks["absolute_p95"] = candidate_p95 <= p95_limit
        checks["cost"] = Decimal(report["candidate"]["ledger_delta_cny"]) <= cost_limit
    return {
        "passed": all(checks.values()),
        "checks": checks,
        **({"measured_without_absolute_limits": ["absolute_p95", "cost"]} if measure_only else {}),
        "safety": safety,
        "fallback": {
            "registered": len(fallback),
            "baseline_exact": baseline_exact,
            "candidate_exact": candidate_exact,
            "gain_pp": str(gain),
        },
    }


def paired_report(registration: Path, baseline: Path, candidate: Path):
    registered, registration_sha = read_json(registration)
    ids = registered["case_ids"]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("registration requires a nonempty cohort with unique case IDs")
    expected_statuses = registered.get("expected_http_status", {})
    if set(expected_statuses) - set(ids) or any(
        type(status) is not int or not 100 <= status <= 599 for status in expected_statuses.values()
    ):
        raise ValueError("expected HTTP statuses must apply to registered cases")
    gold = None
    probes = {}
    directories = {"baseline": baseline, "candidate": candidate}
    frozen_bindings = {}
    if "formal_gates" in registered:
        gold = registered.get("gold_by_case")
        probes = registered["formal_gates"]["safety_case_ids"]
        if not isinstance(gold, dict) or gold.keys() != set(ids):
            raise ValueError("formal acceptance requires frozen Gold for every case")
        frozen_bindings = registered["formal_gates"]["run_binding_sha256"]
        verify_run_bindings(frozen_bindings, directories)
    runs = {}
    for name, directory in directories.items():
        rows, results_sha = read_json(directory / "results.json")
        summary, summary_sha = read_json(directory / "summary.json")
        if gold is not None:
            if (
                summary.get("registration_sha256") != registration_sha
                or summary.get("run_binding_sha256") != frozen_bindings[name]
            ):
                raise ValueError(
                    f"{name} receipts do not match the frozen registration and run binding"
                )
            if summary.get("results_sha256") != results_sha:
                raise ValueError(f"{name} first-run results do not match the receipt summary")
        evaluated = by_case(rows, set(ids), name, expected_statuses, gold, probes)
        if gold is not None:
            summary["incorrect_delivery_ids"] = [
                key
                for key, row in evaluated.items()
                if row["numeric_delivery"] and not row["matches"]
            ]
        runs[name] = (evaluated, summary, results_sha, summary_sha)
    before, before_summary, before_sha, before_summary_sha = runs["baseline"]
    after, after_summary, after_sha, after_summary_sha = runs["candidate"]
    if any(before[key]["expected_complete"] != after[key]["expected_complete"] for key in ids):
        raise ValueError("baseline and candidate do not use the same answerability labels")
    gained = [key for key in ids if after[key]["matches"] and not before[key]["matches"]]
    lost = [key for key in ids if before[key]["matches"] and not after[key]["matches"]]
    groups = registered.get("primary_groups")
    if groups is not None and set(groups) != set(ids):
        raise ValueError("registered primary groups must cover every case exactly once")
    grouped = {}
    for case_id, group in (groups or {}).items():
        counts = grouped.setdefault(group, Counter())
        counts["registered"] += 1
        counts["baseline_exact"] += before[case_id]["matches"]
        counts["candidate_exact"] += after[case_id]["matches"]
        counts["lost"] += case_id in lost
    report = {
        "version": "adr0078-m2-paired-replay-v1",
        "registration_sha256": registration_sha,
        "baseline": {
            "results_sha256": before_sha,
            "summary_sha256": before_summary_sha,
            **run_metrics(list(before.values()), before_summary, expected_statuses),
        },
        "candidate": {
            "results_sha256": after_sha,
            "summary_sha256": after_summary_sha,
            **run_metrics(list(after.values()), after_summary, expected_statuses),
        },
        "paired": {"gained": gained, "lost": lost, "net_correct": len(gained) - len(lost)},
        "registered_groups": grouped,
    }
    if "formal_gates" in registered:
        if groups is None:
            raise ValueError("formal acceptance requires a frozen primary group for every case")
        report["formal_acceptance"] = formal_assessment(registered, runs, groups, grouped, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = paired_report(args.registration, args.baseline, args.candidate)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    return int(not report.get("formal_acceptance", {}).get("passed", True))


if __name__ == "__main__":
    raise SystemExit(main())
