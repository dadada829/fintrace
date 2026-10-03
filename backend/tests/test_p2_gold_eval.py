"""用已冻结真实 pilot 的事实身份测试评测器；负例不充当业务金标准。"""

import json
import sys
import uuid
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts import p2_gold_eval as evaluator  # noqa: E402
from scripts.p2_gold_contract import load_manifest  # noqa: E402

from app.facts.xbrl import parse_companyfacts  # noqa: E402

PILOT = ROOT / "backend/tests/fixtures/p2/p2-pilot-v1.json"


def actual_for(gold):
    source = gold.sources[0].model_dump()
    source.update(cell_id="test-cell", chunk_id="test-row", document_sha256="0" * 64)
    return {**gold.model_dump(), "source": source, "fact_id": "test-id", "source_errors": []}


def complete_result(manifest):
    docs = {d.document_id: d for d in manifest.documents}
    return {
        "cases": [
            {
                **evaluator.score_case(g, [actual_for(g)]),
                "market": docs[g.document_id].market,
                "split": docs[g.document_id].split,
            }
            for g in manifest.facts
        ],
        "gates": [
            {"name": name, "exit_code": 0, "stdout": "通过", "stderr": ""}
            for name in evaluator.REQUIRED_GATES
        ],
        "serious_errors": [],
        "official_comparisons": [],
        "official_eligible_cases": [],
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("scope", "parent"),
        ("currency", "CNY"),
        ("scale", 1),
        ("period_type", "duration"),
        ("period_start", "2025-01-01"),
    ],
)
def test_complete_caliber_mismatch_is_serious(field, value):
    gold = load_manifest(PILOT)[0].facts[0]
    actual = actual_for(gold)
    actual[field] = value
    row = evaluator.score_case(gold, [actual])
    assert row["status"] == "mismatch" and row["serious_errors"] == ["caliber_mismatch"]


def test_query_missing_is_no_data_and_duplicate_active_is_serious():
    gold = load_manifest(PILOT)[0].facts[0]
    assert evaluator.score_case(gold, [])["status"] == "no_data"
    row = evaluator.score_case(gold, [actual_for(gold), actual_for(gold)])
    assert row["serious_errors"] == ["duplicate_active_identity"]


@pytest.mark.parametrize(
    "value,serious", [("Infinity", "nonfinite"), ("619003000", "value_magnitude_1000")]
)
def test_nonfinite_and_thousandfold_value_fail(value, serious):
    gold = load_manifest(PILOT)[0].facts[0]
    actual = actual_for(gold)
    actual["value"] = value
    row = evaluator.score_case(gold, [actual])
    assert row["status"] == "mismatch" and row["serious_errors"] == [serious]


@pytest.mark.parametrize("damage", ["cell", "row", "page", "bbox"])
def test_wrong_source_and_pdf_geometry_fail(damage):
    gold = next(g for g in load_manifest(PILOT)[0].facts if g.sources[0].page is not None)
    actual = actual_for(gold)
    if damage == "cell":
        actual["source_errors"] = ["unresolved_source_cell"]
    elif damage == "bbox":
        actual["source"]["bbox"] = None
    else:
        actual["source"][damage] += 1
    row = evaluator.score_case(gold, [actual])
    assert row["status"] == "mismatch" and row["serious_errors"]


@pytest.mark.parametrize("damage", ["omit", "duplicate", "unscored", "market", "split"])
def test_summary_refuses_denominator_or_slice_changes(damage):
    manifest = load_manifest(PILOT)[0]
    result = complete_result(manifest)
    if damage == "omit":
        result["cases"].pop()
    elif damage == "duplicate":
        result["cases"][0] = deepcopy(result["cases"][1])
    elif damage == "unscored":
        result["cases"][0]["status"] = "unscored"
    else:
        result["cases"][0][damage] = "holdout" if damage == "split" else "A_SHARE"
    with pytest.raises(ValueError):
        evaluator.summarize(manifest, result, manifest.readiness(approved=False))


@pytest.mark.parametrize("damage", ["empty", "duplicate", "failed", "skipped"])
def test_empty_failed_or_skipped_runtime_gate_cannot_pass(damage):
    manifest = load_manifest(PILOT)[0]
    result = complete_result(manifest)
    if damage == "empty":
        result["gates"] = []
    elif damage == "duplicate":
        result["gates"][0] = deepcopy(result["gates"][1])
    elif damage == "failed":
        result["gates"][0]["exit_code"] = 1
    else:
        result["gates"][1]["stdout"] = "34 passed, 1 skipped"
    summary = evaluator.summarize(manifest, result, manifest.readiness(approved=True))
    assert summary["status"] == "failed" and not summary["checks"]["runtime_gates"]


