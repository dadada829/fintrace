"""验证恢复后的新 root 连接与 SSH 元数据；不访问 Holdout 内容或 DB 凭证。"""

from pathlib import Path
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def main():
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / "quality"
    output.mkdir(exist_ok=False, parents=True)
    key = Path.home() / ".ssh/fintrace_vm"
    ssh = ["ssh", "-i", str(key), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ConnectTimeout=10", "root@192.168.100.128", "python -"]
    program = '''import os,json,subprocess,hashlib
receipt=json.load(open('/root/fintrace-root-ssh-restore-20261009-v1/receipt.json'))
receipt['uid']=os.geteuid()
for user in ('root','fintrace-engineer'):
    raw=subprocess.check_output(['/usr/sbin/sshd','-T','-C','user='+user+',host=localhost,addr=192.168.100.1'])
    receipt[user+'_effective']=dict(line.split(None,1) for line in raw.decode().splitlines() if line.split()[0] in ('permitrootlogin','pubkeyauthentication','passwordauthentication','allowtcpforwarding','allowagentforwarding','x11forwarding','permittunnel'))
receipt['config_digest_matches']=hashlib.sha256(open('/etc/ssh/sshd_config','rb').read()).hexdigest()==receipt['config_sha256']
receipt['keys_digest_matches']=hashlib.sha256(open('/root/.ssh/authorized_keys','rb').read()).hexdigest()==receipt['keys_sha256']
print(json.dumps(receipt))
'''
    run = subprocess.run(ssh, input=program.encode(), capture_output=True)
    live = {"command": ssh, "exit": run.returncode, "stderr": run.stderr.decode("utf-8", "replace")}
    if run.returncode == 0:
        live["receipt"] = json.loads(run.stdout)
    else:
        live["stdout"] = run.stdout.decode("utf-8", "replace")
    (output / "live.json").write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8", newline="\n")
    receipt = live.get("receipt", {})
    root = receipt.get("root_effective", {})
    engineer = receipt.get("fintrace-engineer_effective", {})
    live_passed = run.returncode == 0 and receipt.get("uid") == 0 and receipt.get("password_changed") is False and receipt.get("config_digest_matches") is True and receipt.get("keys_digest_matches") is True and all(root.get(name) == "yes" for name in ("permitrootlogin", "pubkeyauthentication", "passwordauthentication")) and all(engineer.get(name) == "no" for name in ("passwordauthentication", "allowtcpforwarding", "allowagentforwarding", "x11forwarding", "permittunnel"))
    prefix = [str(ROOT / "backend/.venv/Scripts/python.exe"), "-X", "utf8"]
    tasks = [
        ("targeted", ROOT / "backend", ["-m", "pytest", "tests/test_p3_root_ssh_restore.py", "-q", "-o", "addopts=", "-p", "no:cacheprovider", "--junitxml=" + str(output / "targeted.xml")]),
        ("unit", ROOT / "backend", ["-m", "pytest", "-q", "-m", "not integration", "-p", "no:cacheprovider", "--junitxml=" + str(output / "unit.xml")]),
        ("lint", ROOT / "backend", ["-m", "ruff", "check", "app", "tests", "migrations", "../scripts"]),
        ("format", ROOT / "backend", ["-m", "ruff", "format", "--check", "app", "tests", "migrations", "../scripts"]),
        ("mypy", ROOT / "backend", ["-m", "mypy", "app", "tests"]),
        ("lock", ROOT, ["scripts/precommit_backend.py", "lock"]),
    ]
    results = {"root_ssh": {"exit": run.returncode, "passed": live_passed}}
    for name, cwd, args in tasks:
        command = [*prefix, *args]
        run = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
        log = run.stdout + run.stderr
        (output / (name + ".log")).write_text(log if log else "", encoding="utf-8", newline="\n")
        item = {"command": command, "cwd": str(cwd.relative_to(ROOT)) or ".", "exit": run.returncode}
        xml = output / (name + ".xml")
        if xml.exists():
            suites = ET.parse(xml).getroot().findall("testsuite")
            item.update({key: sum(int(row.attrib.get(key, 0)) for row in suites) for key in ("tests", "failures", "errors", "skipped")})
            data = xml.read_bytes()
            if not data.endswith(b"\n"):
                xml.write_bytes(data + b"\n")
        results[name] = item
        print(json.dumps({"check": name, "exit": run.returncode, "tests": item.get("tests")}), flush=True)
    baseline = json.loads((BASE / "protected-baseline.json").read_text(encoding="utf-8"))
    drift = [name for name, digest in baseline.items() if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    package = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    source_drift = [name for name, digest in package["sources"].items() if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    results["protected"] = {"files": len(baseline), "changed": drift}
    results["source_drift"] = source_drift
    results["code_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ("scripts/p3_root_ssh_restore.py", "scripts/p3_root_ssh_restore.pyi", "backend/tests/test_p3_root_ssh_restore.py")}
    results["passed"] = live_passed and not drift and not source_drift and all(results[name]["exit"] == 0 for name, _, _ in tasks)
    results["vm_engineering_isolation_verified"] = False
    results["host_isolation_verified"] = False
    results["task4_formal_ready"] = False
    (output / "verification.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
