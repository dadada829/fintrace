"""只读归档 VM 公开角色试点：不重建账本、不打开正式 Holdout 或凭证。"""

from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def main():
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / "live"
    output.mkdir(exist_ok=False, parents=True)
    args = ["ssh", "-i", str(Path.home() / ".ssh/fintrace_vm"), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ConnectTimeout=10", "root@192.168.100.128", "python -"]
    program = '''import os,json,subprocess,hashlib
runtime='/srv/fintrace-p3-runtime'
pilot='/srv/fintrace-p3-role-pilot'
receipt=json.load(open(runtime+'/public-deployment-receipt.json'))
paths=[pilot+'/batches/public-pilot/runner/input.json',pilot+'/batches/public-pilot/scorer/input.json',pilot+'/batches/public-pilot/control/public-gold.json',pilot+'/ledger/access.sqlite']
matrix={name:[subprocess.call(['runuser','-u',name,'--','test','-r',path])==0 for path in paths] for name in ('fintrace-engineer','fintrace-runner','fintrace-scorer')}
package=runtime+'/package'
checked=[]
for line in open(package+'/package-files.sha256'):
    digest,name=line.rstrip().split(None,1)
    path=os.path.realpath(package+'/'+name)
    if not path.startswith(package+'/'):
        raise ValueError('package_path_escape')
    checked.append(hashlib.sha256(open(path,'rb').read()).hexdigest()==digest)
image=open(runtime+'/runtime-image-id').read().strip()
actual=subprocess.check_output(['docker','image','inspect',image,'--format','{{.Id}}']).decode().strip()
policy=subprocess.check_output(['/usr/sbin/sshd','-T','-C','user=root,host=localhost,addr=192.168.100.1']).decode()
print(json.dumps({'public_receipt':receipt,'actual_role_matrix':matrix,'checked_package_files':len(checked),'all_package_hashes_match':all(checked),'runtime_image_id':image,'runtime_image_matches':actual==image,'root_ssh_enabled':'permitrootlogin yes' in policy,'uid':os.geteuid()}))
'''
    run = subprocess.run(args, input=program.encode(), capture_output=True)
    if run.returncode:
        raise RuntimeError("只读公开验收探针失败，退出 " + str(run.returncode))
    result = json.loads(run.stdout)
    original = result.pop("public_receipt")
    expected = {"fintrace-engineer": [False, False, False, False], "fintrace-runner": [True, False, False, False], "fintrace-scorer": [False, True, False, False]}
    ledger = original["ledger"]
    checks = {
        "public_only": original["purpose"] == "public_seen_pilot",
        "independent_uids": len(set(original["role_uids"].values())) == 3 and all(uid != 0 for uid in original["role_uids"].values()),
        "actual_dac_matrix": result["actual_role_matrix"] == expected and original["after_score"] == expected,
        "before_all_denied": not any(any(row) for row in original["before"].values()),
        "scorer_waits_for_outputs": not any(original["after_candidate"]["fintrace-scorer"]),
        "once_consumed": original["concurrent_attempts"] == 16 and original["committed_consumptions"] == 1,
        "pilot_ledger": ledger["purpose"] == "pilot" and ledger["events"] == 5 and ledger["candidate_consumptions"] == 1 and ledger["failed_batches"] == 0,
        "quote_guard": original["quote_contract"]["status"] == "quote_contract_verified",
        "no_formal_consumption": original["formal_holdout_consumptions"] == 0,
        "package_and_image": result["all_package_hashes_match"] and result["runtime_image_matches"],
    }
    for name, value in (("public-receipt.json", original), ("live.json", {"command": args, "exit": run.returncode, **result})):
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    summary = {"checks": checks, "passed_checks": sum(checks.values()), "failed_checks": sum(not v for v in checks.values()), "public_role_pilot_passed": all(checks.values()), "vm_engineering_isolation_verified": False, "host_isolation_verified": False, "task4_formal_ready": False, "root_ssh_preserved": result["root_ssh_enabled"]}
    (output / "verification.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary))
    return 0 if summary["public_role_pilot_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
