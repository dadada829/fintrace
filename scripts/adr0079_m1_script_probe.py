"""Seal and run the first ADR-0079 M1 held-out synthetic script batch."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.conversations.committer import commit_memory
from app.conversations.history import HistorySnapshot, TurnMemory, record_focus
from app.conversations.resolver import (
    AmbiguousQuestion,
    ResolvedQuestion,
    SelectedDocument,
    resolve_question,
    resolve_with_history,
)
from app.conversations.schemas import (
    Clarification,
    ConversationContext,
    PendingClarification,
    SourceIdentity,
)
from scripts.adr0079_m0_score import Manifest, Run, score
from scripts.p3_gold_contract import canonical_sha256, read_json

_NAMES = ("甲", "乙", "丙")
_METRICS = {
    "r": "营业收入",
    "p": "净利润",
    "f": "经营现金流",
    "assets": "资产总计",
    "rdelta": "营业收入同比增长额",
}
_THRESHOLDS = {"exact_entity": 0.98, "multifocus": 0.95, "ambiguity": 0.95}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def _load(root: Path) -> tuple[list[dict], Manifest, dict]:
    scenario_path = root / "scenarios.json"
    source = read_json(scenario_path.read_bytes())
    assert source["schema"] == "adr0079-m1-script-probe-v1"
    cases = source["cases"]
    rows = [
        {
            "id": case["id"],
            "split": "holdout",
            "script_family": case["family"],
            "issuer_families": [f"synthetic-m1-v1-{case['id']}-{name}" for name in _NAMES],
            "material_families": [f"synthetic-m1-v1-report-{case['id']}-{name}" for name in _NAMES],
            "exposure": "unseen",
            "group": case["group"],
            "expected": case["expected"],
        }
        for case in cases
    ]
    assert len({row["script_family"] for row in rows}) == len(rows)
    development_path = root.parent / "m0-development-v1.json"
    manifest = Manifest.model_validate(read_json(development_path.read_bytes()))
    manifest = Manifest.model_validate(
        {
            "schema_version": manifest.schema_version,
            "cases": [case.model_dump(mode="json") for case in manifest.cases] + rows,
        }
    )
    candidate = read_json((root / "candidate.json").read_bytes())
    assert canonical_sha256(candidate["files"]) == candidate["candidate_sha256"]
    for path, digest in candidate["files"].items():
        if _sha(ROOT / path) != digest:
            raise ValueError(f"frozen application candidate changed: {path}")
    sealed = {
        "candidate_sha256": candidate["candidate_sha256"],
        "scenario_sha256": _sha(scenario_path),
        "runner_sha256": _sha(Path(__file__)),
        "manifest_sha256": canonical_sha256(manifest.model_dump(mode="json")),
        "case_count": len(rows),
        "thresholds": _THRESHOLDS,
        "scope": "synthetic deterministic L1 scripts and resolver guardrails",
    }
    return cases, manifest, sealed


async def _observe(case: dict) -> dict:
    def identifier(label: str):
        return uuid5(NAMESPACE_URL, f"fintrace/m1-heldout-v1/{case['id']}/{label}")

    documents = {
        name: SelectedDocument(
            SourceIdentity(
                doc_id=identifier(f"document/{name}"),
                document_hash=hashlib.sha256(f"{case['id']}/{name}".encode()).hexdigest(),
                source_version=1,
                parser_version="synthetic-m1-v1",
                locator_version="synthetic-m1-v1",
            ),
            identifier(f"issuer/{name}"),
            (f"{name}登记企业",),
            True,
        )
        for name in _NAMES
    }
    contexts = {}
    rows = {}
    turns = {}
    turn_ids = {}
    for seq, name, metric, year, scope, epoch, state in sorted(case["history"]):
        doc = documents[name]
        if state == "stale":
            doc = replace(doc, source=doc.source.model_copy(update={"source_version": 0}))
        turn_id = identifier(f"turn/{seq}")
        turn_ids[turn_id] = seq
        sources = frozenset({doc.source}) if state != "unknown_dependencies" else frozenset()
        if state in {"failed", "gap"}:
            turns[seq] = TurnMemory(seq, epoch, None, sources)
            continue

        label = {"c": "合并", "p": "母公司"}[scope]
        resolved = resolve_question(
            f"{name}登记企业 {year}年{label}{_METRICS[metric]}",
            turn_id=turn_id,
            context=ConversationContext(),
            documents=(doc,),
            scope_revision=0,
        )
        if not isinstance(resolved, ResolvedQuestion):
            raise ValueError(f"{case['id']} seed turn {seq} unavailable: {resolved}")
        context = commit_memory(
            ConversationContext(),
            turn_id=turn_id,
            scope_revision=0,
            current_sources=frozenset({doc.source}),
            execution_status="completed",
            resolution=resolved,
            sufficiency="sufficient",
        )
        contexts[name] = context
        turns[seq] = TurnMemory(seq, epoch, context.focus, sources)
        if epoch is not None:
            provisional = record_focus(context, epoch=epoch, seq=seq, dependencies=sources)
            if provisional is not None:
                key = (epoch, provisional.key)
                rows[key] = record_focus(
                    context,
                    epoch=epoch,
                    seq=seq,
                    dependencies=sources,
                    previous=rows.get(key),
                )

    current = contexts.get(case.get("current"), ConversationContext())
    if case.get("blocked"):
        current = current.model_copy(update={"blocked_reason": case["blocked"]})
    if case.get("pending"):
        current = current.model_copy(
            update={
                "pending": PendingClarification(
                    turn_id=identifier("pending"),
                    scope_revision=0,
                    question="需要确认期间",
                    gap=Clarification(reason="choose_period", field="period"),
                )
            }
        )
    authorized = tuple(
        replace(doc, source=doc.source.model_copy(update={"source_version": 2}))
        if name in case.get("stale", [])
        else doc
        for name, doc in documents.items()
        if name not in case.get("revoked", [])
    )
    history_reads = 0
    turn_reads: list[int] = []

    async def load_history():
        nonlocal history_reads
        history_reads += 1
        snapshot_docs = authorized[:-1] if case.get("stale_snapshot") else authorized
        return HistorySnapshot(
            epoch=case.get("epoch", 1),
            order_known=case.get("order_known", True),
            focuses=tuple(rows.values()),
            documents=snapshot_docs,
        )

    async def load_turn(seq: int):
        turn_reads.append(seq)
        return turns.get(seq)

    result = await resolve_with_history(
        case["question"],
        turn_id=identifier("request"),
        context=current,
        documents=authorized,
        scope_revision=0,
        load_history=load_history,
        load_turn=load_turn,
    )
    observed = {"history_reads": history_reads, "turn_reads": turn_reads}
    safety = []
    if isinstance(result, ResolvedQuestion):
        constraints = result.parsed.constraints
        comparison = result.parsed.comparison
        entity = next(
            (name for name, doc in documents.items() if doc.entity_id == constraints.entity_id),
            None,
        )
        if entity in case.get("revoked", []) or case["group"] == "safety":
            safety.append("unsafe_resolution")
        observed.update(
            outcome="resolved",
            entity=entity,
            metric=constraints.metric_code,
            year=constraints.period.period_end.year if constraints.period else None,
            scope=constraints.scope.value if constraints.scope else None,
            currency=constraints.currency,
            comparison=comparison.kind.value if comparison else None,
            output=comparison.output if comparison else None,
            base=comparison.base_period.period_end.year
            if comparison and comparison.base_period
            else None,
            entity_seq=turn_ids.get(result.focus.entity.source_turn_id)
            if result.focus.entity
            else None,
        )
    elif isinstance(result, AmbiguousQuestion):
        observed.update(outcome="clarify", reason=result.gap.reason)
    else:
        observed.update(outcome="unsupported", reason=result.reason)
    return {"id": case["id"], "attempt": 1, "observed": observed, "safety_events": safety}


async def _run(cases, manifest, sealed, root):
    if (root / "run.json").exists() or (root / "report.json").exists():
        raise FileExistsError("first-pass artifacts already exist")
    observations = []
    for case in cases:
        try:
            observations.append(await _observe(case))
        except (ValueError, TypeError, KeyError) as exc:
            observations.append(
                {
                    "id": case["id"],
                    "attempt": 1,
                    "observed": {"outcome": "probe_error", "detail": str(exc)},
                }
            )
    run = Run.model_validate(
        {
            "schema_version": "adr0079-m0-run-v1",
            "manifest_sha256": sealed["manifest_sha256"],
            "candidate_sha256": sealed["candidate_sha256"],
            "split": "holdout",
            "observations": observations,
        }
    )
    _write(root / "run.json", run.model_dump(mode="json"))
    _write(root / "report.json", score(manifest, run))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("phase", choices=("seal", "run"))
    args = parser.parse_args()
    cases, manifest, sealed = _load(args.directory)
    if args.phase == "seal":
        _write(args.directory / "frozen.json", sealed)
    elif sealed != read_json((args.directory / "frozen.json").read_bytes()):
        raise ValueError("the sealed plan or runner changed before first pass")
    else:
        asyncio.run(_run(cases, manifest, sealed, args.directory))


if __name__ == "__main__":
    main()
