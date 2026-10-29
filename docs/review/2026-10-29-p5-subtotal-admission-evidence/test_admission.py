"""真实SAP快照的规则、版本及舍入限定回归。"""

# ruff: noqa: S101
import json
from pathlib import Path

from app.diligence.analysis import analyze_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs

BASE = Path(__file__).resolve().parent


def test_both_actual_native_reports_replay_signed_views_and_keep_caveat():
    outcomes = []
    for key in ("sap-2025", "sap-2024"):
        value = DiligenceInputs.model_validate_json((BASE / key / "inputs.json").read_bytes())
        report = analyze_diligence(value)
        verify_diligence(report, value)
        assert report.model_dump(mode="json") == json.loads(
            (BASE / key / "report.json").read_bytes()
        )
        assert len(value.target.snapshot.facts) == 12
        outcomes.extend(r.outcome.value for r in report.rules if r.code in ("R02", "R03"))
        assert "differences due to rounding" in (BASE / key / "review-notes.md").read_text(
            encoding="utf-8"
        )
    assert outcomes.count("clear") == 7 and outcomes.count("triggered") == 1


def test_same_period_versions_keep_their_own_source_and_values():
    values = {}
    for key in ("sap-2025", "sap-2024"):
        value = DiligenceInputs.model_validate_json((BASE / key / "inputs.json").read_bytes())
        doc = value.target.snapshot.analysis.documents[0]
        assert all(
            f.source.doc_id == doc.doc_id and f.source.file_sha256 == doc.file_sha256
            for f in value.target.snapshot.facts
        )
        values[key] = next(
            f.value
            for f in value.target.snapshot.facts
            if f.metric_code == "total_liabilities" and str(f.period.end) == "2024-12-31"
        )
    assert str(values["sap-2025"]) == "28431"
    assert str(values["sap-2024"]) == "28314"
