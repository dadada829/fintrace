"""将最新已回读私有草案填入空白项，回传聚合收据；不复制正文或 Gold 到本机。"""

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


def main():
    execution = json.loads((BASE / (sys.argv[1] + '-execution.json')).read_bytes())
    run_name = execution['run']
    tools = execution['install_directory']
    if not re.fullmatch('annotation-ai-draft-v[0-9]+', run_name) or not re.fullmatch('/srv/fintrace-p3-annotation-assist-[0-9a-f]{16}', tools):
        raise ValueError('版本目录不符')
    receipt = BASE / (run_name + '-promotion.json')
    if receipt.exists():
        raise FileExistsError('已有发布记录，禁止覆盖')
    source = ROOT / 'scripts/p3_promote_annotation_draft.py'
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    remote = '/tmp/fintrace-promotion-' + digest + '.py'
    directory = '/srv/fintrace-p3-promotion-' + digest[:16]
    subprocess.run(['scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', str(source), TARGET + ':' + remote], check=True, capture_output=True)
    shell = '''set -eu
umask 077
test ! -e "$2"
printf '%s  %s\\n' "$1" "$3" | sha256sum -c - >/dev/null
install -d -m 755 "$2"
install -m 444 "$3" "$2/p3_promote_annotation_draft.py"
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \\
    --user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools \\
    -v "$2:/promotion:ro" -v "$4:/tools:ro" -v /root/fintrace-p3-holdout:/private:rw -w /tools \\
    ''' + IMAGE + ''' python /promotion/p3_promote_annotation_draft.py \\
    --root /private --workspace annotation-workspace-v1 --run "$5" --extend
'''
    command = 'bash -s -- ' + digest + ' ' + directory + ' ' + remote + ' ' + tools + ' ' + run_name
    completed = subprocess.run(SSH + [command], input=shell.encode(), capture_output=True)
    result = json.loads(completed.stdout) if completed.stdout.strip() else {'status': 'promotion_failed', 'private_content_returned': False}
    record = {'exit_code': completed.returncode, 'script_sha256': digest, 'install_directory': directory,
              'source_tool_directory': tools, 'run': run_name, 'aggregate': result,
              'private_content_returned': False, 'ssh_stderr_bytes': len(completed.stderr)}
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return 0 if completed.returncode == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
