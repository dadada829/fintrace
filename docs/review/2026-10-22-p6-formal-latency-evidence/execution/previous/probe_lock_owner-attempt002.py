"""在 Windows 上终止实际持锁 Python PID，而非仅终止 venv 启动器。"""
import ctypes
import json
import subprocess
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from scripts.p6_acceptance_execution import exclusive
from scripts.p6_unified_acceptance import child_environment, load_candidate, write_json

candidate, fingerprint = load_candidate(WORK / "candidate")
lock_path = WORK / ("owner-probe-" + uuid.uuid4().hex + ".lock")
program = (
    "import json,os,sys,time; from pathlib import Path; "
    "from scripts.p6_acceptance_execution import exclusive; "
    "lock=exclusive(Path(sys.argv[1])); lock.__enter__(); "
    "print(json.dumps({'owner_pid':os.getpid()}),flush=True); time.sleep(120)"
)
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel.TerminateProcess.restype = wintypes.BOOL
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.WaitForSingleObject.restype = wintypes.DWORD
kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel.GetExitCodeProcess.restype = wintypes.BOOL
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.CloseHandle.restype = wintypes.BOOL

def denied():
    try:
        with exclusive(lock_path):
            return False
    except ValueError:
        return True

child = subprocess.Popen([sys.executable, "-c", program, str(lock_path)],
    env=child_environment(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    stderr=subprocess.PIPE, text=True)
owner_handle = None
result = {"candidate_sha256": fingerprint, "candidate_nonce": candidate["external_nonce"],
          "launcher_pid": child.pid, "passed": False}
try:
    owner_pid = json.loads(child.stdout.readline())["owner_pid"]
    result["owner_pid"] = owner_pid
    owner_handle = kernel.OpenProcess(0x100000 | 0x1000 | 1, False, owner_pid)
    assert owner_handle, ctypes.get_last_error()
    assert denied(), "持锁时另一个进程未被拒绝"
    result["denied_while_owner_alive"] = True
    if child.pid != owner_pid:
        child.kill()
        child.wait(timeout=10)
        assert kernel.WaitForSingleObject(owner_handle, 0) == 258, "实际 owner 不再存活，不能验证迟退出边界"
        assert denied(), "启动器已死而实际 owner 存活时锁提前释放"
        result["owner_alive_and_lock_denied_after_launcher_death"] = True
    else:
        result["owner_alive_and_lock_denied_after_launcher_death"] = "same_pid_not_applicable"
    assert kernel.TerminateProcess(owner_handle, 91), ctypes.get_last_error()
    assert kernel.WaitForSingleObject(owner_handle, 10_000) == 0
    exit_code = wintypes.DWORD()
    assert kernel.GetExitCodeProcess(owner_handle, ctypes.byref(exit_code))
    assert exit_code.value == 91
    result["actual_owner_exit_code"] = exit_code.value
    with exclusive(lock_path):
        result["released_after_actual_owner_termination"] = True
    load_candidate(WORK / "candidate")
    result["passed"] = True
finally:
    if owner_handle:
        if kernel.WaitForSingleObject(owner_handle, 0) == 258:
            kernel.TerminateProcess(owner_handle, 92)
            kernel.WaitForSingleObject(owner_handle, 10_000)
        kernel.CloseHandle(owner_handle)
    if child.poll() is None:
        child.kill()
    child.communicate(timeout=10)
    write_json(WORK / "lock-owner-probe.json", result)
print(json.dumps(result))
