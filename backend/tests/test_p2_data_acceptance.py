"""真实 SEC 身份片段的嵌套日期及冻结字节/来源防线。"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_data_acceptance import html_identity, inventory, sha  # noqa: E402

CASES = json.loads(
    (ROOT / "backend/tests/fixtures/p2/dei-identity-regression-v1.json").read_bytes()
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: Path(c["path"]).stem)
def test_real_nested_dei_date_matches_archive_metadata(case):
    result = html_identity(case["html_excerpt"].encode())
    assert {k: result[k] for k in case["expected"]} == case["expected"]


def test_original_uppercase_month_is_exact_and_invalid_month_still_fails():
    case = json.loads(
        (ROOT / "backend/tests/fixtures/p2/dei-uppercase-original-v2.json").read_bytes()
    )
    assert html_identity(case["html_excerpt"].encode()) == case["expected"]
    with pytest.raises(ValueError, match="日期格式"):
        html_identity(case["html_excerpt"].replace("MAY", "UNKNOWN").encode())


def seed_case(tmp_path):
    case = CASES[0]
    path = tmp_path / "backend/var/samples/p1-unseen/aapl.htm"
    path.parent.mkdir(parents=True)
    path.write_bytes(case["html_excerpt"].encode())
    metadata = {
        "source_url": case["source_url"],
        "sha256": sha(path.read_bytes()),
        "split": "holdout",
        "production_parser_consumed": False,
    }
    path.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf-8")
    core = tmp_path / "backend/tests/fixtures/p1/core-v1.json"
    core.parent.mkdir(parents=True)
    core.write_text('{"documents":[]}', encoding="utf-8")
    consumed = core.with_name("holdout-consumption-v1.json")
    consumed.write_text(
        json.dumps(
            {
                "documents": {
                    "real_excerpt": {
                        "first_result": {"sha256": metadata["sha256"]},
                        "first_consumed_at": "2026-09-30T08:47:40+00:00",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    return path, metadata


def test_stale_download_false_does_not_make_used_report_unseen(tmp_path):
    seed_case(tmp_path)
    result = inventory(tmp_path)
    assert not result["errors"] and result["records"][0]["previously_consumed"]
    assert result["counts"]["unseen_holdout"] == 0


@pytest.mark.parametrize("damage", ["hash", "entity_url"])
def test_tampered_source_or_cross_entity_url_is_quarantined(tmp_path, damage):
    path, metadata = seed_case(tmp_path)
    if damage == "hash":
        path.write_bytes(path.read_bytes() + b"changed")
    else:
        metadata["source_url"] = metadata["source_url"].replace("/320193/", "/789019/")
        path.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf-8")
    result = inventory(tmp_path)
    assert result["integrity_status"] == "failed" and result["errors"]
    assert result["counts"]["unique_reports"] == 0
