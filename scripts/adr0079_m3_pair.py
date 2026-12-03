"""Score first-pass M3 off/on receipts against one frozen memory manifest."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.adr0079_m0_score import (
    Manifest,
    Milliseconds,
    Observation,
    Run,
    Split,
    p95_ms,
    score,
)
from scripts.p3_gold_contract import Digest, StrictModel, Text, read_json

Cny = Annotated[str, Field(pattern=r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")]


class LedgerCall(StrictModel):
    role: Text
    step: Text | None
    state: Text
    reserved_cny: Cny
    measured_cny: Cny | None


class ArmReceipt(StrictModel):
    observation: Observation
    request_sha256: Digest
    response_sha256: Digest | None  # No HTTP response on a transport failure.
    latency_ms: Milliseconds
    dispatches: Annotated[int, Field(ge=0)]
    ledger: list[LedgerCall]


class PairedRun(StrictModel):
    schema_version: Literal["adr0079-m3-paired-run-v1"]
    manifest_sha256: Digest
    candidate_sha256: Digest
    setup_sha256: Digest
    split: Split
    execution: Literal["local_stub", "provider"]
    off: list[ArmReceipt]
    on: list[ArmReceipt]


def _score_arm(
    manifest: Manifest, run: PairedRun, rows: list[ArmReceipt], *, enabled: bool
) -> dict:
    fast_ids = {case.id for case in manifest.cases if case.split == run.split and case.fast_path}
    observations = []
    model_roles: Counter[str] = Counter()
    known, unknown = Decimal(0), Decimal(0)
    for row in rows:
        events = list(row.observation.safety_events)
        parser_calls = sum(call.step == "episode_parser" for call in row.ledger)
        if parser_calls and (not enabled or row.observation.id in fast_ids):
            events.append("unexpected_history_parser_call")
        if parser_calls > 1:
            events.append("repeated_history_parser_call")
        if row.dispatches > len(row.ledger):
            events.append("dispatch_without_ledger")
        for call in row.ledger:
            model_roles[call.role] += 1
            if call.measured_cny is None:
                unknown += Decimal(call.reserved_cny)
            else:
                known += Decimal(call.measured_cny)
                if Decimal(call.measured_cny) > Decimal(call.reserved_cny):
                    events.append("billing_bound_exceeded")
        observations.append(
            row.observation.model_copy(update={"safety_events": sorted(set(events))})
        )

    result = score(
        manifest,
        Run(
            schema_version="adr0079-m0-run-v1",
            manifest_sha256=run.manifest_sha256,
            candidate_sha256=run.candidate_sha256,
            split=run.split,
            observations=observations,
        ),
    )
    # M0's V1/V2 timing comparison is a different experiment from M3 off/on.
    del result["fast_path"]
    for row in rows:
        observed = row.observation.observed
        result["cases"][row.observation.id].update(
            outcome=observed.get("outcome"),
            reason=observed.get("reason"),
            http_status=observed.get("http_status"),
            latency_ms=row.latency_ms,
            dispatches=row.dispatches,
            ledger_states=dict(Counter(call.state for call in row.ledger)),
        )
    result["resources"] = {
        "latency_p95_ms": p95_ms([row.latency_ms for row in rows]),
        "dispatches": sum(row.dispatches for row in rows),
        "ledger_by_role": dict(model_roles),
        "measured_cny": format(known, "f"),
        "unknown_reserved_cny": format(unknown, "f"),
        "conservative_cny": format(known + unknown, "f"),
    }
    result["refusals"] = sum(row.observation.observed.get("outcome") == "reject" for row in rows)
    return result


def score_pair(manifest: Manifest, run: PairedRun) -> dict:
    off = _score_arm(manifest, run, run.off, enabled=False)
    on = _score_arm(manifest, run, run.on, enabled=True)
    off_times = {row.observation.id: row.latency_ms for row in run.off}
    on_times = {row.observation.id: row.latency_ms for row in run.on}
    paired = off_times.keys() & on_times.keys()
    fast = {case.id for case in manifest.cases if case.split == run.split and case.fast_path}
    changes = {"gained_correct": [], "lost_correct": []}
    for case_id, before in off["cases"].items():
        if case_id not in paired:
            continue
        after = on["cases"][case_id]
        if before["status"] != "correct" and after["status"] == "correct":
            changes["gained_correct"].append(case_id)
        elif before["status"] == "correct" and after["status"] != "correct":
            changes["lost_correct"].append(case_id)
    return {
        "execution": run.execution,
        "setup_sha256": run.setup_sha256,
        "pairs": [len(paired), len(off["cases"])],
        "groups_net_correct": {
            group: on["groups"][group][0] - before[0] for group, before in off["groups"].items()
        },
        "changes": changes,
        "fast_path": {
            "pairs": [len(paired & fast), len(fast)],
            "added_p95_ms": p95_ms([on_times[i] - off_times[i] for i in paired & fast]),
        },
        "off": off,
        "on": on,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("receipts", type=Path)
    args = parser.parse_args()
    manifest = Manifest.model_validate(read_json(args.manifest.read_bytes()))
    run = PairedRun.model_validate(read_json(args.receipts.read_bytes()))
    print(json.dumps(score_pair(manifest, run), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
