"""正式延迟门的成功路径和拒绝路径；性能样本复用已封存的真实观测。"""

import copy
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts import p6_latency_evidence as latency
from scripts import p6_unified_acceptance as acceptance
from scripts.p6_acceptance_execution import exclusive

ARCHIVE = (
    Path(__file__).resolve().parents[2]
    / "docs/review/2026-10-22-p6-unified-groups-evidence/latency"
)


def seal(attempt, candidate, fingerprint):
    receipt = {
        **latency.validate(attempt, candidate, fingerprint),
        "candidate_sha256": fingerprint,
        "candidate_nonce": candidate["external_nonce"],
        "returncode": 0,
        "artifact_hashes": {name: acceptance.digest(attempt / name) for name in latency.FILES},
    }
    acceptance.write_json(attempt / "receipt.json", receipt)


def materialize(attempt, candidate, fingerprint):
    attempt.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ARCHIVE / "evidence", attempt / "evidence")
    for name in ("junit.xml", "pytest.log", "latency.json"):
        shutil.copyfile(ARCHIVE / name, attempt / name)
    # 这里只构造门契约夹具，不将历史样本移植为真实新候选的通过结果。
    binding = {
        "candidate_sha256": fingerprint,
        "candidate_nonce": candidate["external_nonce"],
        "run_id": "b" * 64,
        "pid": 123,
    }
    source = latency.read(attempt / "evidence/baseline.json")
    acceptance.write_json(attempt / "evidence/baseline.json", {**source, **binding})
    acceptance.write_json(
        attempt / "execution.json",
        {
            **binding,
            "kind": "isolated_latency",
            "expected": latency.EXPECTED,
            "exclusive": True,
            "returncode": 0,
            "started_ns": 1,
            "finished_ns": 2,
        },
    )


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    candidate = {
        "external_gates": ["isolated_latency"],
        "external_nonce": "a" * 64,
        "groups": {},
        "isolated_latency": {"expected": latency.EXPECTED, "config": latency.CONFIG},
    }
    fingerprint = "f" * 64
    attempt = tmp_path / "external/isolated_latency/attempt-000001"
    materialize(attempt, candidate, fingerprint)
    seal(attempt, candidate, fingerprint)
    monkeypatch.setattr(acceptance, "load_candidate", lambda _: (candidate, fingerprint))
    return tmp_path, attempt, candidate, fingerprint


def test_valid_raw_observations_are_independently_recomputed(frozen):
    directory, attempt, _, _ = frozen
    result = acceptance.status(directory)
    assert result["status"] == "passed"
    assert result["external_pending"] == []
    assert result["production_enabled"] is False
    report = result["external"]["isolated_latency"]
    assert report["tests"] == 1 and report["failures"] == report["errors"] == report["skipped"] == 0
    assert report["summary"] == latency.summary(latency.read(attempt / "evidence/baseline.json"))


@pytest.mark.parametrize("name", latency.FILES)
def test_modified_raw_file_is_rejected(frozen, name):
    directory, attempt, _, _ = frozen
    with (attempt / name).open("ab") as stream:
        stream.write(b" ")
    assert acceptance.status(directory)["status"] == "incomplete"


@pytest.mark.parametrize("key", ["candidate_sha256", "candidate_nonce", "summary", "returncode"])
def test_changed_receipt_is_rejected(frozen, key):
    directory, attempt, _, _ = frozen
    receipt = latency.read(attempt / "receipt.json")
    receipt[key] = "wrong"
    acceptance.write_json(attempt / "receipt.json", receipt)
    assert acceptance.status(directory)["external_pending"] == ["isolated_latency"]


