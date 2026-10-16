"""基础RAG完整冻结数据的离线交付回归；禁止网络，不拟合新阈值。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import zipfile
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import EvidenceBundleModel, RetrieveRequest
from app.rag.evaluation import DEFAULT_CALIBRATIONS, _constraints_view
from app.rag.original_html import read_html_regions
from app.rag.original_pdf import read_pdf_regions
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_calibration_inputs import load_eligibility_supplement, load_supplement
from scripts.p3_corpus_guard import file_sha
from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold
from scripts.p3_public_calibration_probe import calibration_score, verify_delivery_scope
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_score_calibration import PATHS, fit_train, validate_dev
from scripts.p3_source_alternative_overlay import approved_packet
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_relations import qualify_foundry_direction, qualify_project_scope
from scripts.p3_support_selection_encoding import decode_selection
from scripts.p3_support_semantic_audit import frozen_run

EVIDENCE = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def source_view(run, source_root, sample, item_index, fragment_index):
    """回读指定已封存片段的原始HTML行/节点或PDF页；不重新检索。"""
    require(
        0 <= sample < 880 and item_index >= 0 and fragment_index >= 0,
        "basic_rag_source_view_index_invalid",
    )
    verify_archived_run(run, EVIDENCE / "calibration-measurement-v2-results-index.json")
    row = json.loads((run / "samples" / f"{sample:03d}.json").read_bytes())
    fragment = row["bundle"]["items"][item_index]["source_fragments"][fragment_index]
    sources, _ = inventory(source_root)
    source = next(s for s in sources if s.document.source_sha256 == fragment["document_hash"])
    data = verified_bytes(source)
    locators = fragment["locators"]
    if data.startswith(b"%PDF-"):
        regions = list(
            read_pdf_regions(
                data,
                source_sha256=fragment["document_hash"],
                pages=frozenset(
                    loc["page_no"] for loc in locators if loc.get("page_no") is not None
                ),
            )
        )
    else:
        all_regions = read_html_regions(data, source_sha256=fragment["document_hash"])
        regions = []
        for region in all_regions:
            for loc in locators:
                anchor = loc.get("source_anchor")
                same_anchor = anchor is not None and region.source_anchor == anchor
                table, row_no = loc.get("table_ordinal"), loc.get("row_idx")
                same_row = (
                    table is not None
                    and table == region.table_ordinal
                    and row_no is not None
                    and region.row_idx is not None
                    and region.row_idx <= row_no < region.row_idx + region.row_span
                )
                if same_anchor or same_row:
                    regions.append(region)
                    break
    require(bool(regions), "basic_rag_source_view_no_native_context")
    return {
        "source_sample": f"samples/{sample:03d}.json",
        "sample_sha256": file_sha(run / "samples" / f"{sample:03d}.json"),
        "query_id": row["query_id"],
        "item_index": item_index,
        "fragment_index": fragment_index,
        "source_path": source.path.relative_to(source_root).as_posix(),
        "source_sha256": fragment["document_hash"],
        "delivered_fragment": fragment,
        "original_regions": [asdict(r) for r in regions],
        "new_model_calls": 0,
        "all_corpus_quotes_realigned": False,
        "semantic_support_verified": False,
    }


@contextmanager
def no_network():
    """离线阶段即使误接了HTTP/数据库，也在建立连接前失败。"""

    def refuse(*args, **kwargs):
        raise RuntimeError("basic_rag_offline_network_forbidden")

    with (
        patch.object(socket.socket, "connect", refuse),
        patch.object(socket, "create_connection", refuse),
    ):
        yield


def verify_archived_run(run: Path, index_path: Path) -> dict:
    index = json.loads(index_path.read_bytes())
    records = {r["path"]: r for r in index["members"]}
    manifest_record = records["run/files.sha256.json"]
    require(
        file_sha(run / "files.sha256.json") == manifest_record["sha256"],
        "basic_rag_unregistered_run",
    )
    count = 0
    for part in index["parts"]:
        path = index_path.parent / part["file"]
        require(
            path.stat().st_size == part["bytes"] and file_sha(path) == part["sha256"],
            "basic_rag_archive_part_drift",
        )
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                record, raw = records[name], archive.read(name)
                require(
                    record["part"] == path.name
                    and len(raw) == record["bytes"]
                    and content_sha256(raw) == record["sha256"],
                    "basic_rag_archive_member_drift",
                )
                count += 1
    require(count == index["raw_members"] == len(records), "basic_rag_archive_population_changed")
    manifest = json.loads((run / "files.sha256.json").read_bytes())
    for name, digest in manifest.items():
        path = (run / name).resolve(strict=True)
        require(
            path.is_relative_to(run.resolve()) and file_sha(path) == digest,
            "basic_rag_run_file_drift",
        )
    return {
        "archive_parts": len(index["parts"]),
        "archive_members": count,
        "run_files": len(manifest),
        "index_sha256": file_sha(index_path),
        "run_manifest_sha256": file_sha(run / "files.sha256.json"),
    }


def value_tuple(item):
    return Decimal(str(item["value"])), item["unit"], item["scale"], item["currency"]


def fact_matches(item, truth, request, ids, documents):
    identity = truth.identity
    fields = (
        "metric_code",
        "scope",
        "period_type",
        "period_start",
        "period_end",
        "unit",
        "scale",
        "currency",
    )
    return (
        item["source_type"] == "fact"
        and item.get("fact_id") in ids
        and item.get("entity_id") == request["entity_id"]
        and all(item.get(k) == getattr(identity, k) for k in fields)
        and Decimal(item["value"]) == Decimal(truth.value)
        and any(
            f["document_hash"] == documents[identity.document_id].source_sha256
            for f in item["source_fragments"]
        )
    )


def numeric_slots(case, bundle, request, binding, documents):
    """沿用历史独立审计的身份/精度/计算输入检查，不能只比数值。"""
    expected = (case.answer_slots or []) if case.intent in {"fact_query", "compute"} else []
    actual = bundle["answer_slots"]
    require(len(actual) == len(expected), "basic_rag_numeric_slot_count_changed")
    items = {i["evidence_id"]: i for i in bundle["items"]}
    used = set()
    for slot in expected:
        hits = []
        for index, candidate in enumerate(actual):
            item = items.get(candidate["evidence_id"])
            if index in used or item is None or candidate["value_source_tier"] != slot.carrier:
                continue
            value = Decimal(slot.value), slot.unit, slot.scale, slot.currency
            if value_tuple(candidate) != value or value_tuple(item) != value:
                continue
            if slot.fact is not None:
                if not fact_matches(item, slot.fact, request, binding["fact_ids"], documents):
                    continue
            elif slot.calculation is not None:
                calc = slot.calculation
                inputs = [
                    i
                    for i in items.values()
                    if i["source_type"] == "fact" and i["fact_id"] in item.get("input_fact_ids", [])
                ]
                if (
                    item["source_type"] != "calc"
                    or item.get("calc_formula") != calc.formula
                    or len(inputs) != len(calc.inputs)
                    or Decimal(item["value"]) != calc.expected_value()
                    or not all(
                        sum(
                            fact_matches(i, t, request, binding["fact_ids"], documents)
                            for i in inputs
                        )
                        == 1
                        for t in calc.inputs
                    )
                ):
                    continue
            else:
                continue
            hits.append(index)
        require(len(hits) == 1, "basic_rag_numeric_identity_value_or_inputs_mismatch")
        used.add(hits[0])
    return len(expected)


def replay_experimental_responses(source: Path, output: Path) -> dict:
    frozen_run(source, "support-native-selection-v2")
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    require(len(plans) == 30, "basic_rag_experimental_denominator_changed")
    rows, recovered, kept, rejected = [], 0, 0, 0
    for index, plan in enumerate(plans):
        original = json.loads((source / "samples" / f"{index:03d}.json").read_bytes())
        body = json.loads(original["http_attempts"][0]["response_text"])
        require(
            body["model"] == "deepseek-v4-pro" and body["choices"][0]["finish_reason"] == "stop",
            "basic_rag_experimental_response_incomplete",
        )
        payload = json.loads((source / "inputs" / f"{index:03d}.json").read_bytes())
        value = json.loads(body["choices"][0]["message"]["content"])
        raw, decoding = decode_selection(plan["bundle"], payload, value)
        directed, direction = qualify_foundry_direction(payload["query"], plan["bundle"], raw)
        effective, project = qualify_project_scope(plan["bundle"], payload, directed)
        if original["status"] == "executed":
            require(
                original["response"] == effective.model_dump(),
                "basic_rag_previous_valid_response_changed",
            )
            kept += 1
        else:
            recovered += 1
        rejected += raw.decision == "supported" and effective.decision != "supported"
        rows.append(
            {
                **original,
                "status": "executed",
                "verification": effective.decision,
                "certificate_score": certificate_score(plan["bundle"], plan["path"], effective),
                "original_measurement_status": original["status"],
                "response": effective.model_dump(),
                "decoding": decoding,
                "qualification": {"direction": direction, "project": project},
            }
        )
    write_new(
        output / "experimental-response-replay.json",
        {
            "rows": rows,
            "outcomes": outcomes(plans, rows),
            "preserved_valid": kept,
            "lossless_encoding_recovered": recovered,
            "raw_supported_qualified_unknown": rejected,
            "new_paid_model_calls": 0,
            "production_integration": False,
        },
    )
    return {
        "registered": 30,
        "preserved_valid": kept,
        "lossless_encoding_recovered": recovered,
        "raw_supported_qualified_unknown": rejected,
        "new_paid_model_calls": 0,
    }


def approved_overlay(run: Path, output: Path) -> dict:
    directory = ROOT / "docs/evaluation/p3/public-apple-license-source-overlay-v1"
    manifest = json.loads((directory / "files.sha256.json").read_bytes())
    for name, digest in manifest.items():
        require(file_sha(directory / name) == digest, "basic_rag_approved_overlay_drift")
    _, receipt = approved_packet(ROOT / "docs/evaluation/p3/public-apple-license-source-review-v1")
    rows = json.loads((directory / "reviewed-train-labels.json").read_bytes())["rows"]
    require(len(rows) == 8, "basic_rag_approved_overlay_population_changed")
    for row in rows:
        path = run / row["sample_file"]
        require(file_sha(path) == row["sample_sha256"], "basic_rag_approved_overlay_sample_changed")
        original = json.loads(path.read_bytes())
        require(
            original["split"] == "train"
            and original["support_label"] == row["base_support_label"]
            and original["score"] == row["native_score"],
            "basic_rag_approved_overlay_base_changed",
        )
    result = {
        "approved_question_ids": receipt["question_ids"],
        "registered_windows": len(rows),
        "labels_changed_in_separate_reference": sum(
            r["base_support_label"] != r["reviewed_support_label"] for r in rows
        ),
        "overlay_manifest_sha256": file_sha(directory / "files.sha256.json"),
        "rows": rows,
        "historical_labels_rewritten": False,
        "new_threshold_fit": False,
    }
    write_new(output / "approved-source-overlay.json", result)
    return {k: v for k, v in result.items() if k != "rows"}


def audit(run: Path, binding: Path, source_root: Path, output: Path) -> dict:
    sealed = verify_archived_run(run, EVIDENCE / "calibration-measurement-v2-results-index.json")
    original = json.loads((run / "summary.json").read_bytes())
    require(
        original["calls"] == 880 and not original["private_holdout_read"],
        "basic_rag_original_population_wrong",
    )
    for prefix in ("", "original-store-"):
        require(
            (run / f"guard/{prefix}before.json").read_bytes()
            == (run / f"guard/{prefix}after.json").read_bytes(),
            "basic_rag_historical_guard_mismatch",
        )
    code = json.loads((run / "source-index.json").read_bytes())["files"]
    differences, app_count = [], 0
    for stem in ("source", "protocol", "reviews"):
        with zipfile.ZipFile(run / (stem + ".zip")) as archive:
            for record in json.loads((run / (stem + "-index.json")).read_bytes())["files"]:
                require(
                    content_sha256(archive.read(record["path"])) == record["sha256"],
                    "basic_rag_original_code_or_policy_drift",
                )
                if stem == "source" and record["path"].startswith("backend/app/"):
                    app_count += 1
                    if file_sha(ROOT / record["path"]) != record["sha256"]:
                        differences.append(record["path"])
    require(
        differences == ["backend/app/rag/query_analysis.py"], "basic_rag_unreviewed_runtime_change"
    )
    sources, _ = inventory(source_root)
    originals = [
        {
            "document_id": s.document.document_id,
            "split": s.document.split,
            "path": s.path.relative_to(source_root).as_posix(),
            "sha256": s.document.source_sha256,
            "bytes": len(verified_bytes(s)),
        }
        for s in sources
    ]
    write_new(output / "originals.json", {"documents": originals})
    gold, gold_sha = load_gold(
        binding / "gold.json", binding / "gold.access.json", operator="engineer"
    )
    cases = {c.gold_id: c for c in gold.cases}
    documents = {d.document_id: d for d in gold.documents}
    bindings = {r["gold_id"]: r for r in json.loads((binding / "case-bindings.json").read_bytes())}
    controls = {
        p["control"]["control_id"]: p["control"]
        for p in json.loads(PROPOSALS.read_bytes())["proposals"]
    }
    extra = [*load_supplement(), *load_eligibility_supplement()]
    controls.update({r["control"]["control_id"]: r["control"] for r in extra})
    inputs = json.loads((run / "inputs.json").read_bytes())
    planned = {r["query_id"]: r for r in inputs["cases"]}
    require(
        inputs["gold_sha256"] == gold_sha
        and len(planned) == 220
        and set(planned) == cases.keys() | controls.keys(),
        "basic_rag_input_population_changed",
    )
    hashes = {d.document_id: d.source_sha256 for d in gold.documents}
    hashes.update({r["source"]["document_id"]: r["source"]["source_sha256"] for r in extra})
    live_docs = {}
    for key, record in planned.items():
        names = cases[key].allowed_document_ids if key in cases else controls[key]["document_ids"]
        for doc_id, name in zip(record["request"]["allowed_doc_ids"], names, strict=True):
            require(
                doc_id not in live_docs or live_docs[doc_id] == hashes[name],
                "basic_rag_document_mapping_changed",
            )
            live_docs[doc_id] = hashes[name]
    counts, states, complete = Counter(), Counter(), Counter()
    rows, parser = [], {}
    for path in sorted((run / "samples").glob("*.json")):
        row = json.loads(path.read_bytes())
        key, requested = row["query_id"], planned[row["query_id"]]["request"]
        require(
            row["status"] == "executed" and row["split"] == planned[key]["split"],
            "basic_rag_incomplete_sample",
        )
        bundle = row["bundle"]
        EvidenceBundleModel.model_validate(bundle)
        verify_delivery_scope(
            bundle,
            SimpleNamespace(allowed_doc_ids=[UUID(d) for d in requested["allowed_doc_ids"]]),
            live_docs,
        )
        require(
            calibration_score(bundle, row["path"]) == row["score"], "basic_rag_native_score_changed"
        )
        counts["fragments"] += sum(len(i["source_fragments"]) for i in bundle["items"])
        counts["locators"] += sum(
            len(f["locators"]) for i in bundle["items"] for f in i["source_fragments"]
        )
        states[bundle["sufficiency"]] += 1
        counts["historical_" + bundle["retrieval_health"]] += 1
        counts["historical_failed_channels"] += sum(
            c["status"] == "failed" for c in bundle["channel_diagnostics"]
        )
        parsed = _parse(RetrieveRequest.model_validate(requested))
        require(parsed.query == requested["query"], "basic_rag_original_query_rewritten")
        current = _constraints_view(parsed)
        record = parser.setdefault(
            key,
            {
                "query_id": key,
                "split": row["split"],
                "query": requested["query"],
                "request": requested,
                "current_constraints": current,
                "historical_constraint_differences": {},
            },
        )
        require(record["current_constraints"] == current, "basic_rag_nondeterministic_query_parse")
        different = {
            k: {"historical": bundle["constraints"].get(k), "current": v}
            for k, v in current.items()
            if bundle["constraints"].get(k) != v
        }
        if different:
            record["historical_constraint_differences"][row["path"]] = different
        if key in cases:
            require(
                row["support_label"] == int(row["full_source_score"]["complete"]),
                "basic_rag_historical_source_label_mismatch",
            )
            counts["numeric_slots"] += numeric_slots(
                cases[key], bundle, requested, bindings[key], documents
            )
            if cases[key].intent not in {"fact_query", "compute"}:
                for slot in cases[key].answer_slots or []:
                    if slot.fact is not None:
                        require(
                            sum(
                                fact_matches(
                                    i, slot.fact, requested, bindings[key]["fact_ids"], documents
                                )
                                for i in bundle["items"]
                            )
                            == 1,
                            "basic_rag_auxiliary_fact_mismatch",
                        )
                        counts["auxiliary_facts"] += 1
            complete[f"{row['path']}/{row['split']}"] += row["full_source_score"]["complete"]
        else:
            counts["negative"] += 1
            require(
                bundle["sufficiency"] == controls[key]["expected_sufficiency"]
                and not bundle["answer_slots"],
                "basic_rag_negative_behavior_changed",
            )
        rows.append(row)
    require(
        len(rows) == 880 and len({(r["query_id"], r["path"]) for r in rows}) == 880,
        "basic_rag_missing_or_duplicate_row",
    )
    require(
        Counter(r["path"] for r in rows) == dict.fromkeys(PATHS, 220),
        "basic_rag_path_population_changed",
    )
    require(
        Counter(r["split"] for r in rows) == {"train": 540, "dev": 340},
        "basic_rag_split_population_changed",
    )
    eligible = [r for r in rows if r["calibration_applicable"]]
    train = [r for r in eligible if r["split"] == "train"]
    frozen = json.loads((run / "train-frozen.json").read_bytes())
    require(
        canonical_sha256(train) == frozen["train_data_sha256"]
        and frozen["frozen_before_first_dev_request"]
        and not frozen["dev_used_for_selection"],
        "basic_rag_train_freeze_changed",
    )
    calibration = load_adopted(
        ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    ).calibration
    recomputed = fit_train(train, calibration)
    require(
        all(recomputed["paths"][p] == frozen["paths"][p] for p in PATHS),
        "basic_rag_historical_train_fit_changed",
    )
    dev = validate_dev([r for r in eligible if r["split"] == "dev"], frozen, calibration)
    require(
        dev == json.loads((run / "dev-validation.json").read_bytes()),
        "basic_rag_historical_dev_changed",
    )
    require(not DEFAULT_CALIBRATIONS.all(), "basic_rag_production_calibration_not_empty")
    write_new(output / "parser-replay.json", {"cases": list(parser.values())})
    write_new(
        output / "historical-calibration-replay.json",
        {
            "train": recomputed,
            "dev": dev,
            "new_thresholds_registered": False,
            "historical_labels_unchanged": True,
        },
    )
    result = {
        "schema_version": "p3-basic-rag-offline-replay-v1",
        "sealed_evidence": sealed,
        "historical_rows": len(rows),
        "public_queries": len(parser),
        "counts": dict(counts),
        "source_complete_historical": dict(complete),
        "historical_sufficiency": dict(states),
        "runtime_app_files_compared": app_count,
        "runtime_differences_from_generation": differences,
        "generation_source_files": len(code),
        "original_documents_reloaded": len(originals),
        "parser_changed_queries": sum(
            bool(r["historical_constraint_differences"]) for r in parser.values()
        ),
        "historical_calibration_paths_passed": sum(p["passed"] for p in dev["paths"].values()),
        "new_paid_model_calls": 0,
        "new_database_connections": 0,
        "online_requests_executed": 0,
        "production_global_calibrations_registered": False,
        "private_holdout_read": False,
        "scope_quote_normalization_and_hash_verified": True,
        "all_quote_characters_independently_realigned_to_original": False,
        "fresh_train_dev_or_fullchain_acceptance": False,
        "formal_p3_acceptance": False,
    }
    result["approved_source_overlay"] = approved_overlay(run, output)
    result["experimental_replay"] = replay_experimental_responses(
        source_root / "backend/var/p3-support-native-selection-repair-v2", output
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--view-sample", type=int)
    parser.add_argument("--item-index", type=int, default=0)
    parser.add_argument("--fragment-index", type=int, default=0)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    code_paths = [*(ROOT / "backend/app").rglob("*.py"), Path(__file__).resolve()]
    before = {p.relative_to(ROOT).as_posix(): file_sha(p) for p in sorted(code_paths)}
    with no_network():
        if args.view_sample is None:
            result = audit(args.run, args.binding, args.source_root, args.output)
        else:
            result = source_view(
                args.run, args.source_root, args.view_sample, args.item_index, args.fragment_index
            )
    require(
        all(file_sha(ROOT / n) == h for n, h in before.items()),
        "basic_rag_replay_code_changed_during_execution",
    )
    result.update(replay_code_sha256=canonical_sha256(before), replay_code_unchanged=True)
    write_new(args.output / "replay-code.json", {"files": before})
    write_new(args.output / "summary.json", result)
    write_new(
        args.output / "files.sha256.json",
        {p.name: file_sha(p) for p in args.output.iterdir() if p.is_file()},
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
