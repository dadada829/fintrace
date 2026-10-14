"""评分实验保持原过滤、独立压缩分值输入；轮转顺序与失败分母。"""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_score_probe as probe


async def test_unique_scoring_query_cannot_replace_the_original_candidate_filter():
    original = "'profit' & '2025' | 'profit'"
    calls = []

    async def execute(stmt, params):
        calls.append((str(stmt), params))
        return SimpleNamespace(scalar_one=lambda: original)

    item = {"query": "profit 2025", "docs": [str(UUID(int=1))], "space": "table"}
    stmt, params, info = await probe.score_statement(SimpleNamespace(execute=execute), item)
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert params == {"prepared_tsquery": original, "score_tsquery": "'2025' | 'profit'"}
    assert info.reduced
    assert "chunks.content_tsv @@ CAST(%(prepared_tsquery)s AS tsquery)" in sql
    assert "ts_rank(chunks.content_tsv, CAST(%(score_tsquery)s AS tsquery))" in sql
    assert "chunks.doc_id IN" in sql and "chunks.chunk_type IN" in sql
    assert "ORDER BY score DESC, chunks.chunk_id ASC" in sql
    assert stmt.compile().params["param_1"] == 30
    assert len(calls) == 1 and calls[0][1] == {"query": "profit 2025"}


def test_arm_rotation_balances_all_three_positions_for_three_rounds():
    assert probe.arm_order(0, 1) == probe.ARMS
    for index in range(8):
        for position in range(3):
            assert {probe.arm_order(index, round_no)[position] for round_no in range(1, 4)} == set(
                probe.ARMS
            )


def test_failed_request_stays_in_quantile_and_denominator():
    rows = [
        {
            "round": 1,
            "phase": "mixed",
            "arm": "baseline",
            "space": "table",
            "elapsed_ms": value,
            "status": status,
        }
        for value, status in ((1, "ok"), (2, "ok"), (100, "failed"))
    ]
    result = probe.summary_rows(rows)[0]
    assert result["requests"] == 3 and result["failed"] == 1
    assert result["p95_ms"] == 100


async def test_legacy_baseline_executes_original_sql_after_production_changes():
    calls = []

    async def execute(stmt, params=None):
        calls.append((str(stmt), params))
        if "current_setting" in str(stmt):
            return SimpleNamespace(scalar_one=lambda: "auto")
        return SimpleNamespace(all=lambda: [])

    item = {"query": "profit 2025", "docs": [str(UUID(int=1))], "space": "table"}
    await probe.measured_rows(probe.TimedSession(SimpleNamespace(execute=execute)), item, "legacy")
    assert len(calls) == 3 and calls[1][1] == {"query": "profit 2025"}
    assert " || " in calls[1][0] and "replace(plainto_tsquery" in calls[1][0]
    assert "prepared_tsquery" not in calls[1][0]
    assert calls[-1][1] == {"previous_mode": "auto"}


def test_two_arm_order_switches_first_position_between_rounds():
    assert probe.arm_order(0, 1, probe.PRODUCTION_ARMS) == ("legacy", "production")
    assert probe.arm_order(0, 2, probe.PRODUCTION_ARMS) == ("production", "legacy")
    for round_no in range(1, 4):
        assert {probe.arm_order(i, round_no, probe.PRODUCTION_ARMS)[0] for i in range(2)} == set(
            probe.PRODUCTION_ARMS
        )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell 5.1 启动路由")
@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        ("cost", "p3_lexical_cost_probe.py"),
        ("score_unique", "p3_lexical_score_probe.py"),
        ("score_production", "p3_lexical_score_probe.py"),
        ("scope", "p3_lexical_score_probe.py"),
        ("filter", "p3_lexical_score_probe.py"),
        ("fullchain", "p3_public_fullchain_perf.py"),
        ("session", "p3_lexical_session_probe.py"),
        ("transaction", "p3_lexical_session_probe.py"),
        ("restore", "p3_lexical_session_probe.py"),
        ("native_once", "p3_lexical_session_probe.py"),
        ("native_scope", "p3_lexical_session_probe.py"),
        ("server", "p3_lexical_session_probe.py"),
        ("table_filter", "p3_lexical_session_probe.py"),
    ],
)
def test_windows_powershell_launcher_routes_each_stage_to_the_correct_probe(stage, expected):
    launcher = (
        Path(__file__).resolve().parents[2] / "scripts/p3_run_lexical_cost_probe.ps1"
    ).read_text(encoding="utf-8-sig")
    selector = launcher.split("$probeScript =", 1)[1].split("$arguments =", 1)[0]
    command = f"$Stage='{stage}'\n$probeScript =" + selector + "\nWrite-Output $probeScript\n"
    result = subprocess.run(  # noqa: S603 仅执行本仓库路由片段与参数表中的固定阶段
        [
            str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "-",
        ],
        input=command,
        capture_output=True,
        text=True,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    assert result.stdout.strip() == "scripts/" + expected


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell 5.1 参数路由")
@pytest.mark.parametrize(
    "stage",
    [
        "filter",
        "fullchain",
        "session",
        "transaction",
        "restore",
        "native_once",
        "native_scope",
        "server",
    ],
)
def test_launcher_arguments_match_actual_cli(stage):
    import json

    launcher = (
        Path(__file__).resolve().parents[2] / "scripts/p3_run_lexical_cost_probe.ps1"
    ).read_text(encoding="utf-8-sig")
    fragment = (
        "$probeScript ="
        + launcher.split("$probeScript =", 1)[1].split("Write-Output ('开始工程身份测量", 1)[0]
    )
    command = (
        f"$Stage='{stage}'\n$OutputDirectory='D:/output with space'\n$OriginalProvider='http'\n"
        + fragment
        + "\nConvertTo-Json -InputObject $arguments -Compress\n"
    )
    result = subprocess.run(  # noqa: S603 固定仓库参数构造片段，不启动实测
        [
            str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "-",
        ],
        input=command,
        capture_output=True,
        text=True,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    args = json.loads(result.stdout)
    assert args[:2] == [
        "-u",
        "scripts/p3_public_fullchain_perf.py"
        if stage == "fullchain"
        else "scripts/p3_lexical_session_probe.py"
        if stage
        in {
            "session",
            "transaction",
            "restore",
            "native_once",
            "native_scope",
            "server",
            "table_filter",
        }
        else "scripts/p3_lexical_score_probe.py",
    ]
    assert args[args.index("--output") + 1] == '"D:/output with space"'
    if stage == "fullchain":
        assert "--stage" not in args and "--historical-queries" not in args
        assert args[-2:] == ["--original-provider", "http"]
    else:
        assert args[-2:] == ["--stage", stage]