@pytest.mark.parametrize(
    "file,key,value",
    [
        ("evidence/baseline.json", "candidate_sha256", "old"),
        ("evidence/baseline.json", "candidate_nonce", "old"),
        ("evidence/baseline.json", "run_id", "old"),
        ("evidence/baseline.json", "pid", 124),
        ("evidence/baseline.json", "warmup_excluded", 1),
        ("evidence/baseline.json", "warmup_excluded", False),
        ("evidence/baseline.json", "concurrency", 2),
        ("evidence/baseline.json", "pool_size", 9),
        ("evidence/baseline.json", "environment", ["postgres", "postgres", "PostgreSQL 16", "100"]),
        (
            "evidence/baseline.json",
            "environment",
            ["p6_application_a", "other", "PostgreSQL 16", "100"],
        ),
        ("evidence/baseline.json", "audit_direct_write", True),
        ("evidence/baseline.json", "business_sends", 1),
        ("evidence/baseline.json", "transport", "mock"),
        ("execution.json", "kind", "governance"),
        ("execution.json", "expected", []),
        ("execution.json", "exclusive", False),
        ("execution.json", "returncode", 1),
        ("execution.json", "returncode", False),
        ("execution.json", "finished_ns", 0),
        ("execution.json", "candidate_sha256", "old"),
        ("execution.json", "candidate_nonce", "old"),
        ("latency.json", "rows", []),
    ],
)
def test_semantic_changes_fail_even_after_rehash(frozen, file, key, value):
    directory, attempt, _, _ = frozen
    body = latency.read(attempt / file)
    body[key] = value
    acceptance.write_json(attempt / file, body)
    rehash(attempt)
    assert acceptance.status(directory)["status"] == "incomplete"


def rehash(attempt):
    receipt = latency.read(attempt / "receipt.json")
    receipt["artifact_hashes"] = {name: acceptance.digest(attempt / name) for name in latency.FILES}
    acceptance.write_json(attempt / "receipt.json", receipt)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "zero", "negative", "bool", "float"])
def test_invalid_samples_fail_even_after_rehash(frozen, mutation):
    directory, attempt, _, _ = frozen
    body = latency.read(attempt / "evidence/baseline.json")
    if mutation == "missing":
        body["samples"].pop()
    elif mutation == "duplicate":
        body["samples"][1]["sample"] = 1
    else:
        body["samples"][0]["create_ns"] = {"zero": 0, "negative": -1, "bool": True, "float": 0.5}[
            mutation
        ]
    acceptance.write_json(attempt / "evidence/baseline.json", body)
    rehash(attempt)
    assert acceptance.status(directory)["status"] == "incomplete"


@pytest.mark.parametrize(
    "mutation", ["wrong_case", "skip", "failure", "error", "missing", "malformed"]
)
def test_junit_failures_cannot_be_hidden_by_receipt(frozen, mutation):
    directory, attempt, _, _ = frozen
    path = attempt / "junit.xml"
    body = path.read_text(encoding="utf-8")
    if mutation == "wrong_case":
        body = body.replace("test_fifty_uncontended_create_approve_read_baseline", "test_wrong")
    elif mutation in ("skip", "failure", "error"):
        tag = "skipped" if mutation == "skip" else mutation
        body = body.replace(" /></testsuite>", f"><{tag}/></testcase></testsuite>")
        # 已封存 JUnit 是自闭合 testcase；固定替换失败应让测试显式报错。
        if f"<{tag}/>" not in body:
            body = path.read_text(encoding="utf-8").replace("/>", f"><{tag}/></testcase>", 1)
        assert f"<{tag}/>" in body
    elif mutation == "missing":
        body = "<testsuites/>"
    else:
        body = "<broken"
    path.write_text(body, encoding="utf-8")
    rehash(attempt)
    assert acceptance.status(directory)["status"] == "incomplete"


@pytest.mark.parametrize("partial", ["none", "invalid_json", "false_passed"])
def test_latest_incomplete_attempt_never_inherits_previous_success(frozen, partial):
    directory, attempt, _, _ = frozen
    latest = attempt.parent / "attempt-000002"
    latest.mkdir()
    if partial == "invalid_json":
        (latest / "receipt.json").write_text("{", encoding="utf-8")
    elif partial == "false_passed":
        acceptance.write_json(latest / "receipt.json", {"passed": True})
    assert acceptance.status(directory)["status"] == "incomplete"


