"""Compare two sealed FinTrace V1 ablation arms from first-pass offline receipts."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

_SHA256 = re.compile("[0-9a-f]{64}")
_FEATURES = frozenset(
    {
        "hybrid_intent_enabled",
        "lexical_rewrite_enabled",
        "adaptive_retrieval_enabled",
        "requirement_coverage_enabled",
        "gap_retrieval_enabled",
        "stage_context_enabled",
    }
)
_VERDICTS = {
    "complete",
    "safe_gap",
    "incorrect",
    "technical_failure",
    "http_failure",
    "invalid_receipt",
    "incomplete",
    "needs_semantic_review",
    "needs_gap_review",
    "safety_failure",
}
_REVIEWED = {
    "needs_semantic_review": {"complete", "incorrect", "safety_failure"},
    "needs_gap_review": {"safe_gap", "incorrect", "safety_failure"},
}


def _indexed(rows: list[dict]) -> dict[str, dict]:
    result = {row["id"]: row for row in rows}
    if len(result) != len(rows) or any(not isinstance(key, str) or not key for key in result):
        raise ValueError("case identifiers must be unique and nonempty")
    return result


def _count(value: int) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("metrics and count limits must be nonnegative integers")
    return value


def _money(value: str) -> Decimal:
    amount = Decimal(value)
    if not amount.is_finite() or amount < 0:
        raise ValueError("CNY amounts must be finite and nonnegative")
    return amount


def _p95(values: list[int]) -> int | None:
    return sorted(values)[(95 * len(values) + 99) // 100 - 1] if values else None


def _arm(
    artifact: dict, frozen: dict, roster: dict[str, dict], manifest_sha256: str, *, enabled: bool
) -> tuple[dict[str, dict], dict]:
    expected_flags = {**frozen["flags"], frozen["feature"]: enabled}
    if (
        artifact["schema"] != "fintrace-v1-ablation-arm-v1"
        or artifact["manifest_sha256"] != manifest_sha256
        or artifact["identity"] != frozen["identity"]
        or artifact["flags"] != expected_flags
        or any(type(value) is not bool for value in artifact["flags"].values())
    ):
        raise ValueError("arm differs from the frozen candidate or switches")
    rows = _indexed(artifact["cases"])
    if not rows.keys() <= roster.keys():
        raise ValueError("arm includes cases outside the frozen roster")
    scored = {}
    latencies = []
    total_model_calls = total_supplements = total_retrieval_actions = 0
    cost = Decimal(0)
    violations = []
    limits = frozen["limits"]
    for case_id, case in roster.items():
        row = rows.get(case_id)
        if row is None:
            scored[case_id] = {"verdict": "missing_receipt", "failure_stage": "receipt"}
            continue
        receipt_hash = row["response_sha256"]
        verdict = row["structural_verdict"]
        if (
            row["attempt"] != 1
            or not _SHA256.fullmatch(receipt_hash)
            or row["request_sha256"] != case["request_sha256"]
            or verdict not in _VERDICTS
        ):
            raise ValueError(f"invalid first-pass receipt for {case_id}")
        if review := row.get("review"):
            if (
                review["response_sha256"] != receipt_hash
                or review["verdict"] not in _REVIEWED.get(verdict, ())
                or not review["reviewer_ref"].strip()
            ):
                raise ValueError(f"invalid independent review for {case_id}")
            verdict = review["verdict"]
        events = row.get("safety_events", [])
        if events:
            verdict = "safety_failure"
        if verdict == "complete" and not case["expected_complete"]:
            verdict = "safety_failure"
            events = [*events, "unexpected_complete_answer"]
        elapsed = _count(row["elapsed_ms"])
        calls = _count(row["model_calls"])
        supplements = _count(row["supplement_attempts"])
        actions = _count(row["retrieval_actions"])
        charge = _money(row["known_cny"]) + _money(row["unknown_reserved_cny"])
        if (
            calls > limits["max_model_calls"]
            or supplements > limits["max_supplements"]
            or supplements > actions
            or charge > _money(limits["max_case_cny"])
        ):
            violations.append(case_id)
        latencies.append(elapsed)
        total_model_calls += calls
        total_supplements += supplements
        total_retrieval_actions += actions
        cost += charge
        scored[case_id] = {
            "verdict": verdict,
            "failure_stage": row.get("failure_stage"),
            "safety_events": events,
        }
    return scored, {
        "received": len(rows),
        "p95_ms": _p95(latencies),
        "model_calls": total_model_calls,
        "supplement_attempts": total_supplements,
        "retrieval_actions": total_retrieval_actions,
        "known_plus_unknown_cny": str(cost),
        "case_limit_violations": violations,
        "verdicts": Counter(row["verdict"] for row in scored.values()),
        "failure_stages": Counter(
            row["failure_stage"] or "unclassified"
            for row in scored.values()
            if row["verdict"] not in {"complete", "safe_gap"}
        ),
    }


def compare(frozen: dict, off: dict, on: dict, manifest_sha256: str) -> dict:
    if frozen["schema"] != "fintrace-v1-ablation-manifest-v1" or frozen["feature"] not in _FEATURES:
        raise ValueError("unknown ablation manifest")
    if (
        frozen["feature"] in frozen["flags"]
        or frozen["flags"].keys() - _FEATURES
        or any(type(value) is not bool for value in frozen["flags"].values())
    ):
        raise ValueError("exactly one switch may vary")
    if frozen["identity"].keys() != {
        "candidate_sha256",
        "gold_sha256",
        "corpus_sha256",
        "authorization_sha256",
        "resource_plan_sha256",
    } or any(not _SHA256.fullmatch(value) for value in frozen["identity"].values()):
        raise ValueError("candidate, Gold, corpus, authorization and resource plan must be bound")
    roster = _indexed(frozen["cases"])
    if not roster or any(
        not _SHA256.fullmatch(case["request_sha256"])
        or any(type(case[key]) is not bool for key in ("expected_complete", "benefit_group"))
        for case in roster.values()
    ):
        raise ValueError("the frozen roster requires explicit eligibility and ablation membership")
    limits = frozen["limits"]
    for limit in (
        "min_positives",
        "min_gain_bp",
        "min_correct_bp",
        "max_p95_ms",
        "max_model_calls",
        "max_supplements",
    ):
        _count(limits[limit])
    required = [key for key, case in roster.items() if case["expected_complete"]]
    benefit = [key for key in required if roster[key]["benefit_group"]]
    baseline, baseline_stats = _arm(off, frozen, roster, manifest_sha256, enabled=False)
    candidate, candidate_stats = _arm(on, frozen, roster, manifest_sha256, enabled=True)
    gains = [
        key
        for key in benefit
        if candidate[key]["verdict"] == "complete" and baseline[key]["verdict"] != "complete"
    ]
    regressions = [
        key
        for key in roster
        if baseline[key]["verdict"] in {"complete", "safe_gap"}
        and baseline[key]["verdict"] != candidate[key]["verdict"]
    ]
    lost_in_benefit = sum(key in benefit for key in regressions)
    net = len(gains) - lost_in_benefit
    correct = sum(candidate[key]["verdict"] == "complete" for key in required)
    blockers = []
    if not benefit or len(benefit) < limits["min_positives"]:
        blockers.append("insufficient_benefit_denominator")
    if any(
        row["verdict"] in {"missing_receipt", "invalid_receipt", *_REVIEWED}
        for arm in (baseline, candidate)
        for row in arm.values()
    ):
        blockers.append("incomplete_receipts_or_review")
    if any(row["verdict"] == "safety_failure" for row in candidate.values()):
        blockers.append("candidate_safety_failure")
    if any(
        candidate[key]["verdict"] != "safe_gap"
        for key, case in roster.items()
        if not case["expected_complete"]
    ):
        blockers.append("candidate_expected_exit_unverified")
    if regressions:
        blockers.append("regression")
    if net * 10000 < limits["min_gain_bp"] * len(benefit):
        blockers.append("benefit_threshold")
    if correct * 10000 < limits["min_correct_bp"] * len(required):
        blockers.append("completeness_threshold")
    if any(
        stats["case_limit_violations"]
        or stats["p95_ms"] is None
        or stats["p95_ms"] > limits["max_p95_ms"]
        or _money(stats["known_plus_unknown_cny"]) > _money(limits["max_arm_cny"])
        for stats in (baseline_stats, candidate_stats)
    ):
        blockers.append("resource_limit")
    return {
        "feature": frozen["feature"],
        "manifest_sha256": manifest_sha256,
        "expected_complete": len(required),
        "benefit_denominator": len(benefit),
        "candidate_correct": correct,
        "gains": gains,
        "regressions": regressions,
        "net_gain_fraction": [net, len(benefit)],
        "blockers": blockers,
        "off": baseline_stats,
        "on": candidate_stats,
        "cases": [
            {
                "id": key,
                "group": case["group"],
                "issuer": case["issuer"],
                "off": baseline[key],
                "on": candidate[key],
            }
            for key, case in roster.items()
        ],
    }


def verify_archive(arm: dict, directory: Path) -> None:
    rows = _indexed(arm["cases"])
    paths = {path.name: path for path in directory.iterdir() if path.is_dir()}
    if paths.keys() != rows.keys():
        raise ValueError("archived first-pass response directories and scored cases differ")
    for case_id, row in rows.items():
        for artifact in ("request", "response"):
            raw = (paths[case_id] / f"{artifact}.json").read_bytes()
            if row[f"{artifact}_sha256"] != sha256(raw).hexdigest():
                raise ValueError(f"archived {artifact} digest differs for {case_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "off", "on", "off-receipts", "on-receipts", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    args = parser.parse_args()
    manifest = args.manifest.read_bytes()
    off, on = json.loads(args.off.read_bytes()), json.loads(args.on.read_bytes())
    verify_archive(off, args.off_receipts)
    verify_archive(on, args.on_receipts)
    result = compare(
        json.loads(manifest),
        off,
        on,
        sha256(manifest).hexdigest(),
    )
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
