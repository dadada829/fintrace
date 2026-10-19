"""将用户复核的九组现金输入接入独立离线快照，不写源库或接通模型。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import (
    AnalysisPeriod,
    CellSource,
    FactsSnapshot,
    NarrativeSource,
    SnapshotArtifact,
    SnapshotFact,
)
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import CashComposition, DiligenceInputs, ReviewReceipt
from app.grounding.text import verify_text_numbers
from scripts.p5_admit_reviewed_audits import sha
from scripts.p5_development_data import json_bytes, write_new

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
OUT = BASE / "r05-admission-v1"
METRICS = {
    "opening": "cash_at_beginning_of_period",
    "cfo": "cfo_operating",
    "cfi": "cfi_investing",
    "cff": "cff_financing",
    "fx": "fx_effect_on_cash",
    "closing": "cash_at_end_of_period",
}


def checked_evidence(case, evidence, record):
    """准入前验证复核范围、完整表格证据、实际行片及源格，不依据算式猜测完整性。"""
    if (
        record["source_consistency"] != "consistent"
        or record["scope_consistency"] != "consistent"
        or record["cash_components_complete"] is not True
        or record["reviewed_cash_scope"] != case["cash_scope_proposal"]
        or record["reviewed_component_roles"] != list(case["values"])
        or record["cash_source_evidence_sha256"] != sha(json_bytes(case["values"]))
        or evidence["file_sha256"] != case["source_sha256"]
        or evidence["statement_cells_sha256"] != sha(json_bytes(evidence["statement_cells"]))
    ):
        raise ValueError("现金范围、完整性复核或表格来源不匹配")
    anchor = NarrativeSource.model_validate(evidence["scope_anchor"])
    for item in case["values"].values():
        cell = item["cell"]
        actual = evidence["cells"][cell["cell_id"]]
        matches = [r for r in evidence["statement_cells"] if str(r["cell_id"]) == cell["cell_id"]]
        if len(matches) != 1:
            raise ValueError("完整表格中源格身份不唯一")
        original = matches[0]
        if (
            (actual["row"], actual["col"], actual["raw_text"], actual["table_id"])
            != (cell["row_idx"], cell["col_idx"], cell["raw_text"], cell["table_id"])
            or original["raw_text"] != cell["raw_text"]
            or str(original["value_num"]) != item["value"]
            or actual["chunk_id"] != str(original["chunk_id"])
            or original["chunk_text"] != actual["chunk_text"]
            or str(original["chunk_table"]) != cell["table_id"]
            or original["chunk_row"] != cell["row_idx"]
            or sha(actual["chunk_text"].encode()) != actual["chunk_sha256"]
            or sha(actual["raw_text"].encode()) != cell["raw_sha256"]
        ):
            raise ValueError("源格与实际表格/行片不一致")
    anchor_chunks = [c for c in evidence["cells"].values() if c["chunk_id"] == str(anchor.chunk_id)]
    if (
        not anchor_chunks
        or anchor_chunks[0]["chunk_text"][anchor.start : anchor.end] != anchor.raw_text
        or anchor.doc_id.hex != record["doc_id"].replace("-", "")
        or anchor.file_sha256 != case["source_sha256"]
    ):
        raise ValueError("现金范围锚点未绑定实际来源")
    return anchor


def cash_fact(case, role, evidence, reference):
    item = case["values"][role]
    cell = item["cell"]
    actual = evidence["cells"][cell["cell_id"]]
    source = CellSource(
        doc_id=evidence["doc_id"],
        file_sha256=case["source_sha256"],
        table_id=cell["table_id"],
        table_ordinal=cell["ordinal"],
        cell_id=cell["cell_id"],
        row=cell["row_idx"],
        col=cell["col_idx"],
        chunk_id=actual["chunk_id"],
        raw_text=cell["raw_text"],
        raw_sha256=cell["raw_sha256"],
        header_path=cell["header_path"],
        cell_value=item["value"],
    )
    data = reference.model_dump(mode="json")
    data.update(
        fact_id=str(
            uuid5(NAMESPACE_URL, f"p5-reviewed-cash-r006:{case['case_id']}:{role}:{source.sha256}")
        ),
        metric_code=METRICS[role],
        period=case["period"],
        value=item["value"],
        label=item["label"],
        extractor="rule",
        confidence="1",
        unit_source="table",
        period_precision="exact",
        xbrl_agreement="no_data",
        source=source.model_dump(mode="json"),
    )
    return SnapshotFact.model_validate(data)


def admit(key, cases, records, review_sha, evidence):
    folder = BASE / "r11-admission-v1" / key
    old = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
    previous = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
    facts = list(old.target.snapshot.facts)
    additions = []
    compositions = []
    for case in cases:
        record = records[case["case_id"]]
        source = checked_evidence(case, evidence, record)
        period = AnalysisPeriod.model_validate(case["period"])
        reference = next(
            f for f in facts if f.metric_code == "cfo_operating" and f.period == period
        )
        for role, metric in METRICS.items():
            if role not in case["values"]:
                continue  # AAPL 未单列汇率，不生产零值事实。
            proposed = cash_fact(case, role, evidence, reference)
            existing = [f for f in facts if f.metric_code == metric and f.period == period]
            if existing:
                if (
                    len(existing) != 1
                    or existing[0].source != proposed.source
                    or existing[0].value != proposed.value
                ):
                    raise ValueError("现有现金流事实与复核源格不一致")
            else:
                additions.append(proposed)
                facts.append(proposed)
        payload = {
            "period": period,
            "component_metrics": tuple(METRICS[r] for r in case["values"] if r != "closing"),
            "source": source,
        }
        proposition = CashComposition.model_construct(**payload).proposition_sha256
        receipt = ReviewReceipt(
            source_sha256=source.raw_sha256,
            proposition_sha256=proposition,
            actor=record["review_actor"],
            version="p5-r05-user-round006-v1",
            mode="human_verified",
            reason=(
                f"用户确认本期间现金范围及组成项完整；原复核 {review_sha}；"
                f"完整源表 {evidence['statement_cells_sha256']}"
            ),
        )
        compositions.append(CashComposition(**payload, receipt=receipt))
    snapshot_data = old.target.snapshot.model_dump(mode="json")
    snapshot_data["facts"] = [f.model_dump(mode="json") for f in facts]
    snapshot = FactsSnapshot.model_validate(snapshot_data)
    target = SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256)
    data = old.model_dump(mode="json")
    data["target"] = target.model_dump(mode="json")
    data["cash_compositions"].extend(c.model_dump(mode="json") for c in compositions)
    data["policy"]["qualification_hashes"].extend(c.receipt.sha256 for c in compositions)
    data["policy"]["threshold_basis"] += (
        "；准入用户复核的三期完整现金组成项及源格，R12 金额资格仍开放。"
    )
    added_bytes = sum(len(f.source.raw_text.encode()) for f in additions) + sum(
        len(c.source.raw_text.encode()) for c in compositions
    )
    data["resources"]["profile"] += "-reviewed-r05-v1"
    data["resources"]["max_facts"] += len(additions)
    data["resources"]["max_text_bytes"] += added_bytes
    data["resources"]["basis"].append(
        f"只增加实际新增现金事实 {len(additions)} 条及源格/范围标签文本 {added_bytes} UTF-8 字节。"
    )
    updated = DiligenceInputs.model_validate(data)
    if updated.attribution is not None or updated.retrieval_manifest_sha256 is not None:
        raise ValueError("本步骤不得接通在线模型")
    for composition in compositions:
        verify_text_numbers(composition.source, updated)
    report = analyze_diligence(updated)
    verify_diligence(report, updated)
    rendered = render_diligence(report)
    before = {(r.code, r.period.sha256): r for r in previous.rules}
    changed = []
    for result in report.rules:
        prior = before[(result.code, result.period.sha256)]
        if result.code == "R05":
            if str(prior.outcome) != "unassessed" or str(result.outcome) != "clear":
                raise ValueError("已复核现金输入未使原 R05 未评估转为 clear")
            changed.append(result)
        elif (result.outcome, result.reason, result.inputs, result.measures) != (
            prior.outcome,
            prior.reason,
            prior.inputs,
            prior.measures,
        ):
            raise ValueError("无关规则结果变化")
    if len(changed) != 3 or rendered.unbound_occurrences:
        raise ValueError("现金准入数或数字绑定不符")
    files = {
        "inputs.json": updated.model_dump_json().encode(),
        "report.json": report.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "new-facts.json": json_bytes([f.model_dump(mode="json") for f in additions]),
        "cash-compositions.json": json_bytes([c.model_dump(mode="json") for c in compositions]),
    }
    for name, raw in files.items():
        write_new(OUT / key / name, raw)
    return {
        "source_id": key,
        "previous_input_sha256": old.sha256,
        "input_sha256": updated.sha256,
        "snapshot_sha256": target.snapshot_sha256,
        "report_sha256": report.sha256,
        "review_record_sha256": review_sha,
        "source_binding_sha256": sha(json_bytes(evidence)),
        "added_facts": len(additions),
        "current_facts": len(facts),
        "admitted_cash_compositions": len(compositions),
        "r05_unassessed_to_clear": len(changed),
        "added_text_bytes": added_bytes,
        "outcomes": {
            o: sum(str(r.outcome) == o for r in report.rules)
            for o in ("clear", "triggered", "unassessed")
        },
        "unbound_occurrences": rendered.unbound_occurrences,
        "files": {n: sha(raw) for n, raw in files.items()},
    }


def build():
    batch = PACKET / "batches/r05-cash-v1"
    review = PACKET / "reviews/round-006"
    record_raw = (review / "review.json").read_bytes()
    records = {r["case_id"]: r for r in json.loads(record_raw)}
    cases = json.loads((batch / "cases.json").read_bytes())
    for name, digest in json.loads((batch / "manifest.json").read_bytes())["files"].items():
        if sha((batch / name).read_bytes()) != digest:
            raise ValueError("已复核现金展示变化")
    golds = [
        RuleGold.model_validate(g)
        for g in json.loads((review / "development-gold.json").read_bytes())
    ]
    if (
        len(golds) != 9
        or {g.case_id for g in golds} != records.keys()
        or records.keys() != {c["case_id"] for c in cases}
    ):
        raise ValueError("运行准入必须对应本批九个已复核案例")
    for gold in golds:
        if (
            gold.triggered
            or gold.review_receipt_sha256 != sha(record_raw)
            or gold.review_actor != records[gold.case_id]["review_actor"]
        ):
            raise ValueError("现金准入缺少已复核负例")
    source_dir = BASE / "cash-source-binding-v1"
    manifest = json.loads((source_dir / "manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if sha((source_dir / name).read_bytes()) != digest:
            raise ValueError("现金源格回查证据变化")
    sources = []
    with patch.object(socket.socket, "connect", side_effect=AssertionError("现金准入禁止 TCP")):
        for key in dict.fromkeys(c["source_id"] for c in cases):
            evidence = json.loads((source_dir / f"{key}.json").read_bytes())
            if evidence["review_record_sha256"] != sha(record_raw):
                raise ValueError("源格回查绑定了不同复核记录")
            sources.append(
                admit(
                    key,
                    [c for c in cases if c["source_id"] == key],
                    records,
                    sha(record_raw),
                    evidence,
                )
            )
    result = {
        "schema_version": "p5-reviewed-r05-offline-admission-v1",
        "sources": sources,
        "admitted_cash_compositions": sum(s["admitted_cash_compositions"] for s in sources),
        "added_source_cell_facts": sum(s["added_facts"] for s in sources),
        "target_facts": sum(s["current_facts"] for s in sources),
        "outcomes": {
            o: sum(s["outcomes"][o] for s in sources) for o in ("clear", "triggered", "unassessed")
        },
        "unbound_occurrences": 0,
        "model_send_attempts": 0,
        "business_thresholds_calibrated": False,
        "formal_holdout_reports": 0,
    }
    write_new(OUT / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "sources"}


def verify_saved():
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    with patch.object(socket.socket, "connect", side_effect=AssertionError("现金回读禁止 TCP")):
        for expected in manifest["sources"]:
            folder = OUT / expected["source_id"]
            for name, digest in expected["files"].items():
                if sha((folder / name).read_bytes()) != digest:
                    raise ValueError("现金后继产物变化")
            inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
            if (
                inputs.sha256 != expected["input_sha256"]
                or report.sha256 != expected["report_sha256"]
            ):
                raise ValueError("现金输入或报告身份不同")
            if len(inputs.cash_compositions) != 3 or not all(
                inputs.admits(c.receipt) for c in inputs.cash_compositions
            ):
                raise ValueError("现金完整性回执未实际准入")
            verify_diligence(report, inputs)
            rendered = render_diligence(report)
            if (
                rendered.markdown.encode() != (folder / "report.md").read_bytes()
                or rendered.unbound_occurrences
            ):
                raise ValueError("现金报告回读或数字绑定失败")
    return {
        "verified_cash_compositions": manifest["admitted_cash_compositions"],
        "verified_target_facts": manifest["target_facts"],
        "unbound_occurrences": 0,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    sys.stdout.write(json.dumps(verify_saved() if args.verify_only else build()) + "\n")