def test_candidate_cannot_select_another_latency_case(frozen):
    directory, _, candidate, _ = frozen
    candidate["isolated_latency"] = copy.deepcopy(candidate["isolated_latency"])
    candidate["isolated_latency"]["expected"] = []
    assert acceptance.status(directory)["status"] == "incomplete"


@pytest.mark.parametrize("outcome", ["success", "failure", "interrupt"])
def test_runner_creates_bound_immutable_attempt_and_preserves_failures(
    frozen, monkeypatch, outcome
):
    directory, first, candidate, fingerprint = frozen

    def run(command, **kwargs):
        assert latency.NODE in command and "scripts.p6_unified_acceptance" in command
        env = kwargs["env"]
        assert env["P6_CANDIDATE_NONCE"] == candidate["external_nonce"]
        assert env["P6_UNIFIED_KIND"] == "isolated_latency"
        attempt = Path(env["P6_UNIFIED_EXECUTION"]).parent
        assert attempt != first and not (attempt / "receipt.json").exists()
        if outcome == "interrupt":
            raise KeyboardInterrupt
        if outcome == "failure":
            return SimpleNamespace(returncode=1)
        # pytest.log 已由父控制器打开；补齐其余子进程产物。
        materialize(attempt, candidate, fingerprint)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(acceptance.subprocess, "run", run)
    original = (first / "receipt.json").read_bytes()
    if outcome == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            acceptance.run_latency(directory)
    else:
        assert acceptance.run_latency(directory)["passed"] is (outcome == "success")
    assert (first / "receipt.json").read_bytes() == original
    assert (acceptance.status(directory)["status"] == "passed") is (outcome == "success")


def test_os_lock_excludes_another_process_and_is_released_after_crash(tmp_path):
    path = tmp_path / "acceptance.lock"
    program = (
        "import sys; from pathlib import Path; "
        "from scripts.p6_acceptance_execution import exclusive; "
        "lock=exclusive(Path(sys.argv[1])); lock.__enter__(); "
        "print('locked',flush=True); sys.stdin.read()"
    )
    child = subprocess.Popen(  # noqa: S603 - 固定解释器/程序，仅传入 tmp_path 自有锁文件
        [sys.executable, "-c", program, str(path)],
        env=acceptance.child_environment(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout.readline().strip() == "locked"
        with pytest.raises(ValueError, match="已有验收进程"), exclusive(path):
            pytest.fail("并发锁没有触发")
    finally:
        child.kill()
        child.communicate(timeout=10)
    with exclusive(path):
        assert path.is_file()


def test_real_pytest_child_records_identity_exit_and_releases_lock(tmp_path):
    # 正式 unit 组自身也持有仓库锁；嵌套探针仅将锁文件换到独立测试目录。
    lock_path = tmp_path / "probe.lock"
    (tmp_path / "conftest.py").write_text(
        "from pathlib import Path\n"
        "import scripts.p6_acceptance_execution as execution\n"
        "original = execution.exclusive\n"
        f"execution.exclusive = lambda: original(Path({str(lock_path)!r}))\n",
        encoding="utf-8",
    )
    probe = tmp_path / "test_probe.py"
    probe.write_text("def test_probe():\n    assert True\n", encoding="utf-8")
    env = acceptance.child_environment()
    env.update({"P6_CANDIDATE_SHA256": "f" * 64, "P6_CANDIDATE_NONCE": "a" * 64})
    acceptance.prepare_execution(env, tmp_path, "unit-probe")
    result = subprocess.run(  # noqa: S603 - 固定 pytest 探针，仅执行本测试新建的文件
        [
            sys.executable,
            "-m",
            "pytest",
            "-o",
            "addopts=",
            "-q",
            "-p",
            "scripts.p6_unified_acceptance",
            str(probe),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    record = latency.read(tmp_path / "execution.json")
    assert record["run_id"] == env["P6_UNIFIED_RUN_ID"]
    assert record["returncode"] == 0 and record["exclusive"] is True
    assert record["pid"] != os.getpid()
    assert [r["name"] for r in record["expected"]] == ["test_probe"]
    with exclusive(lock_path):
        assert record["finished_ns"] > record["started_ns"]
