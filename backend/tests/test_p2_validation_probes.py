"""P2 validation probes must fail closed on invalid exactness or incomplete inputs."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import (  # noqa: E402
    p2_a_share_validation_probe,
    p2_hk_validation_probe,
)


@pytest.mark.parametrize(
    ("precisions", "expected_exit", "expected_outcome"),
    [(["year"], 1, "no_data"), (["exact"], 0, "match"), (["year", "exact"], 0, "match")],
)
def test_hk_probe_requires_exact_period_precision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    precisions: list[str],
    expected_exit: int,
    expected_outcome: str,
) -> None:
    gold = ("investment_income", "2024-12-31", "2024-01-01", "duration", "10755")
    monkeypatch.setattr(p2_hk_validation_probe, "_GOLD", (gold,))
    facts = [
        {
            "metric": gold[0],
            "period": gold[1],
            "period_start": gold[2],
            "period_type": gold[3],
            "scope": "consolidated",
            "precision": precision,
            "currency": "HKD",
            "unit": "million",
            "scale": 1_000_000,
            "value": "10755",
        }
        for precision in precisions
    ]
    probe_path = tmp_path / "hk-priority.json"
    probe_path.write_text(
        json.dumps([{"sample": p2_hk_validation_probe.SAMPLE, "facts": facts}]),
        encoding="utf-8",
    )

    exit_code = p2_hk_validation_probe.main(probe_path)

    assert exit_code == expected_exit
    assert expected_outcome in capsys.readouterr().out


@pytest.mark.parametrize(
    ("sample", "facts", "expected_reason"),
    [
        ("999999-annual.pdf", [], "证券代码无法映射"),
        ("000001-annual.pdf", [], "没有可比较的已支持候选"),
    ],
)
def test_a_share_probe_records_incomplete_reports_and_returns_nonzero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    sample: str,
    facts: list[dict[str, object]],
    expected_reason: str,
) -> None:
    var_dir = tmp_path / "backend" / "var"
    var_dir.mkdir(parents=True)
    monkeypatch.setattr(p2_a_share_validation_probe, "ROOT", tmp_path)
    probe_path = tmp_path / "unsupported-priority.json"
    probe_path.write_text(json.dumps([{"sample": sample, "facts": facts}]), encoding="utf-8")

    exit_code = asyncio.run(p2_a_share_validation_probe.main(probe_path))

    output_path = var_dir / "unsupported-validation.json"
    results = json.loads(output_path.read_text(encoding="utf-8"))
    assert exit_code == 1
    assert results[0]["agreement"] == "incomplete"
    assert expected_reason in results[0]["reason"]


def test_a_share_probe_rejects_empty_probe_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    var_dir = tmp_path / "backend" / "var"
    var_dir.mkdir(parents=True)
    monkeypatch.setattr(p2_a_share_validation_probe, "ROOT", tmp_path)
    probe_path = tmp_path / "empty-priority.json"
    probe_path.write_text("[]", encoding="utf-8")

    exit_code = asyncio.run(p2_a_share_validation_probe.main(probe_path))

    assert exit_code == 1
    assert json.loads((var_dir / "empty-validation.json").read_text(encoding="utf-8")) == []


def test_a_share_probe_does_not_pass_candidates_without_reference_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    var_dir = tmp_path / "backend" / "var"
    var_dir.mkdir(parents=True)
    monkeypatch.setattr(p2_a_share_validation_probe, "ROOT", tmp_path)

    async def no_observations(_ticker: str):
        return [], {"资产负债表": 0, "利润表": 0, "现金流量表": 0}

    monkeypatch.setattr(p2_a_share_validation_probe, "load_observations", no_observations)
    probe_path = tmp_path / "no-reference-priority.json"
    probe_path.write_text(
        json.dumps(
            [
                {
                    "sample": "000001-annual.pdf",
                    "facts": [
                        {
                            "metric": "total_revenue",
                            "value": "100",
                            "table": 1,
                            "cell": [2, 1],
                            "period": "2024-12-31",
                            "period_start": "2024-01-01",
                            "scope": "consolidated",
                            "unit": "yuan",
                            "scale": 1,
                            "currency": "CNY",
                            "precision": "exact",
                            "extractor": "rule",
                        }
                    ],
                }
            ]
        ),
        encoding="utf-8",
    )

    exit_code = asyncio.run(p2_a_share_validation_probe.main(probe_path))

    results = json.loads((var_dir / "no-reference-validation.json").read_text(encoding="utf-8"))
    assert exit_code == 1
    assert results[0]["agreement"] == "no_data"
