"""冻结安装必须拒绝过期/缺失锁；独立环境选择不能回退到本机旧 venv。"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/dev.py"
SPEC = importlib.util.spec_from_file_location("dependency_dev_under_test", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
dev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dev)


def test_environment_override_is_anchored_to_backend(monkeypatch, tmp_path):
    monkeypatch.setattr(dev, "BACKEND", tmp_path)
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", "var/clean")
    expected = tmp_path / "var/clean"
    suffix = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    assert dev.venv_python() == expected / suffix


def test_selected_environment_never_falls_back_to_existing_default(monkeypatch, tmp_path):
    suffix = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    default = tmp_path / ".venv" / suffix
    default.parent.mkdir(parents=True)
    default.touch()
    selected = tmp_path / "separate"
    monkeypatch.setattr(dev, "BACKEND", tmp_path)
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", str(selected))
    assert dev.venv_python() == selected / suffix
    assert dev.venv_python() != default


def test_install_stops_before_sync_on_lock_failure(monkeypatch):
    calls = []

    def failed_uv(*args):
        calls.append(args)
        return 17

    monkeypatch.setattr(dev, "run_uv", failed_uv)
    assert dev.install() == 17
    assert calls == [("lock", "--check", "--offline")]


def test_install_uses_frozen_dev_and_ocr_sync_after_lock_check(monkeypatch):
    calls = []

    def successful_uv(*args):
        calls.append(args)
        return 0

    monkeypatch.setattr(dev, "run_uv", successful_uv)
    assert dev.install() == 0
    assert calls == [
        ("lock", "--check", "--offline"),
        ("sync", "--frozen", "--extra", "dev", "--extra", "ocr"),
    ]


def test_quality_gate_stops_before_tests_on_lock_failure(monkeypatch):
    calls = []
    tasks = dict(dev.TASKS)

    def failed_lock():
        calls.append("lock")
        return 19

    def unexpected_lint():
        pytest.fail("依赖锁失败后不能继续执行代码质量门")

    tasks["lock-check"] = ("lock", failed_lock)
    tasks["lint"] = ("lint", unexpected_lint)
    monkeypatch.setattr(dev, "TASKS", tasks)
    assert dev.check_all() == 19
    assert calls == ["lock"]


def test_missing_uv_fails_with_bootstrap_instruction(monkeypatch, capsys):
    monkeypatch.setattr(dev, "uv_executable", lambda: None)
    assert dev.lock_check() == 127
    assert "python -m pip install uv==0.12.21" in capsys.readouterr().err


@pytest.mark.parametrize("change", ["dependency", "missing_lock"])
def test_real_uv_rejects_changed_declaration_or_missing_lock(tmp_path, change):
    # 先证明真实的 uv 对相同清单会通过，再引入失败样例；不是断言自己的桩。
    executable = dev.uv_executable()
    assert executable is not None, "dev extra 必须安装锁定版本的 uv"
    for name in ("pyproject.toml", "uv.lock", "README.md"):
        shutil.copyfile(dev.BACKEND / name, tmp_path / name)

    command = [executable, "lock", "--check", "--offline", "--project", str(tmp_path)]
    # 参数只有项目工具路径、硬编码检查选项和 pytest 临时目录，无外部输入。
    valid = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    assert valid.returncode == 0, valid.stderr
    original_lock = (tmp_path / "uv.lock").read_bytes()
    if change == "dependency":
        manifest = tmp_path / "pyproject.toml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace(
                '"fastapi>=0.110"', '"fintrace-lock-fixture-missing>=999"'
            ),
            encoding="utf-8",
        )
    else:
        (tmp_path / "uv.lock").unlink()

    invalid = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    assert invalid.returncode != 0, "锁门必须真正拦住未更新/缺失锁"
    if change == "dependency":
        assert (tmp_path / "uv.lock").read_bytes() == original_lock, "检查不能修改锁"
    else:
        assert not (tmp_path / "uv.lock").exists(), "检查不能自动补锁"
