"""聚合核对当前私有工作区、真实角色读取拒绝和未完成门；不返回逐题内容。"""

from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
KEY = 'C:/Users/wyh30/.ssh/fintrace_vm'
TARGET = 'root@192.168.100.128'
SSH = ['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=8', TARGET]
IMAGE = 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d'
TOOLS = '/srv/fintrace-p3-annotation-assist-eae60a92e98c4fa7'


def remote(name, command, expected, stdin=None):
    completed = subprocess.run(SSH + [command], input=stdin, capture_output=True)
    result = {'probe': name, 'exit_code': completed.returncode, 'stderr_bytes': len(completed.stderr)}
    if completed.stdout.strip().startswith(b'{'):
        result['aggregate'] = json.loads(completed.stdout)
    else:
        result['raw_aggregate'] = completed.stdout.decode().strip()
    if completed.returncode != expected or completed.stderr:
        raise RuntimeError('聚合探针失败：' + name)
    print(json.dumps(result), flush=True)
    return result


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    docker = ('docker run --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges '
              '--user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools '
              '-v ' + TOOLS + ':/tools:ro -v /root/fintrace-p3-holdout:/private:ro -w /tools ' + IMAGE + ' ')
    args = (' --root /private --workspace annotation-workspace-v2 '
            '--plan metadata/document-split-v3.json --source-roster metadata/source-roster-snapshot-v2.json')
    probes = [remote('workspace-check', docker + 'python scripts/p3_owner_annotation_workspace.py check' + args, 2)]
    probes.append(remote('unreviewed-assemble-refused', docker + 'python scripts/p3_owner_annotation_workspace.py assemble' + args, 1))
    permission_source = (ROOT / 'docs/implementation/2026-10-09-p3-owner-annotation-workspace-evidence/permissions.py').read_bytes().replace(b'annotation-workspace-v1', b'annotation-workspace-v2')
    probes.append(remote('real-actor-permissions', 'python -', 0, permission_source))
    mode_source = b'''import json, os, stat
root='/root/fintrace-p3-holdout/incoming'
paths=[os.path.join(root,n) for n in os.listdir(root) if n.endswith(('.htm','.PDF'))]
paths.append('/root/fintrace-p3-holdout/annotation-source-supplements-v1/ibm-20241231_d2.htm')
print(json.dumps({'source_files':len(paths), 'root_owned_0600_files':sum(os.stat(p).st_uid==0 and stat.S_IMODE(os.stat(p).st_mode)==0o600 for p in paths), 'private_content_returned':False}))
'''
    probes.append(remote('frozen-source-modes', 'python -', 0, mode_source))
    query = "SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM tables), (SELECT count(*) FROM chunks), (SELECT count(*) FROM facts);"
    probes.append(remote('empty-private-db', "docker exec --user postgres fintrace-p3-holdout-postgres psql -X -A -t -w -v ON_ERROR_STOP=1 -U fintrace_holdout_owner -d fintrace_p3_holdout -c '" + query + "'", 0))
    preservation_source = (BASE / 'preservation.py').read_bytes()
    probes.append(remote('original-workspace-preserved', docker + 'python -', 0, preservation_source))
    check = probes[0]['aggregate']
    perms = probes[2]['aggregate']
    passed = (check['questions_authored'] == 40 and check['controls_authored'] == 21
              and check['supplementary_source_parts'] == 1 and not check['supplementary_source_qualification_complete']
              and check['owner_review_declarations_bound'] == check['invalid_work_items'] == check['control_corpus_predicate_receipts_declared'] == 0
              and check['required_source_groups'] == check['source_groups_passed'] == 48
              and perms['files'] == perms['root_owned_0600_files'] == 63
              and set(perms['ordinary_actor_read_denials'].values()) == {63}
              and set(perms['ordinary_actor_uids'].values()) == {1000, 1001, 1002}
              and perms['probe_execution_errors'] == 0 and perms['formal_namespace_entries'] == 0
              and probes[3]['aggregate']['source_files'] == probes[3]['aggregate']['root_owned_0600_files'] == 7
              and probes[4]['raw_aggregate'] == '0|0|0|0'
              and probes[5]['aggregate']['original_workspace_files_unchanged'] == 63
              and probes[5]['aggregate']['authored_original_items_unchanged'] == 55
              and probes[5]['aggregate']['new_positive_items'] == 6
              and probes[5]['aggregate']['original_source_files_unchanged'] == 6)
    result = {'probes': probes, 'positive_drafts': check['questions_authored'], 'negative_drafts': check['controls_authored'],
              'positive_assignments_remaining': 40-check['questions_authored'], 'negative_assignments_remaining': 0,
              'independent_review_declarations': 0, 'ordinary_actor_read_denials': 189,
              'annotation_complete': False, 'formal_acceptance': False,
              'private_content_returned': False, 'passed_current_stage_checks': passed}
    (output / 'audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
