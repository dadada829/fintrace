"""准备可审阅的新候选 Windows 入口；不获取或保存账户密码。"""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import load_candidate, write_json

candidate, fingerprint = load_candidate(WORK / "candidate")
target = Path("D:/fintrace-p6-isolation-" + uuid.uuid4().hex)
(WORK / "windows-root.txt").write_text(str(target), encoding="utf-8")
env = {**os.environ, "PYTHONUTF8": "0"}
with (WORK / "windows-preparation.log").open("wb") as log:
    result = subprocess.run([
        r"C:\Users\wyh30\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe",
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
        str(WORK / "prepare_windows_owned.ps1"), "-Root", str(target),
    ], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit("ACL preparation failed; inspect private work log")
with (WORK / "windows-prepare.log").open("wb") as log:
    result = subprocess.run([
        sys.executable, "-m", "scripts.p6_windows_isolation_probe", "prepare", "--root", str(target),
        "--candidate-sha256", fingerprint, "--candidate-nonce", candidate["external_nonce"],
    ], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit("database preparation failed; inspect private work log")
# 复用已验证 CPython 3.11 二进制依赖包，只复制 vendor，不触及原私钥或客户端配置。
vendor = Path("D:/fintrace-p6-isolation-669ce4b037a74e82a39d8225062962f4/tooling/vendor")
shutil.copytree(vendor, target / "tooling/vendor")
script = target / "tooling/application-run.ps1"
script.write_text(
    "$taskPreviousUtf8=$env:PYTHONUTF8\n"
    "$env:PYTHONUTF8='0'\n"
    "try {\n"
    "  & 'D:\\fintrace-engineering\\backend\\.venv\\Scripts\\python.exe' "
    f"'{target}\\tooling\\scripts\\p6_windows_isolation_probe.py' application "
    f"--root '{target}' --timeout 300 *> '{target}\\inbox\\application-console.log'\n"
    f"  [IO.File]::WriteAllText('{target}\\inbox\\application-exit.txt',[string]$LASTEXITCODE)\n"
    "} finally { $env:PYTHONUTF8=$taskPreviousUtf8 }\n",
    encoding="utf-8",
)
write_json(WORK / "windows-launch.json", {
    "candidate_sha256": fingerprint, "root": str(target), "script": str(script),
    "account": "WYH\\fintrace-engineering", "password_in_terminal_only": True,
    "vendor_source": str(vendor),
})
print(json.dumps({"status": "prepared", "root": str(target), "script": str(script)}))
