"""新公开工具包独立部署，初始化空白私有项；只保存匿名聚合 stdout。"""

from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
KEY = 'C:/Users/wyh30/.ssh/fintrace_vm'
TARGET = 'root@192.168.100.128'
SSH = ['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=8', TARGET]
IMAGE = 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d'
PREFIX = 'final-' if '--resume-after-permission-probe' in sys.argv else ''


def run(name, command, expected, stdin=None):
    completed = subprocess.run(SSH + [command], input=stdin, capture_output=True)
    stdout = completed.stdout.replace(b'\r\n', b'\n')
    stderr = completed.stderr.replace(b'\r\n', b'\n')
    (BASE / (PREFIX + name + '.log')).write_bytes(stdout + stderr)
    if completed.returncode != expected:
        raise RuntimeError(name + ' unexpected exit ' + str(completed.returncode))
    result = {'probe': name, 'exit_code': completed.returncode}
    if stdout.strip().startswith(b'{'):
        result['aggregate'] = json.loads(stdout)
    print(json.dumps(result), flush=True)
    return result


def main():
    if (BASE / 'deployment.json').exists():
        raise FileExistsError('本次部署证据已存在；禁止重复覆盖')
    bundle = Path(sys.argv[1]).resolve()
    manifest = json.loads((bundle / 'build.json').read_bytes())
    digest = manifest['archive_sha256']
    data = (bundle / 'owner-annotation-tools.tar.gz').read_bytes()
    if not re.fullmatch('[0-9a-f]{64}', digest) or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('工具包摘要错配')
    directory = '/srv/fintrace-p3-annotation-tools-' + digest[:16]
    if directory != manifest['install_directory']:
        raise ValueError('部署路径错配')
    remote = '/tmp/fintrace-owner-tools-' + digest + '.tar.gz'
    if not PREFIX:
        subprocess.run(['scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
                        str(bundle / 'owner-annotation-tools.tar.gz'), TARGET + ':' + remote], check=True, capture_output=True)
    shell = '''set -eu
umask 077
test "$(id -u)" = 0
test ! -e "$2"
test ! -e /root/fintrace-p3-holdout/annotation-workspace-v1
docker image inspect --format '{{.Id}}' ''' + IMAGE + ''' | grep -Fx ''' + IMAGE + ''' >/dev/null
printf '%s  %s\\n' "$1" "$3" | sha256sum -c - >/dev/null
install -d -m 755 "$2"
tar -xzf "$3" -C "$2"
cd "$2"
sha256sum -c package-files.sha256 >/dev/null
chmod -R a+rX "$2"
chmod 555 owner-workspace
printf '{"status":"public_tools_installed","private_content_returned":false}\\n'
'''
    if PREFIX:
        integrity = 'set -eu; cd ' + directory + '; sha256sum -c package-files.sha256 >/dev/null; printf \'{"status":"public_tools_verified","private_content_returned":false}\\n\''
        results = [run('install-integrity', integrity, 0)]
    else:
        (BASE / 'install.sh').write_bytes(shell.encode())
        results = [run('install', 'bash -s -- ' + digest + ' ' + directory + ' ' + remote, 0, shell.encode())]
    launcher = 'bash ' + directory + '/owner-workspace '
    if not PREFIX:
        results.append(run('init', launcher + 'init', 0))
    results.append(run('blank-check', launcher + 'check', 2))
    results.append(run('repeat-init-refused', launcher + 'init', 1))
    results.append(run('blank-assemble-refused', launcher + 'assemble --version v1', 1))
    for uid in (1000, 1001, 1002):
        command = ('docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges '
                   '--user {uid}:{uid} -e PYTHONPATH=/tools/backend:/tools '
                   '-v {directory}:/tools:ro -v /root/fintrace-p3-holdout:/private:ro -w /tools '
                   '{image} python scripts/p3_owner_annotation_workspace.py check '
                   '--root /private --workspace annotation-workspace-v1 '
                   '--plan metadata/document-split-v3.json --source-roster metadata/source-roster-snapshot-v2.json'
                   ).format(uid=uid, directory=directory, image=IMAGE)
        results.append(run('uid-' + str(uid) + '-refused', command, 1))
    results.append(run('permissions', 'python -', 0, (BASE / 'permissions.py').read_bytes()))
    query = "SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM tables), (SELECT count(*) FROM chunks), (SELECT count(*) FROM facts);"
    db = run('empty-private-db', "docker exec --user postgres fintrace-p3-holdout-postgres psql -X -A -t -w -v ON_ERROR_STOP=1 -U fintrace_holdout_owner -d fintrace_p3_holdout -c '" + query + "'", 0)
    if (BASE / (PREFIX + 'empty-private-db.log')).read_bytes().strip() != b'0|0|0|0':
        raise RuntimeError('预期私有库为空；仅核对聚合计数')
    results.append(db)
    check = next(r['aggregate'] for r in results if r['probe'] == 'blank-check')
    perms = next(r['aggregate'] for r in results if r['probe'] == 'permissions')
    passed = (check['questions_authored'] == check['controls_authored'] == check['owner_review_declarations_bound'] == check['invalid_work_items'] == 0
              and perms['files'] == perms['root_owned_0600_files'] == 62
              and perms['workspace_owner_uid'] == 0 and perms['workspace_mode'] in ('0700', '0o700')
              and set(perms['ordinary_actor_read_denials'].values()) == {62}
              and set(perms['ordinary_actor_uids'].values()) == {1000, 1001, 1002}
              and perms['probe_execution_errors'] == 0
              and not perms['private_drafts_exist'] and perms['formal_namespace_entries'] == 0
              and all(r.get('aggregate', {}).get('status') == 'owner_entry_denied' for r in results if r['probe'].startswith('uid-')))
    summary = {'probes': results, 'positive_blank_assignments': 40, 'negative_blank_assignments': 21,
               'questions_authored': 0, 'controls_authored': 0, 'ordinary_actor_read_denials': 186,
               'private_gold_created': False, 'private_body_read': False, 'formal_acceptance': False,
               'engineering_privileged_isolation_verified': False, 'passed': passed}
    (BASE / 'deployment.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
