"""预验收固定分母、失败零分与四路未标注不得校准。"""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_adopted_protocol import ROOT, load_adopted
from scripts.p3_gold_contract import load_gold
from scripts.p3_public_accuracy_preaccept import (
    accuracy_summary,
    negative_request,
    path_observations,
    validate_population,
)
from scripts.p3_public_negatives import PROPOSALS


def test_actual_public_gold_and_control_population_cannot_drop_or_duplicate_cases():
    directory = ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1"
    gold, _ = load_gold(
        directory / "gold.json", directory / "gold.access.json", operator="engineer"
    )
    proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
    validate_population(gold.cases, proposals)
    with pytest.raises(ValueError, match="positive_fixed_denominator"):
        validate_population(gold.cases[:-1], proposals)
    with pytest.raises(ValueError, match="negative_fixed_denominator"):
        validate_population(gold.cases, proposals[:-1])
    duplicated = copy.deepcopy(proposals)
    duplicated[1] = copy.deepcopy(duplicated[0])
    with pytest.raises(ValueError, match="duplicate_public_query_ids"):
        validate_population(gold.cases, duplicated)


def rows():
    output = []
    for split in ("train", "dev"):
        for market, language in (("SEC", "en"), ("A_SHARE", "zh")):
            for kind in ("structured", "narrative_single_hop", "table_single_hop"):
                metric = {
                    "complete": True,
                    "recall": 1,
                    "mrr": 1,
                    "ndcg": 1,
                    "annotation_or_coverage_failure": False,
                }
                output.append(
                    {
                        "gold_id": f"{split}-{market}-{kind}",
                        "positive": True,
                        "split": split,
                        "kind": kind,
                        "market": market,
                        "source_language": language,
                        "has_retrieval_groups": kind != "structured",
                        "expected_route": "facts",
                        "bundle": {"route": "facts"},
                        "status": "executed",
                        "ranking": {"L3_rerank10": metric, "L3_rerank5": metric},
                        "full_score": {"complete": True},
                        "path_observations": path_observations(None),
                    }
                )
    return output


def gates():
    return load_adopted(ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json")


def test_source_success_never_fabricates_quality_or_calibration_acceptance():
    result = accuracy_summary(rows(), gates())
    assert result["public_accuracy_measured_subset_passed"]
    assert not result["quality_acceptance_passed"]
    assert not result["calibration_frozen"]
    assert all(
        p["status"] == "insufficient_score_uncalibrated" and not p["fitted"]
        for p in result["calibration"].values()
    )


@pytest.mark.parametrize("fault", ["execution", "scoring", "missing_slice", "routing"])
def test_quality_failure_keeps_original_denominator(fault):
    sample = rows()
    row = next(r for r in sample if r["kind"] == "table_single_hop" and r["split"] == "dev")
    if fault == "execution":
        row["status"] = "execution_error"
        row.pop("ranking")
    elif fault == "scoring":
        row["scoring_error_type"] = "ValueError"
        row.pop("ranking")
    elif fault == "missing_slice":
        for r in sample:
            if r["split"] == "dev":
                r.update(market="SEC", source_language="en")
    else:
        for r in sample:
            if r["split"] == "dev" and r["kind"] == "structured":
                r["bundle"]["route"] = "text_retrieval"
    result = accuracy_summary(sample, gates())
    assert result["positive_cases"] == 12
    assert result["splits"]["dev"]["positive_cases"] == 6
    assert not result["public_accuracy_measured_subset_passed"]


def test_negative_cannot_request_an_unseen_document():
    doc = SimpleNamespace(document_id="private", split="holdout", exposure="unseen")
    env = SimpleNamespace(catalog=SimpleNamespace(documents=[doc]))
    with pytest.raises(ValueError, match="negative_public_document_scope_invalid"):
        negative_request(env, {"document_ids": ["private"], "split": "dev"})


def test_actual_path_scores_are_observations_only_and_failed_channels_are_excluded():
    outcome = SimpleNamespace(
        rerank=SimpleNamespace(chain=SimpleNamespace(reranked=[SimpleNamespace(rerank_score=0.7)])),
        rrf=SimpleNamespace(candidates=[SimpleNamespace(rrf_score=0.05)]),
        fanout=SimpleNamespace(
            runs=[
                SimpleNamespace(
                    channel="table_lexical", status="ok", candidates=[SimpleNamespace(score=0.3)]
                ),
                SimpleNamespace(
                    channel="narrative_vector", status="ok", candidates=[SimpleNamespace(score=0.2)]
                ),
                SimpleNamespace(
                    channel="narrative_lexical",
                    status="failed",
                    candidates=[SimpleNamespace(score=99)],
                ),
            ]
        ),
    )
    actual = path_observations(outcome)
    assert actual["lexical"]["scores"] == [0.3]
    assert actual["vector"]["scores"] == [0.2]
    assert all(v["sufficiency_label"] is None for v in actual.values())


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1 native console helper")
def test_native_console_helper_ignores_garbage_after_valid_character_count(tmp_path):
    body = (ROOT / "scripts/p3_engineering_console_command.ps1").read_text("utf-8-sig")
    source = body.split("$bridgeSource=@'", 1)[1].split("'@", 1)[0]
    script = tmp_path / "console-buffer-test.ps1"
    text = (
        "$code=@'"
        + source
        + "'@\nAdd-Type -TypeDefinition $code\n"
        + r"""
$valid='PS D:\fintrace-engineering> '
$buffer=New-Object System.Text.StringBuilder($valid + [char]9328)
$tail=[FintraceEngineeringConsole]::BoundedText($buffer,[uint32]$valid.Length)
if($tail -cne $valid){throw 'GarbageTailNotRemoved'}
$rejected=$false
try{[FintraceEngineeringConsole]::BoundedText($buffer,[uint32]($buffer.Length+1))}
catch{$rejected=$true}
if(-not $rejected){throw 'InvalidBufferBoundaryAccepted'}
Write-Output 'BoundedConsoleTailPassed'
"""
    )
    script.write_bytes(text.encode("utf-8-sig"))
    # 固定系统 PowerShell；命令仅由受跟踪 C# 源码和本测试字面量生成。
    # 临时文件保留供失败诊断；用命令参数执行，使 AllSigned 环境也能运行，
    # 不修改机器执行策略。Stop 保证编译或任何断言失败都会使子进程失败。
    result = subprocess.run(  # noqa: S603
        [
            "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "$ErrorActionPreference='Stop';\n" + text,
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert "BoundedConsoleTailPassed" in result.stdout
