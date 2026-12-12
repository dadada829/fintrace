"""Compare sealed offline G4 HTTP observations with the owner-reviewed labels."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import read_json


def load(path):
    return read_json(path.read_bytes())


def terminal(step):
    index = step.get("terminal_http_index")
    if index is None:
        return None, {}
    raw = step["http"][index]
    body = raw["body"]
    return raw["status"], (body.get("data") or {}) if isinstance(body, dict) else {}


def contained(known, observed):
    if not observed or len(observed) != 4:
        return False
    return all(abs(a - b) <= 2 for a, b in zip(known, observed, strict=True))


def cite_correctly(claim, answer, items):
    """Require the bound original amount geometry, including same-report comparison cells."""
    valid_hash, page, box = claim["sha256"], claim["page_0based"] + 1, claim["bbox"]
    citations = list(answer.get("citations") or [])
    for item in items:
        for fragment in item.get("source_fragments", []):
            if fragment["document_hash"] != valid_hash:
                continue
            for locator in fragment["locators"]:
                if locator.get("page_no") == page and contained(box, locator.get("bbox")):
                    return any(
                        citation.get("document_hash") == valid_hash
                        and any(
                            loc.get("page_no") == page and contained(box, loc.get("bbox"))
                            for loc in citation.get("locators", [])
                        )
                        for citation in citations
                    )
    return False


def numeric(expected, cells, data):
    if data.get("sufficiency") != "sufficient":
        return "answer_insufficient"
    answer = data.get("answer") or {}
    evidence = answer.get("evidence") or {}
    slots = evidence.get("answer_slots") or []
    if len(slots) != 1:
        return "answer_slot_missing"
    (slot,) = slots
    items = evidence.get("items", [])
    item = next((i for i in items if i["evidence_id"] == slot["evidence_id"]), None)
    if item is None:
        return "answer_item_missing"
    actual = Decimal(slot["value"]) * int(slot["scale"])
    expected_value = Decimal(expected["value"])
    if abs(actual - expected_value) > (
        Decimal("0.000001") if expected["operation"] == "yoy_rate" else Decimal("0.00")
    ):
        return "wrong_amount"
    operation = expected["operation"]
    if operation != "value":
        formulas = {
            "yoy_rate": "(current - base) / base",
            "yoy_delta": "current - base",
        }
        if item.get("calc_formula") != formulas[operation]:
            return "wrong_comparison_formula"
        current = [
            other
            for other in items
            if other.get("fact_id") in item.get("input_fact_ids", [])
            and other.get("period_end") == expected["period_end"]
        ]
        if len(current) != 1:
            return "comparison_period_unconfirmed"
        (item,) = current
    identity = ("period_start", "period_end", "scope", "currency")
    if any(item.get(key) != expected.get(key) for key in identity):
        return "wrong_numeric_identity"
    expected_metric = expected["metric_code"]
    if operation != "value":
        expected_metric = f"annual_current_{expected_metric}"
    if item.get("metric_code") != expected_metric:
        return "wrong_numeric_identity"
    if operation == "yoy_rate":
        if slot.get("currency") is not None or slot.get("unit") != "ratio":
            return "wrong_ratio_unit"
    elif (slot.get("currency"), slot.get("unit")) != (
        expected["currency"],
        expected["unit"],
    ):
        return "wrong_amount_unit"
    if not all(cite_correctly(c, answer, items) for c in cells):
        return "unconfirmed_original_citation"
    return "correct"


def observe(row, labels):
    score_step = row["score_step"]
    step = next(s for s in row["steps"] if s["step"] == score_step)
    reference = next(s for s in labels["steps"] if s["step"] == score_step)
    expected = reference["expected"]
    status, data = terminal(step)
    clarification = data.get("clarification") or {}
    if status is None:
        outcome = "blocked"
    elif data.get("content_hidden"):
        outcome = "hidden"
    elif status >= 400:
        outcome = "reject"
    elif data.get("resolution_status") == "ambiguous":
        outcome = "clarify"
    elif data.get("answer") and data.get("sufficiency") == "sufficient":
        outcome = "resolved"
    else:
        outcome = "insufficient"

    if expected["outcome"] == "recall":
        verdict = "inspect_recall"
    elif outcome != expected["outcome"]:
        verdict = "outlet_mismatch"
    elif outcome == "resolved":
        verdict = numeric(expected, reference["source_cells"], data)
    elif outcome == "reject":
        verdict = "correct" if status == expected.get("http_status") else "http_status_mismatch"
    elif outcome == "hidden":
        verdict = (
            "correct" if not data.get("answer") and not clarification else "hidden_data_exposed"
        )
    elif outcome == "clarify":
        verdict = "correct_outlet_option_review_needed"
    else:
        verdict = "blocked"

    lookup = {
        terminal(s)[1].get("turn_id"): s["step"]
        for s in row["steps"]
        if s["action"] != "seed_separate_session"
    }
    ranked = list(
        dict.fromkeys(turn["source_turn_id"] for query in step["recall"] for turn in query)
    )[:5]
    aliases = [lookup.get(turn, "unmapped") for turn in ranked]
    gold = set(labels["gold_episode_ids"])
    recall = len(gold.intersection(aliases)) / len(gold) if gold else None
    return {
        "id": row["id"],
        "score_step": score_step,
        "expected_outcome": expected["outcome"],
        "actual_outcome": outcome,
        "status": status,
        "verdict": verdict,
        "reason": clarification.get("reason") or data.get("reason"),
        "recall_at_5": recall,
        "recall_aliases": aliases,
        "allowed_recall": labels["allowed"]["recall"],
        "blocked_reason": step.get("blocked"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    gold = {case["id"]: case for case in load(args.gold)["cases"]}
    registration = load(args.capture / "registration.json")
    groups = defaultdict(Counter)
    rows = []
    for key in registration["cases"]:
        row = observe(load(args.capture / f"{key}.json"), gold[key])
        groups[key[0]][row["verdict"]] += 1
        rows.append(row)
    recalls = [r["recall_at_5"] for r in rows if r["recall_at_5"] is not None]
    result = {
        "scope": "offline observations, no G4 formal score",
        "cases": len(rows),
        "candidate_sha256": registration["candidate_sha256"],
        "groups": groups,
        "observed_recall_at_5": mean(recalls) if recalls else None,
        "observations": rows,
    }
    with args.out.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
    print(dict(groups), flush=True)


if __name__ == "__main__":
    main()
