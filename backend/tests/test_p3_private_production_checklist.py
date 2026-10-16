"""私有生产 checklist 的编排契约测试：全 mock，不连库、不调真实脚本。

钉住的契约：六步参数与手工运行逐字一致、任一步失败即停、输出目录永不覆盖、
stdout 不含数据库凭证、常量与 p3_private_ingest 对拍防漂移。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts import p3_private_ingest  # noqa: E402
from scripts import p3_private_production_checklist as checklist  # noqa: E402

REVISION = "20261012_0200_p3_head"
PASSWORD = "s3cr3t-owner-pw"
DSN = f"postgresql://fintrace_holdout_owner:{PASSWORD}@127.0.0.1:15433/fintrace_p3_holdout"


class FakeResult:
    def __init__(self, rows: list[tuple[Any, ...]]):
        self._rows = rows

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._rows[0] if self._rows else None

    def __iter__(self):
        return iter(self._rows)


class FakeConn:
    """按查询内容回放的只读连接：revision 查询与逐表 count；state 随步骤推进。"""

    def __init__(self, revision: str = REVISION, state: dict[str, int] | None = None):
        self._revision = revision
        self._state = state if state is not None else {}

    def execute(self, query: str, *_args: Any) -> FakeResult:
        if "alembic_version" in query:
            return FakeResult([(self._revision,)])
        if "count(*)" in query:
            table = query.rsplit(".", 1)[-1].strip()
            return FakeResult([(self._state.get(table, 0),)])
        return FakeResult([])

    def close(self) -> None:  # pragma: no cover - 仅满足协议
        pass


def make_plan(tmp_path: Path) -> checklist.Plan:
    """最小可跑计划：workspace.json + inventory.json + incoming 6 份同名文件。"""
    private_root = tmp_path / "private"
    incoming = private_root / "incoming"
    incoming.mkdir(parents=True)
    inventory = {
        "files": [{"source_sha256": f"{i:064x}", "filename": f"doc-{i}.pdf"} for i in range(6)]
    }
    inventory_path = tmp_path / "inventory.json"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
    for entry in inventory["files"]:
        (incoming / entry["filename"]).write_bytes(b"not-read-bytes")
    workspace = private_root / "workspace.json"
    workspace.write_text(
        json.dumps({"documents": [{"document_id": f"d{i}", "split": "holdout"} for i in range(6)]}),
        encoding="utf-8",
    )
    output_root = tmp_path / "production-v1"
    plan = checklist.Plan(
        private_root=private_root,
        incoming=incoming,
        inventory=inventory_path,
        workspace_json=workspace,
        output_root=output_root,
        revision=REVISION,
        steps=(),
    )
    assert plan.revision == REVISION
    return plan


#: 脚本名 → checklist.Step.name（negatives/declare 无位置子命令，按脚本映射）。
STEP_NAMES = {
    "p3_private_ingest.py": None,
    "p3_private_negatives.py": "negatives",
    "p3_private_declare_receipts.py": "declare",
}


def fake_run_factory(
    fail_step: str | None = None,
    records: list[dict[str, Any]] | None = None,
    state: dict[str, int] | None = None,
):
    """按 脚本+子命令 分派的假 subprocess.run；写步骤推进共享 state 并落模拟收据。"""
    if state is None:
        state = {}

    def fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        script = Path(cmd[1]).name
        if "--help" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="usage: ...", stderr="")
        positional = {"inventory", "ingest", "embed", "snapshot"}
        sub = cmd[2] if cmd[2] in positional else STEP_NAMES[script]
        step_dir = Path(cmd[cmd.index("--output") + 1])
        step_dir.mkdir(parents=True, exist_ok=True)
        if records is not None:
            records.append({"script": script, "sub": sub, "argv": cmd[2:]})
        if fail_step is not None and sub == fail_step:
            return subprocess.CompletedProcess(
                cmd,
                1,
                stdout=json.dumps({"error_code": "private_production_target_not_empty"}),
                stderr="traceback hidden",
            )
        if sub == "ingest":
            state.update({"documents": 6, "pages": 120, "chunks": 3000, "facts": 900})
        if sub == "embed":
            state["chunk_embeddings"] = 3000
        if script == "p3_private_negatives.py":
            (step_dir / "predicate-receipts.json").write_text("[]", encoding="utf-8")
            (step_dir / "validation.json").write_text(
                json.dumps(
                    {
                        "status": "private_negative_premises_checked",
                        "verified": 18,
                        "needs_owner_confirmation": ["c-03", "c-11", "c-19"],
                        "failed": [],
                    }
                ),
                encoding="utf-8",
            )
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({"status": "private_negatives_validated"}),
                stderr="",
            )
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"status": "ok"}), stderr="")

    return fake_run


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """标准接线：DSN、假连接（带步骤 state）、假容器、假子进程；返回 (plan, records)。"""
    plan = make_plan(tmp_path)
    records: list[dict[str, Any]] = []
    state: dict[str, int] = {}
    monkeypatch.setenv("FINTRACE_DATABASE_URL", DSN)
    monkeypatch.setattr(checklist, "connect_readonly", lambda: FakeConn(state=state))
    monkeypatch.setattr(checklist, "check_container", lambda: None)
    monkeypatch.setattr(checklist.subprocess, "run", fake_run_factory(records=records, state=state))
    return plan, records


# --- 常量对拍：防两个文件各自漂移 ---


def test_target_database_matches_ingest_script() -> None:
    assert checklist.TARGET_DATABASE == p3_private_ingest.TARGET_DATABASE


def test_business_tables_match_ingest_script() -> None:
    # ingest 的 TABLES 只多出迁移预置的 metric_dict（空库判据除外项）。
    assert (
        tuple(t for t in p3_private_ingest.TABLES if t != "metric_dict")
        == checklist.BUSINESS_TABLES
    )


def test_error_codes_are_all_registered() -> None:
    for code in checklist.ERROR_CODES:
        assert checklist.ChecklistError(code).code == code
    with pytest.raises(ValueError, match="invalid_checklist_error_code"):
        checklist.ChecklistError("checklist_not_a_real_code")


# --- 六步参数 golden：与手工运行逐字一致 ---


def test_build_steps_matches_manual_invocation(tmp_path: Path) -> None:
    plan = make_plan(tmp_path)
    steps = checklist.build_steps(plan)
    assert [s.name for s in steps] == [
        "inventory",
        "ingest",
        "embed",
        "snapshot",
        "negatives",
        "declare",
    ]
    assert [s.script for s in steps] == [
        "p3_private_ingest.py",
        "p3_private_ingest.py",
        "p3_private_ingest.py",
        "p3_private_ingest.py",
        "p3_private_negatives.py",
        "p3_private_declare_receipts.py",
    ]
    ingest = steps[1]
    assert ingest.args[0] == "ingest"
    assert ingest.args[ingest.args.index("--revision") + 1] == plan.revision
    assert ingest.args[ingest.args.index("--documents") + 1] == str(plan.workspace_json)
    # negatives 的 --workspace 是目录（脚本内部拼 workspace.json）；
    # declare 的 --receipts 指向第 5 步的 predicate-receipts.json 收据文件。
    negatives = steps[4]
    assert negatives.args[negatives.args.index("--workspace") + 1] == str(plan.private_root)
    declare = steps[5]
    receipts = declare.args[declare.args.index("--receipts") + 1]
    assert receipts == str(plan.output_root / "step5-negatives" / "predicate-receipts.json")
    # 每步输出目录互不重叠，且都以本次生产根为基。
    outputs = [s.args[s.args.index("--output") + 1] for s in steps]
    assert len(set(outputs)) == len(outputs)
    assert all(o.startswith(str(plan.output_root)) for o in outputs)


# --- 预检：失败码与只读判据 ---


def test_connect_readonly_rejects_wrong_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "FINTRACE_DATABASE_URL",
        "postgresql://fintrace_holdout_owner:pw@127.0.0.1:15432/fintrace_eval",
    )
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.connect_readonly()
    assert err.value.code == "checklist_database_target_mismatch"


def test_connect_readonly_requires_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FINTRACE_DATABASE_URL", raising=False)
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.connect_readonly()
    assert err.value.code == "checklist_database_url_missing"


def test_check_incoming_rejects_name_mismatch(tmp_path: Path) -> None:
    plan = make_plan(tmp_path)
    (plan.incoming / "unexpected.txt").write_bytes(b"x")
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.check_incoming(plan.inventory, plan.incoming)
    assert err.value.code == "checklist_incoming_inventory_mismatch"


def test_check_incoming_accepts_matching_names(tmp_path: Path) -> None:
    plan = make_plan(tmp_path)
    assert checklist.check_incoming(plan.inventory, plan.incoming) == {"inventory_files": 6}


def test_check_workspace_rejects_broken_json(tmp_path: Path) -> None:
    plan = make_plan(tmp_path)
    plan.workspace_json.write_text("{not json", encoding="utf-8")
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.check_workspace(plan.workspace_json)
    assert err.value.code == "checklist_workspace_invalid"


def test_check_workspace_rejects_empty_documents(tmp_path: Path) -> None:
    plan = make_plan(tmp_path)
    plan.workspace_json.write_text(json.dumps({"documents": []}), encoding="utf-8")
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.check_workspace(plan.workspace_json)
    assert err.value.code == "checklist_workspace_invalid"


def test_check_embedding_reads_locked_config() -> None:
    # 读真实仓库锁定的 backend/config.yaml：embedding.base_url 必须已配置。
    assert checklist.check_embedding() == {"embedding_base_url_configured": True}


def test_check_embedding_rejects_missing_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(checklist, "ROOT", tmp_path)
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.check_embedding()
    assert err.value.code == "checklist_embedding_not_configured"


# --- 编排：成功路径、失败即停、禁覆盖 ---


def run_main(plan: checklist.Plan) -> int:
    """按计划跑 checklist 主入口（显式传 --inventory，避免回退到仓库真实清单）。"""
    return checklist.main(
        [
            "--private-root",
            str(plan.private_root),
            "--output-root",
            str(plan.output_root),
            "--inventory",
            str(plan.inventory),
            "--yes",
        ]
    )


def test_full_run_executes_six_steps_in_order(
    monkeypatch: pytest.MonkeyPatch, wired: tuple[checklist.Plan, list[dict[str, Any]]]
) -> None:
    plan, records = wired
    exit_code = run_main(plan)
    assert exit_code == 0
    assert [r["sub"] for r in records] == [
        "inventory",
        "ingest",
        "embed",
        "snapshot",
        "negatives",
        "declare",
    ]
    validation = json.loads((plan.output_root / "step5-negatives" / "validation.json").read_text())
    assert validation["verified"] == 18
    assert len(validation["needs_owner_confirmation"]) == 3


def test_failure_stops_pipeline_and_keeps_receipts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan = make_plan(tmp_path)
    records: list[dict[str, Any]] = []
    monkeypatch.setenv("FINTRACE_DATABASE_URL", DSN)
    monkeypatch.setattr(checklist, "connect_readonly", lambda: FakeConn(state={}))
    monkeypatch.setattr(checklist, "check_container", lambda: None)
    monkeypatch.setattr(
        checklist.subprocess, "run", fake_run_factory(fail_step="ingest", records=records, state={})
    )
    exit_code = run_main(plan)
    assert exit_code == 1
    # ingest 失败后，embed/snapshot/negatives/declare 一步都不许跑。
    assert [r["sub"] for r in records] == ["inventory", "ingest"]
    out = capsys.readouterr().out
    assert "checklist_step_failed" in out
    assert "private_production_target_not_empty" in out
    # 失败步的完整子进程输出已落盘，可追溯。
    assert (plan.output_root / "step2-ingest" / "checklist.stdout.json").is_file()


def test_stdout_never_leaks_dsn_password(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = make_plan(tmp_path)
    monkeypatch.setenv("FINTRACE_DATABASE_URL", DSN)
    monkeypatch.setattr(checklist, "connect_readonly", lambda: FakeConn(state={}))
    monkeypatch.setattr(checklist, "check_container", lambda: None)
    monkeypatch.setattr(checklist.subprocess, "run", fake_run_factory(fail_step="ingest", state={}))
    run_main(plan)
    assert PASSWORD not in capsys.readouterr().out


def test_output_root_never_overwritten(
    monkeypatch: pytest.MonkeyPatch, wired: tuple[checklist.Plan, list[dict[str, Any]]]
) -> None:
    plan, _records = wired
    plan.output_root.mkdir(parents=True)
    exit_code = checklist.main(
        ["--private-root", str(plan.private_root), "--output-root", str(plan.output_root), "--yes"]
    )
    assert exit_code == 1


def test_run_step_rejects_existing_step_dir(tmp_path: Path) -> None:
    step_dir = tmp_path / "step1-inventory"
    step_dir.mkdir()
    step = checklist.Step(
        "inventory", "p3_private_ingest.py", ("inventory", "--output", str(step_dir))
    )
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.run_step(step)
    assert err.value.code == "checklist_output_exists_never_overwrite"


def test_step_gate_blocks_ingest_on_nonempty_tables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checklist, "db_counts", lambda: {"documents": 3})
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.step_gate("ingest")
    assert err.value.code == "checklist_step_gate_failed"


def test_step_gate_blocks_embed_before_ingest(monkeypatch: pytest.MonkeyPatch) -> None:
    # ingest 尚未执行：documents 为 0，embed 必须被门挡住。
    monkeypatch.setattr(
        checklist, "db_counts", lambda: {"documents": 0, "chunk_embeddings": 0, "chunks": 0}
    )
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.step_gate("embed")
    assert err.value.code == "checklist_step_gate_failed"


def test_confirm_aborts_on_no(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checklist.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _prompt: "n")
    step = checklist.Step("ingest", "p3_private_ingest.py", ("ingest",))
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.confirm(step, assume_yes=False)
    assert err.value.code == "checklist_step_gate_failed"


def test_confirm_auto_continues_when_not_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checklist.sys.stdin, "isatty", lambda: False)
    step = checklist.Step("ingest", "p3_private_ingest.py", ("ingest",))
    checklist.confirm(step, assume_yes=False)  # 不挂起、不抛错


def test_summarize_negatives_flags_owner_confirmation(tmp_path: Path) -> None:
    step5 = tmp_path / "step5-negatives"
    step5.mkdir()
    (step5 / "validation.json").write_text(
        json.dumps(
            {
                "status": "private_negative_premises_checked",
                "verified": 18,
                "needs_owner_confirmation": ["c-03", "c-11", "c-19"],
                "failed": [],
            }
        ),
        encoding="utf-8",
    )
    text = checklist.summarize_negatives(step5)
    assert "verified 18" in text and "needs_owner_confirmation 3" in text
    assert "需你本人逐条确认" in text


# --- prepare：VM 侧就绪探测 ---


def test_check_dotenv_key_reads_prefixed_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("FINTRACE_EMBEDDING_API_KEY", raising=False)
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()
    (backend_dir / ".env").write_text("FINTRACE_LLM_API_KEY=x\nFINTRACE_EMBEDDING_API_KEY=y\n")
    monkeypatch.setattr(checklist, "ROOT", tmp_path)
    assert checklist.check_dotenv_key() == {"key_source": "dotenv"}


def test_check_dotenv_key_rejects_unprefixed_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("FINTRACE_EMBEDDING_API_KEY", raising=False)
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()
    (backend_dir / ".env").write_text("EMBEDDING_API_KEY=y\n")
    monkeypatch.setattr(checklist, "ROOT", tmp_path)
    with pytest.raises(checklist.ChecklistError) as err:
        checklist.check_dotenv_key()
    assert err.value.code == "checklist_embedding_not_configured"


def prepare_main(plan: checklist.Plan, output_root: Path | None, extra: list[str] | None = None):
    argv = [
        "prepare",
        "--private-root",
        str(plan.private_root),
        "--inventory",
        str(plan.inventory),
        *(extra or []),
    ]
    if output_root is not None:
        argv += ["--output-root", str(output_root)]
    return checklist.main(argv)


@pytest.fixture
def prepare_wired(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """prepare 接线：除库/子进程外全部依赖mock；返回 (plan, records)。"""
    plan = make_plan(tmp_path)
    records: list[dict[str, Any]] = []
    monkeypatch.setenv("FINTRACE_DATABASE_URL", DSN)
    monkeypatch.setattr(checklist, "connect_readonly", lambda: FakeConn(state={}))
    monkeypatch.setattr(checklist, "check_container", lambda: None)
    monkeypatch.setattr(checklist, "check_deps_import", lambda: {"interpreter": "python3"})
    monkeypatch.setattr(checklist, "check_dotenv_key", lambda: {"key_source": "dotenv"})
    monkeypatch.setattr(checklist.subprocess, "run", fake_run_factory(records=records, state={}))
    return plan, records


def test_prepare_ready_when_all_checks_pass(
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]], tmp_path: Path
) -> None:
    plan, _records = prepare_wired
    output_root = tmp_path / "production-v1"
    exit_code = prepare_main(plan, output_root)
    assert exit_code == 0
    # prepare 不写任何生产目录：输出根在 prepare 之后仍然不存在。
    assert not output_root.exists()


def test_prepare_blocked_collects_all_failures(
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan, _records = prepare_wired
    (plan.incoming / "unexpected.txt").write_bytes(b"x")  # incoming 与清单不符
    plan.workspace_json.write_text("{broken", encoding="utf-8")  # workspace 不可解析
    exit_code = prepare_main(plan, None)
    assert exit_code == 1
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    blocked = {c["name"] for c in payload["checks"] if c["state"] == "blocked"}
    # 两类互不依赖的断点被一次性收齐，不是遇到第一个就退出。
    assert {"incoming_inventory", "workspace"} <= blocked
    assert payload["blocked_count"] == len(blocked)


def test_prepare_blocked_reports_hints(
    monkeypatch: pytest.MonkeyPatch,
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan, _records = prepare_wired
    (plan.incoming / "unexpected.txt").write_bytes(b"x")
    exit_code = prepare_main(plan, None)
    assert exit_code == 1
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["status"] == "prepare_blocked"
    blocked = {c["name"]: c for c in payload["checks"] if c["state"] == "blocked"}
    assert "incoming_inventory" in blocked
    assert "checklist_incoming_inventory_mismatch" in blocked["incoming_inventory"]["error_code"]
    assert blocked["incoming_inventory"]["hint"]


def test_prepare_reports_nonempty_tables(
    monkeypatch: pytest.MonkeyPatch,
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan, _records = prepare_wired
    monkeypatch.setattr(checklist, "connect_readonly", lambda: FakeConn(state={"documents": 3}))
    exit_code = prepare_main(plan, None)
    assert exit_code == 1
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    tables = next(c for c in payload["checks"] if c["name"] == "tables_empty")
    assert tables["state"] == "blocked"


def test_prepare_writes_report_file(
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]], tmp_path: Path
) -> None:
    plan, _records = prepare_wired
    report_path = tmp_path / "prepare-report.json"
    prepare_main(plan, None, extra=["--report", str(report_path)])
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert payload["status"] == "prepare_ready"
    assert payload["blocked_count"] == 0


def test_prepare_does_not_need_output_root(
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]],
) -> None:
    plan, _records = prepare_wired
    assert prepare_main(plan, None) == 0


def test_run_requires_output_root(
    prepare_wired: tuple[checklist.Plan, list[dict[str, Any]]],
) -> None:
    plan, _records = prepare_wired
    exit_code = checklist.main(
        [
            "run",
            "--private-root",
            str(plan.private_root),
            "--inventory",
            str(plan.inventory),
            "--yes",
        ]
    )
    assert exit_code == 1