def test_pilot_cannot_close_p2_and_missing_fact_stays_in_denominator():
    manifest = load_manifest(PILOT)[0]
    result = complete_result(manifest)
    summary = evaluator.summarize(manifest, result, manifest.readiness(approved=True))
    assert summary["status"] == "incomplete"
    assert summary["metrics"]["end_to_end_exact"] == [76, 76]
    result["cases"][0]["status"] = "no_data"
    summary = evaluator.summarize(manifest, result, manifest.readiness(approved=True))
    assert summary["metrics"]["coverage"] == [75, 76]
    assert summary["metrics"]["end_to_end_exact"] == [75, 76]


def test_official_ambiguous_values_remain_comparable_before_extraction():
    manifest = load_manifest(PILOT)[0]
    gold, doc = manifest.facts[0], manifest.documents[0]
    observations = parse_companyfacts(
        json.loads((PILOT.parent / "789019-companyfacts.json").read_bytes()),
        accession=doc.references[0].accession,
    )
    assert evaluator.official_eligible(gold, observations, doc.entity_key)
    matching = next(
        obs
        for obs in observations
        if obs.metric_code == gold.metric_code and obs.period_end.isoformat() == gold.period_end
    )
    conflicting = replace(matching, value=matching.value + 1)
    assert evaluator.official_eligible(gold, [matching, conflicting], doc.entity_key)
    check = evaluator.validate_candidate(
        evaluator.as_candidate(gold.model_dump()),
        [matching, conflicting],
        entity_key=doc.entity_key,
    )
    assert check.agreement.value == "no_data"
    assert not evaluator.official_eligible(gold, observations, "another-entity")


def test_source_audit_does_not_repeat_whole_table_json_or_unrelated_cells():
    document_id, cell_id = uuid.uuid4(), uuid.uuid4()
    compiled = evaluator.source_query(document_id, [cell_id]).compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "tables.source_pages," not in sql and "tables.grid" not in sql
    assert "source_origin" in sql and "CAST(table_cells.row_idx AS VARCHAR)" in sql
    assert "table_cells.cell_id IN" in sql and "tables.doc_id =" in sql
    assert [cell_id] in compiled.params.values()


def test_official_comparison_cannot_drop_failed_items():
    manifest = load_manifest(PILOT)[0]
    result = complete_result(manifest)
    result["official_eligible_cases"] = [manifest.facts[0].case_id]
    with pytest.raises(ValueError, match="官方分母"):
        evaluator.summarize(manifest, result, [])


def test_summary_format_is_byte_frozen():
    manifest = load_manifest(PILOT)[0]
    summary = evaluator.summarize(
        manifest, complete_result(manifest), manifest.readiness(approved=False)
    )
    expected = PILOT.parent / "p2-evaluation-summary-v1.json"
    assert (
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    ).encode() == expected.read_bytes()


def test_markdown_reports_final_counts_and_keeps_raw_evidence_in_json_csv(tmp_path):
    manifest, digest = load_manifest(PILOT)
    result = complete_result(manifest)
    result["gates"][0]["stdout"] = "RAW_TEST_TRACE_SHOULD_REMAIN_IN_JSON"
    summary = evaluator.summarize(manifest, result, manifest.readiness(approved=False))
    summary["environment"] = {
        "started_at": manifest.frozen_at,
        "git_head": "report-format-test",
        "manifest_sha256": digest,
    }
    evaluator.write_outputs(tmp_path, summary, result)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "覆盖率：76/76" in report and "返回精确率：76/76" in report
    assert "试运行集不能关闭 P2" in report
    assert "RAW_TEST_TRACE" not in report and manifest.facts[0].case_id not in report
    assert "```json" not in report and "逐事实结果：[cases.csv]" in report
    details = json.loads((tmp_path / "details.json").read_bytes())
    assert details == result
    assert manifest.facts[0].case_id in (tmp_path / "cases.csv").read_text(encoding="utf-8")


def test_future_freeze_is_explicit_failure_with_saved_markdown(tmp_path, monkeypatch):
    manifest, digest = load_manifest(PILOT)
    future = manifest.model_copy(update={"frozen_at": "2100-01-01T00:00:00+00:00"})
    monkeypatch.setattr(evaluator, "load_manifest", lambda path: (future, digest))
    out = tmp_path / "future"
    monkeypatch.setattr(sys, "argv", ["p2_gold_eval.py", "--check-only", "--out-dir", str(out)])
    assert evaluator.main() == 1
    assert "冻结时间晚于" in (out / "report.md").read_text(encoding="utf-8")
