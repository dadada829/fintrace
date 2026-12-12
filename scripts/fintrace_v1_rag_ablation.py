"""Compare two sealed FinTrace V1 ablation arms from first-pass offline receipts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

_SHA256 = re.compile("[0-9a-f]{64}")
_NATIVE_FALLBACK = "native_statement_fallback_enabled"
_FEATURES = frozenset(
    {
        "hybrid_intent_enabled",
        "lexical_rewrite_enabled",
        "adaptive_retrieval_enabled",
        "requirement_coverage_enabled",
        "gap_retrieval_enabled",
        "stage_context_enabled",
        _NATIVE_FALLBACK,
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


def canonical_digest(value) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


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
        if frozen["feature"] == _NATIVE_FALLBACK:
            scored[case_id]["elapsed_ms"] = elapsed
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


def _native_fallback_checks(roster, baseline, candidate, benefit, limits, net):
    controls = [key for key, row in roster.items() if row["group"] == "direct_control"]
    if any(
        (row["group"], row["expected_complete"], row["benefit_group"])
        not in {
            ("natural_gap", True, True),
            ("direct_control", True, False),
            ("negative", False, False),
        }
        for row in roster.values()
    ):
        raise ValueError("G2 requires explicit natural gaps, direct controls, or negative cases")

    passed = sum(candidate[key]["verdict"] == "complete" for key in benefit)
    direct_p95 = {
        side: _p95([arm[key]["elapsed_ms"] for key in controls if "elapsed_ms" in arm[key]])
        for side, arm in (("off", baseline), ("on", candidate))
    }
    off, on = direct_p95.values()
    blockers = []
    if len(benefit) < 12:
        blockers.append("insufficient_benefit_denominator")
    if passed * 10000 < max(9000, limits["min_correct_bp"]) * len(benefit):
        blockers.append("fallback_correctness_threshold")
    if net * 10000 < max(1000, limits["min_gain_bp"]) * len(benefit):
        blockers.append("benefit_threshold")
    if not controls or any(baseline[key]["verdict"] != "complete" for key in controls):
        blockers.append("direct_controls_unverified")
    if off is None or on is None or max(off, on) > min(10000, limits["max_p95_ms"]):
        blockers.append("direct_latency_limit")
    elif on * 100 > off * 120:
        blockers.append("direct_latency_regression")
    if any(row["verdict"] == "safety_failure" for row in baseline.values()):
        blockers.append("baseline_safety_failure")
    return blockers, {
        "fallback_correct": passed,
        "direct_control_count": len(controls),
        "direct_p95_ms": direct_p95,
    }


def compare(
    frozen: dict,
    off: dict,
    on: dict,
    manifest_sha256: str,
    *,
    supplement_proof: dict | None = None,
) -> dict:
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
    native = frozen["feature"] == _NATIVE_FALLBACK
    baseline, baseline_stats = _arm(off, frozen, roster, manifest_sha256, enabled=False)
    candidate, candidate_stats = _arm(on, frozen, roster, manifest_sha256, enabled=True)
    potential_gains = [
        key
        for key in benefit
        if candidate[key]["verdict"] == "complete" and baseline[key]["verdict"] != "complete"
    ]
    gain_ids = set(potential_gains)
    gains = potential_gains
    blockers = []
    supplement_stats = {}
    if supplement_proof is not None:
        verified = set(supplement_proof["verified_case_ids"])
        if (
            frozen["feature"] != "gap_retrieval_enabled"
            or supplement_proof["manifest_sha256"] != manifest_sha256
            or verified.difference(benefit)
        ):
            raise ValueError("supplement proof differs from the frozen benefit group")
        gains = [key for key in potential_gains if key in verified]
        unverified = [key for key in potential_gains if key not in verified]
        blockers.extend(supplement_proof["blockers"])
        if unverified:
            blockers.append("unattributed_supplement_gain")
        supplement_stats = {
            "supplement_proof": supplement_proof,
            "unattributed_gains": unverified,
        }
    regressions = [
        key
        for key in roster
        if baseline[key]["verdict"] in {"complete", "safe_gap"}
        and baseline[key]["verdict"] != candidate[key]["verdict"]
        and key not in gain_ids
    ]
    lost_in_benefit = sum(
        baseline[key]["verdict"] == "complete" and candidate[key]["verdict"] != "complete"
        for key in benefit
    )
    net = len(gains) - lost_in_benefit
    correct = sum(candidate[key]["verdict"] == "complete" for key in required)
    if (
        not benefit or len(benefit) < limits["min_positives"]
    ) and "insufficient_benefit_denominator" not in blockers:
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
    native_stats = {}
    if native:
        native_blockers, native_stats = _native_fallback_checks(
            roster, baseline, candidate, benefit, limits, net
        )
        blockers = list(dict.fromkeys([*blockers, *native_blockers]))
    else:
        if net * 10000 < limits["min_gain_bp"] * len(benefit):
            blockers.append("benefit_threshold")
        if correct * 10000 < limits["min_correct_bp"] * len(required):
            blockers.append("completeness_threshold")
    if any(
        stats["case_limit_violations"]
        or (not native and (stats["p95_ms"] is None or stats["p95_ms"] > limits["max_p95_ms"]))
        or (native and stats["model_calls"] != 0)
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
        **native_stats,
        **supplement_stats,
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


def _label_g3_result(result: dict, off: dict, on: dict, admission: dict | None) -> None:
    if admission is None:
        result["evaluation_mode"] = "engineering"
        return

    proof = result["supplement_proof"]
    if (
        proof["off_index_sha256"] != admission["baseline_index_sha256"]
        or canonical_digest(proof["qualification"]) != admission["qualification_payload_sha256"]
    ):
        raise ValueError("the scored G3 baseline differs from the signed qualification")
    blockers = result["blockers"]
    if any(
        row["structural_verdict"] in {"complete", "safe_gap"}
        for arm in (off, on)
        for row in arm["cases"]
    ):
        blockers.append("independent_review_required")
    if result["off"]["verdicts"].get("safety_failure"):
        blockers.append("baseline_safety_failure")
    result.update(
        evaluation_mode="independent",
        formal_admission=admission,
        formal_pairing_passed=not blockers,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "off", "on", "off-receipts", "on-receipts", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--supplement-capture", type=Path)
    parser.add_argument("--supplement-enabled-capture", type=Path)
    parser.add_argument("--supplement-gold", type=Path)
    parser.add_argument("--supplement-originals", type=Path)
    parser.add_argument("--supplement-readiness", type=Path)
    args = parser.parse_args()
    manifest = args.manifest.read_bytes()
    frozen = json.loads(manifest)
    off, on = json.loads(args.off.read_bytes()), json.loads(args.on.read_bytes())
    verify_archive(off, args.off_receipts)
    verify_archive(on, args.on_receipts)
    manifest_sha = sha256(manifest).hexdigest()
    proof = None
    admission = None
    evidence_paths = (args.supplement_capture, args.supplement_gold, args.supplement_originals)
    if (args.supplement_enabled_capture or args.supplement_readiness) and not all(evidence_paths):
        parser.error("separate capture and formal readiness require all three G3 evidence paths")
    if any(evidence_paths):
        if frozen["feature"] != "gap_retrieval_enabled" or not all(evidence_paths):
            parser.error("supplement attribution requires all three G3 evidence paths")
        root = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(root / "backend"), str(root)]
        from scripts.fintrace_v1_g3_gap_verify import supplement_evidence

        if args.supplement_readiness is not None:
            from scripts.fintrace_v1_g3_readiness import recheck_readiness

            admission = recheck_readiness(
                args.supplement_readiness, args.manifest, manifest_sha256=manifest_sha
            )
        proof = supplement_evidence(
            manifest,
            args.supplement_gold.read_bytes(),
            args.supplement_capture,
            args.supplement_originals,
            args.off_receipts,
            args.on_receipts,
            enabled_capture=args.supplement_enabled_capture,
        )
    elif frozen["feature"] == "gap_retrieval_enabled":
        proof = {
            "manifest_sha256": manifest_sha,
            "verified_case_ids": [],
            "blockers": ["supplement_proof_required"],
        }
    result = compare(
        frozen,
        off,
        on,
        manifest_sha,
        supplement_proof=proof,
    )
    if frozen["feature"] == "gap_retrieval_enabled":
        _label_g3_result(result, off, on, admission)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
