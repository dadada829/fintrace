#!/usr/bin/env python
"""Cross-check selected HKEX 2024 PDF facts against the official statements release.

Gold values come from HKEX's separate consolidated financial statements PDF:
https://www.hkex.com.hk/-/media/HKEX-Market/News/News-Release/2025/2502272news/2502272news.pdf
The source labels its financial figures in Hong Kong dollars and its statement
columns in $m. This probe scores only the ten listed identities; it does not claim
full report or notes coverage.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROBE = ROOT / "backend/var/p2-hk-2024-priority.json"
SAMPLE = "00388-2024-annual.pdf"

_GOLD = (
    ("investment_income", "2024-12-31", "2024-01-01", "duration", "10755"),
    ("investment_income", "2023-12-31", "2023-01-01", "duration", "10972"),
    ("operating_income", "2024-12-31", "2024-01-01", "duration", "14879"),
    ("operating_income", "2023-12-31", "2023-01-01", "duration", "13385"),
    ("retained_earnings", "2024-12-31", None, "point_in_time", "21890"),
    ("retained_earnings", "2023-12-31", None, "point_in_time", "19723"),
    ("total_equity", "2024-12-31", None, "point_in_time", "54407"),
    ("total_equity", "2023-12-31", None, "point_in_time", "51796"),
    ("total_liabilities_and_equity", "2024-12-31", None, "point_in_time", "381629"),
    ("total_liabilities_and_equity", "2023-12-31", None, "point_in_time", "341179"),
)


def _base_identity(row: dict[str, object]) -> tuple[object, ...]:
    return (
        row.get("metric"),
        row.get("period"),
        row.get("period_start"),
        row.get("period_type"),
        row.get("scope"),
    )


def main(probe_path: Path = DEFAULT_PROBE) -> int:
    reports = json.loads(probe_path.read_text(encoding="utf-8"))
    report = next((item for item in reports if item["sample"] == SAMPLE), None)
    if report is None:
        raise ValueError(f"probe file has no report named {SAMPLE!r}: {probe_path}")

    actual: dict[tuple[object, ...], list[dict[str, object]]] = {}
    for fact in report["facts"]:
        actual.setdefault(_base_identity(fact), []).append(fact)

    outcomes: Counter[str] = Counter()
    for metric, period, start, period_type, value in _GOLD:
        key = (metric, period, start, period_type, "consolidated")
        candidates = [fact for fact in actual.get(key, []) if fact.get("precision") == "exact"]
        if not candidates:
            outcome = "no_data"
        elif len(candidates) != 1:
            outcome = "mismatch"
        else:
            candidate = candidates[0]
            exact_caliber = (
                candidate.get("currency") == "HKD"
                and candidate.get("unit") == "million"
                and candidate.get("scale") == 1_000_000
            )
            outcome = (
                "match"
                if exact_caliber and Decimal(str(candidate["value"])) == Decimal(value)
                else "mismatch"
            )
        outcomes[outcome] += 1
        print(f"{metric} {period} expected={value} {outcome}")

    print(
        f"gold={len(_GOLD)} facts={len(report['facts'])} "
        f"match={outcomes['match']} mismatch={outcomes['mismatch']} "
        f"no_data={outcomes['no_data']}"
    )
    return int(outcomes["mismatch"] > 0 or outcomes["no_data"] > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", type=Path, default=DEFAULT_PROBE)
    args = parser.parse_args()
    raise SystemExit(main(args.probe))
