"""Verify and recompute an isolated V1/V2 HTTP fast-path receipt archive."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, JsonValue

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.p3_gold_contract import Digest, StrictModel, Text, canonical_sha256, read_json

Lane = Literal["v1", "v2"]
Kind = Literal["explicit", "follow_up"]
Nonnegative = Annotated[int, Field(ge=0)]


class ReceiptBinding(StrictModel):
    candidate_sha256: Digest
    setup_sha256: Digest
    execution: Literal["isolated_development_http"]


class ArchiveBinding(ReceiptBinding):
    files: Annotated[dict[Text, Digest], Field(min_length=1)]
    setup: dict[str, JsonValue]


class PairProtocol(StrictModel):
    warmup_pairs: Nonnegative
    measured_pairs: Annotated[int, Field(ge=2)]
    order: Literal["reverse every two pairs"]
    development_reference_ms: Nonnegative


class Arm(StrictModel):
    request_sha256: Digest
    response_sha256: Digest
    status: int
    latency_ns: Nonnegative
    evidence_sha256: Digest | None


class Arms(StrictModel):
    v1: Arm
    v2: Arm


class PairReceipt(ReceiptBinding):
    seq: Annotated[int, Field(ge=1)]
    kind: Kind
    warmup: bool
    order: Annotated[list[Lane], Field(min_length=2, max_length=2)]
    arms: Arms
    same_answer: bool
    added_ns: int


class Counters(StrictModel):
    model_dispatches: Nonnegative
    model_ledger_rows: Nonnegative
    history_reads: Nonnegative
    published_episodes: dict[Lane, Nonnegative]


def _protocol(binding: ArchiveBinding) -> PairProtocol:
    if canonical_sha256(binding.files) != binding.candidate_sha256:
        raise ValueError("candidate inventory digest differs from the binding")
    if canonical_sha256(binding.setup) != binding.setup_sha256:
        raise ValueError("setup digest differs from the binding")
    return PairProtocol.model_validate(
        {key: binding.setup.get(key) for key in PairProtocol.model_fields}
    )


def _p95_ns(values: list[int]) -> int:
    rank = (95 * len(values) + 99) // 100
    return sorted(values)[rank - 1]


def _ms(value_ns: int) -> float:
    return round(value_ns / 1_000_000, 3)


def score_archive(binding: ArchiveBinding, pairs: list[PairReceipt], counters: Counters) -> dict:
    protocol = _protocol(binding)
    if len(pairs) != protocol.warmup_pairs + protocol.measured_pairs:
        raise ValueError("wrong number of pair receipts")
    request_hashes: set[str] = set()
    measured = []
    for index, pair in enumerate(pairs):
        if (
            pair.candidate_sha256 != binding.candidate_sha256
            or pair.setup_sha256 != binding.setup_sha256
        ):
            raise ValueError(f"pair {pair.seq}: candidate or setup binding differs")
        kind = "explicit" if index % 2 == 0 else "follow_up"
        order = ["v1", "v2"] if (index // 2) % 2 == 0 else ["v2", "v1"]
        if (
            pair.seq != index + 1
            or pair.kind != kind
            or pair.order != order
            or pair.warmup != (index < protocol.warmup_pairs)
        ):
            raise ValueError(f"pair {pair.seq}: sequence, kind, order or warmup differs from setup")
        old, new = pair.arms.v1, pair.arms.v2
        for arm in (old, new):
            if arm.request_sha256 in request_hashes:
                raise ValueError(f"pair {pair.seq}: duplicate request digest")
            request_hashes.add(arm.request_sha256)
        if not (
            old.status == new.status == 200
            and old.evidence_sha256 is not None
            and old.evidence_sha256 == new.evidence_sha256
            and pair.same_answer
        ):
            raise ValueError(f"pair {pair.seq}: answers lack matching evidence")
        if pair.added_ns != new.latency_ns - old.latency_ns:
            raise ValueError(f"pair {pair.seq}: latency difference does not match the two arms")
        if not pair.warmup:
            measured.append(pair)

    added_p95 = _p95_ns([pair.added_ns for pair in measured])
    return {
        **binding.model_dump(mode="json", exclude={"files", "setup"}),
        "pairs_sha256": canonical_sha256([pair.model_dump(mode="json") for pair in pairs]),
        "pairs": len(measured),
        "warmup_pairs": protocol.warmup_pairs,
        "answers_equal": len(measured),
        "v1_p95_ms": _ms(_p95_ns([pair.arms.v1.latency_ns for pair in measured])),
        "v2_p95_ms": _ms(_p95_ns([pair.arms.v2.latency_ns for pair in measured])),
        "added_p95_ms": _ms(added_p95),
        "added_p95_ms_by_kind": {
            kind: _ms(_p95_ns([pair.added_ns for pair in measured if pair.kind == kind]))
            for kind in ("explicit", "follow_up")
        },
        "within_development_reference": added_p95 <= protocol.development_reference_ms * 1_000_000,
        **counters.model_dump(mode="json"),
    }


def verify_archive(directory: Path) -> dict:
    binding = ArchiveBinding.model_validate(read_json((directory / "binding.json").read_bytes()))
    protocol = _protocol(binding)
    paths = [
        directory / f"pair-{seq:02}.json"
        for seq in range(1, protocol.warmup_pairs + protocol.measured_pairs + 1)
    ]
    if set(directory.glob("pair-*.json")) != set(paths):
        raise ValueError("pair files are missing or outside the frozen sequence")
    pairs = [PairReceipt.model_validate(read_json(path.read_bytes())) for path in paths]
    report = read_json((directory / "report.json").read_bytes())
    if not isinstance(report, dict):
        raise ValueError("report must be a JSON object")
    counters = Counters.model_validate({key: report.get(key) for key in Counters.model_fields})
    reconstructed = score_archive(binding, pairs, counters)
    if canonical_sha256(reconstructed) != canonical_sha256(report):
        raise ValueError("saved report differs from the reconstructed report")
    seeds = binding.setup.get("seeds")
    if not isinstance(seeds, list) or counters.published_episodes != {
        "v1": 0,
        "v2": len(seeds) + len(pairs),
    }:
        raise ValueError("published episode counters do not match the frozen setup")
    if counters.history_reads or counters.model_dispatches or counters.model_ledger_rows:
        raise ValueError("unexpected history reads or model calls on the fast path")
    return reconstructed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        report = verify_archive(args.archive)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
