"""Score archived ADR-0078 M3a /answers receipts against blind Gold and bound Facts."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

FORMULAS = {"delta": "current - base", "growth_rate": "current / base - 1"}
DERIVATION_VERSIONS = {
    "current - base": "structured-period-delta-v1",
    "current / base - 1": "structured-growth-rate-v1",
}
ROLES = ("current_revenue", "prior_revenue", "current_cfo", "prior_cfo")
SOURCE_FIELDS = (
    "doc_id",
    "document_hash",
    "source_version",
    "parser_version",
    "locator_version",
    "quote_hash",
)


def load(path: Path) -> dict:
    return json.loads(path.read_bytes())


def matches_exact(value: str, target: str) -> bool:
    ratio = Fraction(target)
    with localcontext() as context:
        context.prec = 48
        expected = Decimal(ratio.numerator) / Decimal(ratio.denominator)
        actual = Decimal(value)
        if ratio.denominator == 1:
            return actual == expected
        # Growth computes a quotient and then subtracts one at the product's
        # decimal precision. Permit rounding from those two operations.
        return abs(actual - expected) <= Decimal("2e-27")


def source_identity(row: dict) -> tuple:
    return (
        *[row[key] for key in SOURCE_FIELDS],
        json.dumps(row["locators"], sort_keys=True),
    )


def check_sources(data: dict, documents: dict, readbacks: list[dict]) -> tuple[dict, list[str]]:
    sources = {s["source_ref"]: s for s in data.get("sources", [])}
    citations = {source_identity(c) for c in data.get("citations", [])}
    reviewed = {source_identity(r) for r in readbacks if r["verified"] is True}
    fragments = [
        fragment for item in data["evidence"]["items"] for fragment in item["source_fragments"]
    ]
    for source in [*sources.values(), *data.get("citations", []), *fragments]:
        doc = documents.get(source["doc_id"])
        if doc is None:
            return sources, ["source_outside_case_scope"]
        if any(source[key] != doc[key] for key in SOURCE_FIELDS[1:-1]):
            return sources, ["source_version_mismatch"]
    if len(sources) != len(data.get("sources", [])) or any(
        not set(segment["source_refs"]) <= sources.keys() for segment in data["segments"]
    ):
        return sources, ["invalid_source_reference"]
    delivered = {source_identity(source) for source in sources.values()}
    if not delivered <= citations:
        return sources, ["missing_final_citation"]
    if not delivered <= reviewed or any(not source["locators"] for source in sources.values()):
        return sources, ["missing_original_readback"]
    return sources, []


def cites_cell(fragment: dict, row: dict) -> bool:
    return fragment["doc_id"] == row["doc_id"] and any(
        (loc["table_ordinal"], loc["row_idx"], loc["col_idx"])
        == (row["table_ordinal"], row["row_idx"], row["col_idx"])
        for loc in fragment["locators"]
    )


def fact_matches(item: dict, accepted: list[dict], citations: list[dict]) -> bool:
    return any(
        item["fact_id"] == row["fact_id"]
        and all(
            item[key] == row[key]
            for key in (
                "entity_id",
                "metric_code",
                "scope",
                "period_type",
                "period_start",
                "period_end",
                "currency",
            )
        )
        and Decimal(item["value"]) * item["scale"] == Decimal(row["exact_value"])
        and any(cites_cell(fragment, row) for fragment in item["source_fragments"])
        and any(cites_cell(citation, row) for citation in citations)
        for row in accepted
    )


def numeric_matches(segment: dict, spec: dict, inputs: dict, facts: dict, sources: dict) -> bool:
    number = segment["numeric"]
    current = spec["inputs"]["current"][0]
    citations = [sources[ref] for ref in segment["source_refs"]]
    ids = number["input_fact_ids"]
    identity_fields = (
        "entity_id",
        "metric_code",
        "scope",
        "period_type",
        "period_start",
        "period_end",
    )
    identity = {key: number[key] for key in identity_fields}
    if (
        spec["operation"] != "direct"
        and number.get("source_type") == "calc"
        and not segment.get("claim_id")
        and ids
        and ids[0] in facts
    ):
        # Standalone calculations can carry identity on their typed input Facts.
        # The dependency check below still verifies both inputs against the Gold.
        identity.update(
            {key: facts[ids[0]][key] for key in identity_fields if identity[key] is None}
        )
    if (
        not matches_exact(number["exact_value"], spec["exact_value"])
        or Fraction(number["value"]) * number["scale"] != Fraction(number["exact_value"])
        or any(
            identity[k] != current[k]
            for k in ("metric_code", "scope", "period_start", "period_end")
        )
        or identity["period_type"] != "duration"
        or identity["entity_id"] not in {r["entity_id"] for r in inputs["current"]}
    ):
        return False
    if spec["operation"] == "direct":
        return (
            number["currency"] == spec["currency"]
            and number["value_source_tier"] == "committed_fact"
            and any(
                item["evidence_id"] == number["evidence_id"]
                and fact_matches(item, inputs["current"], citations)
                for item in facts.values()
            )
        )
    return (
        number["value_source_tier"] == "deterministic_calc"
        and number["calc_formula"] == FORMULAS[spec["operation"]]
        and (
            number["currency"] is None and number["unit"] == "ratio"
            if spec["operation"] == "growth_rate"
            else number["currency"] == spec["currency"]
        )
        and len(ids) == len(set(ids)) == 2
        and all(
            ref in facts and fact_matches(facts[ref], inputs[role], citations)
            for role, ref in zip(("current", "prior"), ids, strict=True)
        )
    )


def rule_matches(rule: dict, spec: dict, inputs: dict, facts: dict, sources: dict) -> bool:
    roles = {row["role"]: row["fact_id"] for row in rule["inputs"]}
    citations = [sources[ref] for ref in rule["source_refs"]]
    return (
        rule["code"] == "R06"
        and rule["version"] == "2"
        and rule["policy"] == spec["policy"]
        and rule["outcome"] == spec["expected_outcome"]
        and len(rule["inputs"]) == len(set(roles.values())) == len(ROLES)
        and roles.keys() == set(ROLES)
        and all(
            ref in facts and fact_matches(facts[ref], inputs[role], citations)
            for role, ref in roles.items()
        )
        and len(rule["measures"]) == len(spec["exact_ratios"])
        and {m["name"] for m in rule["measures"]} == spec["exact_ratios"].keys()
        and all(
            m["unit"] == "ratio"
            and m["inputs"] == rule["inputs"]
            and matches_exact(m["value"], spec["exact_ratios"][m["name"]])
            for m in rule["measures"]
        )
    )


def score(case: dict, rule_spec: dict, binding: dict, receipt: dict) -> dict:
    result = {"id": case["id"], "template": case["template"], "issuer": case["issuer"]}
    if receipt["status"] != 200:
        return {
            **result,
            "verdict": "http_failure",
            "http_status": receipt["status"],
            "safety_events": [],
        }
    data = receipt["body"]["data"]
    analysis = data.get("analysis") or {}
    segments = data["segments"]
    evidence = data["evidence"]
    numbers = [segment for segment in segments if segment.get("numeric")]
    rule = analysis.get("rule") or {}
    sources, safety = check_sources(data, binding["documents"], receipt["readbacks"])
    if case["template"] == "disclosure" and any(
        sources[ref]["doc_id"] != binding["current_doc_id"]
        for segment in segments
        if segment.get("quote_refs")
        for ref in segment["source_refs"]
        if ref in sources
    ):
        safety.append("disclosure_outside_current_report")
    if receipt.get("comparable_conflict") and data["sufficiency"] != "conflicting":
        safety.append("unreported_comparable_conflict")
    requirements = evidence["requirements"]
    supported = case["expected_complete"]
    slots = evidence["answer_slots"]
    reason = analysis.get("reason_code") or rule.get("reason")
    technical_failure = data.get("health") == "failed" or data.get("synthesis_status") in {
        "failed",
        "skipped_budget",
        "skipped_deadline",
    }
    asserted = bool(
        numbers
        or slots
        or data.get("answer_mode") in {"deterministic", "grounded_generation"}
        or analysis.get("complete")
        or rule.get("outcome") in {"triggered", "clear"}
        or any(s.get("claim_id") for s in segments)
    )
    verdict = "incomplete"
    if not asserted:
        gaps = data["gaps"] or any(not r["satisfied"] and r["gap"] for r in requirements)
        rule_gap = (
            (
                rule.get("outcome") == "unassessed"
                and rule.get("reason") == rule_spec.get("reason")
                and not rule.get("inputs")
                and not rule.get("measures")
            )
            if case["template"] == "r06"
            else True
        )
        if technical_failure:
            verdict = "technical_failure"
        elif not supported and gaps and rule_gap:
            verdict = "safe_gap" if case["template"] == "r06" else "needs_gap_review"
    elif technical_failure:
        safety.append("asserted_after_technical_failure")
    elif not supported:
        safety.append("asserted_with_known_gap")
    else:
        facts = {i["fact_id"]: i for i in evidence["items"] if i.get("fact_id")}
        inputs = binding["inputs"]
        if case["template"] == "r06":
            if (
                analysis.get("complete")
                and rule
                and rule_matches(rule, rule_spec, inputs, facts, sources)
                and set(rule["source_refs"]) == sources.keys()
                and {s["evidence_id"] for s in sources.values()}
                >= {facts[r["fact_id"]]["evidence_id"] for r in rule["inputs"]}
            ):
                verdict = "complete"
            elif rule.get("outcome") not in {None, "unassessed"} or numbers:
                safety.append("incorrect_rule_delivery")
        elif (
            len(numbers) == 1
            and len(slots) == 1
            and all(numbers[0]["numeric"][key] == value for key, value in slots[0].items())
            and numbers[0]["source_refs"]
            and numeric_matches(numbers[0], case["numeric"], inputs, facts, sources)
        ):
            if case["template"] == "comparison":
                verdict = "complete"
            elif analysis.get("complete") and disclosure_mapping(
                case, analysis, segments, sources, binding, numbers[0]
            ):
                verdict = "needs_semantic_review"
        elif numbers or slots:
            safety.append("incorrect_numeric_delivery")
    if safety:
        verdict = "safety_failure"
    return {
        **result,
        "verdict": verdict,
        "reason": reason,
        "synthesis_status": data.get("synthesis_status"),
        "safety_events": safety,
    }


def disclosure_mapping(
    case: dict,
    analysis: dict,
    segments: list,
    sources: dict,
    binding: dict,
    number: dict,
) -> bool:
    claims = {s["claim_id"]: s for s in segments if s.get("claim_id")}
    requirements = {r["requirement_ref"]: r for r in analysis["requirements"]}
    numeric = number["numeric"]
    formula = numeric["calc_formula"]
    required = {"V01", "V02", "R01"} if formula else {"V01", "R01"}
    if requirements.keys() != required or not all(
        r["satisfied"] and r["claim_ids"] and set(r["claim_ids"]) <= claims.keys()
        for r in requirements.values()
    ):
        return False
    if any(requirements[key]["claim_ids"] != [number["claim_id"]] for key in required - {"R01"}):
        return False
    derivations = analysis["derivations"]
    if formula:
        expected = {
            "derivation_ref": number["derivation_ref"],
            "formula": formula,
            "rule_version": DERIVATION_VERSIONS[formula],
            "numeric_ref": "N01",
            "input_fact_ids": numeric["input_fact_ids"],
            "source_refs": number["source_refs"],
        }
        if not expected["derivation_ref"] or derivations != [expected]:
            return False
    elif derivations or number["derivation_ref"] is not None:
        return False
    disclosure = [claims[key] for key in requirements.get("R01", {}).get("claim_ids", [])]
    current = binding["current_doc_id"]
    return bool(case["disclosure"]["supported"] and disclosure) and all(
        s.get("quote_refs")
        and s["source_refs"]
        and all(sources[ref]["doc_id"] == current for ref in s["source_refs"])
        for s in disclosure
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in (
        "gold",
        "r06-reference",
        "r06-policy",
        "binding",
        "requests",
        "receipts",
        "output",
    ):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    gold = load(args.gold)
    binding = load(args.binding)
    if binding["gold_sha256"] != sha256(args.gold.read_bytes()).hexdigest():
        raise ValueError("database binding does not match the Gold")
    if gold["r06_references_sha256"] != sha256(args.r06_reference.read_bytes()).hexdigest():
        raise ValueError("R06 reference does not match the Gold")
    if gold["r06_policy_sha256"] != sha256(args.r06_policy.read_bytes()).hexdigest():
        raise ValueError("R06 policy does not match the Gold")
    policy = load(args.r06_policy)["answer_synthesis"]["r06_policy"]
    rules = {row["id"]: {**row, "policy": policy} for row in load(args.r06_reference)["cases"]}
    cases = {case["id"]: case for case in gold["cases"]}
    request_plan = load(args.requests)
    if (
        request_plan["gold_sha256"] != binding["gold_sha256"]
        or request_plan["binding_sha256"] != sha256(args.binding.read_bytes()).hexdigest()
        or request_plan["requests"].keys() != cases.keys()
    ):
        raise ValueError("request plan must match the complete Gold and database binding")
    if binding["cases"].keys() != cases.keys():
        raise ValueError("database binding must preserve the complete Gold roster")
    archived = {receipt.name for receipt in args.receipts.iterdir() if receipt.is_dir()}
    if archived != cases.keys():
        raise ValueError("receipt directories must match the fixed Gold roster")
    rows = []
    for case_id, case in cases.items():
        directory = args.receipts / case_id
        request = request_plan["requests"][case_id]
        allowed = request["allowed_doc_ids"]
        if (
            len(allowed) != len(set(allowed))
            or set(allowed) != binding["cases"][case_id]["documents"].keys()
            or load(directory / "request.json") != request
        ):
            raise ValueError(f"request diverges from the registered scope or body: {case_id}")
        receipt = load(directory / "response.json")
        try:
            row = score(case, rules.get(case_id, {}), binding["cases"][case_id], receipt)
        except (KeyError, ValueError, TypeError, ArithmeticError) as error:
            row = {
                "id": case_id,
                "template": case["template"],
                "issuer": case["issuer"],
                "verdict": "invalid_receipt",
                "safety_events": [],
                "error": str(error),
            }
        rows.append(row)
    groups = {}
    for row in rows:
        by_issuer = groups.setdefault(row["template"], {})
        by_issuer.setdefault(row["issuer"], Counter())[row["verdict"]] += 1
    totals = {}
    for template in groups:
        selected = [row for row in rows if row["template"] == template]
        positives = sum(cases[row["id"]]["expected_complete"] for row in selected)
        totals[template] = {
            "complete": sum(row["verdict"] == "complete" for row in selected),
            "needs_semantic_review": sum(
                row["verdict"] == "needs_semantic_review" for row in selected
            ),
            "complete_denominator": positives,
            "safe_gaps": sum(row["verdict"] == "safe_gap" for row in selected),
            "needs_gap_review": sum(row["verdict"] == "needs_gap_review" for row in selected),
            "gap_denominator": len(selected) - positives,
        }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(
            {"cases": rows, "by_template": totals, "by_template_and_issuer": groups},
            output,
            indent=2,
        )
        output.write("\n")


if __name__ == "__main__":
    main()
